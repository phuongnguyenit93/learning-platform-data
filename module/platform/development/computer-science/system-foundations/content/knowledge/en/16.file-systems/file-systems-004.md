# File Descriptors, Open File Descriptions, and Read/Write Offset

When a process opens a file, the operating system returns a small integer called a **file descriptor (FD)**. The program uses that FD in operations such as reading, writing, changing the access position, or closing the file. However, an FD does not directly hold all of the file's state. It is an entry in the process's file descriptor table, pointing to a kernel object called an **open file description**.

This distinction explains many easily confused behaviors: two FDs can point to the same open file description and thus share a read/write position; two separate calls to `open` usually create two independent open file descriptions even when opening the same path; FDs inherited across `fork` can also share a single file position. Without understanding this relationship, multithreaded or multiprocess programs can read missing data, overwrite unexpectedly, or encounter bugs when closing and reusing FDs.

This lesson belongs to the **File Systems** chapter in the computer system foundations track. Learners will trace the relationship between a process's FD table, open file descriptions, and file objects; understand how `read`, `write`, `lseek`, `dup`, `fork`, and `pread`/`pwrite` affect the read/write position; and identify status flags and risks when sharing FDs.

## 1. What is a file descriptor?

A **file descriptor** is a non-negative integer that a process uses to refer to an I/O resource managed by the kernel. In Unix-like systems, FDs are typically used with regular files, directories, pipes, sockets, devices, and certain other kernel objects.

Three standard FDs are normally available when a process starts:

| FD | Conventional name | Default purpose |
|---:|---|---|
| 0 | Standard input (stdin) | Reading input data |
| 1 | Standard output (stdout) | Writing normal output |
| 2 | Standard error (stderr) | Writing error messages |

The corresponding constants in C are `STDIN_FILENO`, `STDOUT_FILENO`, and `STDERR_FILENO`, declared in `unistd.h` on POSIX environments.

When `open` succeeds, the kernel picks an available FD in the process's FD table and returns that number. For example:

~~~c
int fd = open("notes.txt", O_RDONLY);
if (fd == -1) {
    perror("open");
}
~~~

The variable `fd` only holds an integer. A program should not interpret this number as a memory address, inode, or path. An FD only has meaning within the FD table of the process that owns it; FD 3 in process A can point to a completely different resource than FD 3 in process B.

## 2. Three layers to distinguish

To understand I/O state, separate three layers:

1. **File descriptor table:** a per-process table mapping an FD number to a kernel reference.
2. **Open file description:** the state of a single open instance of a resource, including the current read/write position and file status flags.
3. **Underlying file object or resource:** the file identified in the file system, pipe, socket, device, or other I/O object.

~~~mermaid
flowchart TB
    subgraph P1["Process A"]
        FD0["FD 0"]
        FD3["FD 3"]
        FD4["FD 4"]
    end
    subgraph P2["Process B"]
        FD5["FD 5"]
    end
    OFD1["Open file description 1<br/>offset + status flags"]
    OFD2["Open file description 2<br/>offset + status flags"]
    FILE["Underlying file object / kernel resource"]
    FD0 --> OFD1
    FD3 --> OFD1
    FD5 --> OFD1
    FD4 --> OFD2
    OFD1 --> FILE
    OFD2 --> FILE
~~~

In the diagram, FD 0, FD 3, and FD 5 all reference the same open file description. They share the offset and file status flags. FD 4 points to a different open file description, though the underlying object may still be the same file.

An open file description is not synonymous with an inode. An inode describes the metadata and identity of a file in a file system; an open file description describes the state of one open instance. Multiple opens of the same inode can create multiple distinct open file descriptions.

## 3. open() creates an FD and an open file description

When a process calls `open`:

1. The kernel resolves the path and checks access permissions.
2. The kernel locates or creates the object representing the file in the file system.
3. The kernel creates an open file description for this open instance, with an initial offset and file status flags.
4. The kernel allocates an FD in the process's table and associates that FD with the open file description.
5. `open` returns the FD to the program.

On a normal successful `open`, the new FD references a new open file description. For example:

~~~c
int fd_a = open("report.txt", O_RDONLY);
int fd_b = open("report.txt", O_RDONLY);
~~~

If both calls succeed, `fd_a` and `fd_b` are usually two different FDs pointing to two separate open file descriptions. Therefore, they have independent read/write positions even though both open the same file.

Suppose both start at offset 0:

- `read(fd_a, ...)` advances the offset of open file description A.
- `read(fd_b, ...)` advances the offset of open file description B independently.

~~~mermaid
flowchart LR
    FDA["FD A"] --> OFDA["OFD A<br/>offset = 4"]
    FDB["FD B"] --> OFDB["OFD B<br/>offset = 0"]
    OFDA --> FILE["Same file"]
    OFDB --> FILE
~~~

Two independent open file descriptions do not mean the file data is duplicated. They both reference the same underlying file object; a write through FD A can alter the data read by FD B, while B's offset remains its own state.

## 4. Read/write position (file offset)

For a seekable regular file, the **file offset** is the byte position that the next read or write operation will use within the open file description. The offset normally starts at byte 0 after opening the file, unless open flags or prior operations specify otherwise.

For example, a file contains:

~~~text
COMPUTER
01234567
~~~

If the initial offset is 0 and the program reads 3 bytes, it receives the first bytes and the offset increases to 3. The next read continues from byte 3.

On a successful read of `n` bytes, the offset usually increases by `n`. On a successful write of `n` bytes, the offset is also updated by the number of bytes written, unless a mode such as `O_APPEND` causes the write position to be chosen according to append rules.

Not every FD has a file offset. Pipes, FIFOs, and sockets are data streams that do not support arbitrary positioning with `lseek`; calling `lseek` on them typically fails with `ESPIPE`. Therefore, distinguish the file offset of a seekable file from the read/write state of a socket or pipe.

## 5. read(), write(), and lseek()

### read()

`read` reads up to the requested number of bytes from an FD into the program's buffer:

~~~c
char buffer[128];
ssize_t n = read(fd, buffer, sizeof(buffer));
if (n == -1) {
    perror("read");
} else if (n == 0) {
    /* Reached EOF */
} else {
    /* Have n bytes of data */
}
~~~

`read` does not guarantee always returning the full requested number of bytes. It may return fewer due to EOF, limited data currently available in a pipe/socket, signals, or resource characteristics. The program needs to check the return value and loop if the application protocol requires reading a specific amount of data.

For a regular file, a successful `read` updates the offset of the shared open file description. If two FDs reference the same open file description, reading through the first FD affects the position from which the second FD will read next.

### write()

`write` writes up to the requested number of bytes from a buffer to the resource:

~~~c
const char message[] = "hello\n";
ssize_t n = write(fd, message, sizeof(message) - 1);
if (n == -1) {
    perror("write");
} else if ((size_t)n < sizeof(message) - 1) {
    /* Not all written; need to handle the remainder */
}
~~~

`write` can also write fewer bytes than requested. Programs need to handle partial writes, errors, and interruption cases. For regular files, the write position is tied to the open file description's offset, except in modes such as `O_APPEND`.

### lseek()

`lseek` changes the offset of the open file description:

~~~c
off_t pos = lseek(fd, 0, SEEK_SET);
if (pos == (off_t)-1) {
    perror("lseek");
}
~~~

Common reference points:

- `SEEK_SET`: relative to the start of the file.
- `SEEK_CUR`: relative to the current offset.
- `SEEK_END`: relative to the end of the file.

For example, `lseek(fd, 5, SEEK_SET)` sets the offset to byte 5 from the start of the file (the byte at index 5, i.e., the sixth byte if counting from 1). `lseek(fd, 0, SEEK_CUR)` can be used to query the current offset without changing it.

If two FDs point to the same open file description, `lseek` through one FD changes the offset used by the other FD. This is one of the most important points when sharing FDs.

## 6. dup() and dup2(): multiple FDs referencing the same open file description

`dup` creates a new FD referencing the same open file description as the original FD:

~~~c
int copy_fd = dup(fd);
if (copy_fd == -1) {
    perror("dup");
}
~~~

The new FD is typically the lowest unused FD number in the process's FD table. Both FDs share:

- File offset.
- File status flags, such as `O_APPEND` and `O_NONBLOCK`.
- The open state of the same open file description.

The two FDs do not share descriptor flags such as `FD_CLOEXEC`; these are properties of each FD entry.

`dup2(oldfd, newfd)` makes `newfd` reference the same open file description as `oldfd`. If `newfd` is currently open, `dup2` closes it and replaces it in a single atomic operation according to the API's rules. If `oldfd` equals `newfd` and is valid, `dup2` returns `newfd` without closing it.

~~~mermaid
flowchart TB
    FD1["FD 3"] --> OFD["One open file description<br/>offset = 8"]
    FD2["FD 7 (dup)"] --> OFD
    OFD --> FILE["report.txt"]
    READ["read(FD 3, 2 bytes)"] --> OFD
    OFD --> UPDATE["offset increases from 8 to 10"]
    UPDATE --> BOTH["FD 3 and FD 7 both see offset = 10"]
~~~

For example, if the offset is currently 0:

1. `read(fd, buf, 2)` reads bytes 0 and 1, offset becomes 2.
2. `read(copy_fd, buf, 2)` continues reading bytes 2 and 3, offset becomes 4.

If the two FDs had independent offsets, the second read would start from byte 0 again. However, because `dup` shares the open file description, the second read continues at byte 2.

## 7. fork(): inherited FDs continue sharing the open file description

When a process calls `fork`, the child process receives a copy of the parent process's open FD entries. Corresponding FDs in the parent and child reference the same open file description, and therefore share the file offset and file status flags.

~~~mermaid
flowchart TB
    subgraph PARENT["After fork: parent process"]
        PFD["FD 3"]
    end
    subgraph CHILD["Child process"]
        CFD["FD 3"]
    end
    OFD["Open file description<br/>shared offset"]
    FILE["Underlying file"]
    PFD --> OFD
    CFD --> OFD
    OFD --> FILE
~~~

Example: the parent opens a file, sets the offset to 0, and calls `fork`. If the child reads 4 bytes first, the shared offset increases to 4. When the parent continues reading, it starts from byte 4 instead of byte 0.

This is often useful when parent and child coordinate on a shared file stream, but it can cause bugs if both assume they have private offsets. If independent offsets are needed, each process can open the file separately after `fork` or use `pread`/`pwrite` to specify positions explicitly.

Note: `fork` copies the process's FD table, while the corresponding entries still reference the same open file description. After `fork`, calling `close` on the FD in the parent does not close the resource while the child still holds a reference; the open file description is released when no FDs reference it and the relevant resource lifecycle rules are satisfied.

## 8. How do two independent opens and dup differ?

Here is the core difference:

| Operation | New FD? | New open file description? | Shares offset? |
|---|---|---|---|
| First `open(path, ...)` | Yes | Yes | Not with another open |
| Second `open(path, ...)` | Yes | Yes | Not with the first open |
| `dup(fd)` | Yes | No | Yes |
| `dup2(fd, newfd)` | Yes or replaces target FD | No | Yes |
| `fork()` | FD table is inherited | Does not create new OFDs for inherited FDs | Yes between parent and child |

Two `open` calls on the same path typically create two separate offsets. `dup` and `fork` create additional references to an existing open file description, so they share the offset. The underlying file object can still be the same file in both cases.

### Reasoning example

Suppose a file contains the string `ABCDE` and the initial offset of each open is 0:

- FD A is opened by the first `open`.
- FD B is created by `dup(FD A)`.
- FD C is created by the second `open`.

If we read 2 bytes from A, 2 bytes from B, and 2 bytes from C in sequence:

| Operation | Read result | Offset after operation |
|---|---|---:|
| `read(A, 2)` | AB | OFD A/B = 2 |
| `read(B, 2)` | CD | OFD A/B = 4 |
| `read(C, 2)` | AB | OFD C = 2 |

A and B share the offset; C has its own offset even though it opened the same file.

## 9. pread() and pwrite(): accessing at a specified position

In multithreaded programs, multiprocess programs, or when reading data from multiple positions, sharing an offset can cause contention. POSIX provides:

- **`pread(fd, buffer, count, offset)`:** reads at the specified offset without modifying the shared file offset.
- **`pwrite(fd, buffer, count, offset)`:** writes at the specified offset without modifying the shared file offset under POSIX semantics.

Example:

~~~c
char buffer[16];
ssize_t n = pread(fd, buffer, sizeof(buffer), 100);
if (n == -1) {
    perror("pread");
}
~~~

The statement above reads starting at byte offset 100. The shared file offset of the open file description is not altered by `pread`. Thus, one thread can read the beginning of the file while another thread reads a later region without racing over `lseek` followed by `read`.

~~~mermaid
flowchart LR
    OFD["Open file description<br/>current offset = 20"]
    FD["FD"]
    READ["pread(fd, ..., 100)"]
    FILE["File"]
    FD --> OFD
    OFD --> FILE
    READ -->|"Read at offset 100"| FILE
    READ -.->|"Does not change shared offset"| OFD
~~~

`pread`/`pwrite` do not automatically solve every race condition. If multiple threads write to overlapping byte ranges, data can still be overwritten. Programs need to partition data regions or synchronize appropriately. These calls also do not apply to every FD type; they require a resource supporting positioned access and typically fail with `ESPIPE` on pipes/sockets.

## 10. C example: observing shared and independent offsets

The program below creates a small file with content `ABCDE`, and then:

1. Opens the file once and resets the offset to the beginning.
2. Creates a second FD using `dup`.
3. Reads 2 bytes via the first FD and 2 bytes via the dup FD to show the shared offset.
4. Opens the same path a second time to create an independent offset.
5. Uses `pread` to read at offset 0 and confirms the shared offset has not changed.

~~~c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static int write_all(int fd, const char *data, size_t length) {
    while (length > 0) {
        ssize_t n = write(fd, data, length);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        data += n;
        length -= (size_t)n;
    }
    return 0;
}

static int read_two(int fd, char out[3]) {
    size_t used = 0;
    while (used < 2) {
        ssize_t n = read(fd, out + used, 2 - used);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (n == 0)
            break;
        used += (size_t)n;
    }
    out[used] = '\0';
    return (int)used;
}

int main(void) {
    const char *path = "fd-demo.txt";
    int fd = open(path, O_RDWR | O_CREAT | O_TRUNC, 0644);
    if (fd == -1) {
        perror("open");
        return EXIT_FAILURE;
    }

    if (write_all(fd, "ABCDE", 5) == -1) {
        perror("write");
        close(fd);
        return EXIT_FAILURE;
    }
    if (lseek(fd, 0, SEEK_SET) == (off_t)-1) {
        perror("lseek");
        close(fd);
        return EXIT_FAILURE;
    }

    int dup_fd = dup(fd);
    if (dup_fd == -1) {
        perror("dup");
        close(fd);
        return EXIT_FAILURE;
    }

    char first[3], second[3], independent[3], positioned[3];
    if (read_two(fd, first) != 2 || read_two(dup_fd, second) != 2) {
        perror("read through duplicated descriptors");
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }

    int separate_fd = open(path, O_RDONLY);
    if (separate_fd == -1) {
        perror("second open");
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }
    if (read_two(separate_fd, independent) != 2) {
        perror("read through independent open");
        close(separate_fd);
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }

    ssize_t positioned_count = pread(fd, positioned, 2, 0);
    if (positioned_count == -1) {
        perror("pread");
        close(separate_fd);
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }
    positioned[positioned_count] = '\0';

    off_t shared_offset = lseek(fd, 0, SEEK_CUR);
    if (shared_offset == (off_t)-1) {
        perror("lseek current");
        close(separate_fd);
        close(dup_fd);
        close(fd);
        return EXIT_FAILURE;
    }

    printf("read(fd):       %s\n", first);
    printf("read(dup_fd):   %s\n", second);
    printf("read(open again): %s\n", independent);
    printf("pread at 0:     %s\n", positioned);
    printf("shared offset after reads and pread: %lld\n",
           (long long)shared_offset);

    close(separate_fd);
    close(dup_fd);
    close(fd);
    return EXIT_SUCCESS;
}
~~~

Compile and run on Linux or a POSIX environment:

~~~bash
gcc -Wall -Wextra -std=c11 fd_demo.c -o fd_demo
./fd_demo
~~~

Expected output:

~~~text
read(fd):       AB
read(dup_fd):   CD
read(open again): AB
pread at 0:     AB
shared offset after reads and pread: 4
~~~

The output shows that the FD created by `dup` shares the offset with the original FD. The second `open` starts at its own offset 0. `pread` reads again from offset 0 without changing the shared offset currently at 4. The file `fd-demo.txt` is created in the directory where the program runs; it can be deleted after practicing.

## 11. File descriptor flags and file status flags

Not every flag associated with an FD is stored in the same place. Distinguish between:

### Descriptor flags

Descriptor flags are attached to each individual FD entry in the process's table. An important example:

- **`FD_CLOEXEC`:** requests closing the FD when the process successfully performs `exec`.

When using regular `dup`, the new FD does not inherit `FD_CLOEXEC` from the original FD. You can create a duplicate with the close-on-exec flag using `F_DUPFD_CLOEXEC` or use an appropriate API. With `open`, `O_CLOEXEC` sets this flag immediately when creating the FD, avoiding a race window between `open` and `fcntl` in multithreaded programs.

### File status flags

File status flags are attached to the open file description and are shared among FDs referencing the same description. Examples:

- **`O_APPEND`:** each write operation is positioned at the end of the file according to append semantics.
- **`O_NONBLOCK`:** controls non-blocking behavior for supported resource types.
- **`O_ASYNC`:** requests asynchronous notification mechanisms in cases supported by the platform.

You can read or modify file status flags using `fcntl` with `F_GETFL` and `F_SETFL`. These changes can affect all FDs sharing the open file description.

| Property | Where attached | Shared by `dup()`? | Examples |
|---|---|---|---|
| File offset | Open file description | Yes | Read/write position |
| File status flags | Open file description | Yes | `O_APPEND`, `O_NONBLOCK` |
| Descriptor flags | FD entry in process table | No; new FD gets its own flags per `dup` rules | `FD_CLOEXEC` |

## 12. O_APPEND and concurrent writes

If a file is opened with `O_APPEND`, each write is performed at the end of the file under append semantics: the end position is determined for the write operation rather than using the current offset as an arbitrary position. The `O_APPEND` flag is a file status flag on the open file description; FDs created by `dup` or inherited across `fork` will all see this state.

Example:

~~~c
int fd = open("events.log",
              O_WRONLY | O_CREAT | O_APPEND,
              0644);
if (fd == -1) {
    perror("open");
}
~~~

`O_APPEND` is useful when multiple writes need to append data to the end of a file. However, you should not infer that a sequence of multiple `write` calls is always combined into an intact record if other processes are writing concurrently. If records must not be interleaved, design each record as a single suitable write operation, use locking, or use a centralized writer mechanism. Append behavior on network file systems can also differ from local file systems; check the guarantees of the deployment platform.

`O_APPEND` does not turn two open file descriptions into one. Two separate opens can both enable `O_APPEND` while still having separate offsets and open states.

## 13. Sharing FDs between threads and between processes

In a typical multithreaded process, threads share the process's FD table. Therefore, if one thread closes an FD, another thread may find that FD no longer valid. If an FD is duplicated with `dup`, threads can use different FD numbers yet still operate on a single open file description.

Some risks:

- Two threads calling `read` via two duplicated FDs can consume from the same byte stream because of the shared offset.
- One thread calling `lseek` can change the position from which another thread will read next.
- One thread closing an FD while another thread is about to use it can cause errors or race with reuse of the FD number.
- Changing `O_NONBLOCK` or `O_APPEND` through one FD can affect another FD sharing the open file description.

If threads need to read distinct regions, `pread` is usually easier to control. If sequential operations on a shared stream are needed, synchronize reads/writes and manage FD lifetimes using a mutex or a single I/O-owning component.

Between processes, `fork` creates inherited FDs referencing the same open file description. Independent processes can also share FDs via FD-passing mechanisms such as Unix domain sockets with `SCM_RIGHTS`. When sharing, specify which process owns the responsibility to close, how data regions are partitioned, and how synchronization is handled.

## 14. close() and file descriptor lifetime

`close(fd)` releases the FD entry in the process's table. If this was the last reference to the open file description and no kernel component holds a required reference, the corresponding open state can be released.

Points to remember:

- Closing one duplicated FD does not close the remaining FD; the open file description continues to exist while references remain.
- Closing an FD in the parent process after `fork` does not make the FD in the child process disappear.
- After `close` succeeds, the FD number can be reused for another `open`/`socket`/`pipe`.
- Never continue using an already-closed FD number; if that number is reused, operations may inadvertently affect another resource.
- On some file systems or devices, data write errors may only be reported on `close` or `fsync`; check return values when data durability is required.

In multithreaded programs, avoid patterns where one thread closes an FD while another thread might still be using that FD number. Synchronize ownership and FD lifetime. Do not blindly retry `close` after receiving an error; `EINTR` handling and FD state after `close` depend on the platform, and on Linux the FD has typically already been released even if `close` returns `EINTR`.

## 15. exec() and close-on-exec

Functions in the `exec` family replace the current process image with a new program. By default, open FDs are preserved across `exec`, except FDs with the `FD_CLOEXEC` flag set.

This allows a shell or parent program to set up `stdin`, `stdout`, `stderr`, pipes, and sockets for a child program before `exec`. However, if you do not want an internal FD to leak to the new program, enable close-on-exec.

Example:

~~~c
int fd = open("secret.tmp", O_RDONLY | O_CLOEXEC);
~~~

`O_CLOEXEC` sets `FD_CLOEXEC` when the FD is created. This is safer than calling `open` and then calling `fcntl` to set the flag in multithreaded applications, because another thread could execute `fork`/`exec` in the window between the two operations.

## 16. Common mistakes when using FDs

1. **Assuming an FD is a file:** an FD is only an index referencing a kernel resource in the process's table.
2. **Assuming `dup` creates a separate offset:** `dup` creates a new FD but shares the open file description and offset.
3. **Assuming two `open` calls share an offset:** two successful `open` calls normally create two independent open file descriptions.
4. **Forgetting that `fork` inherits shared references:** parent and child can alter the same offset after `fork`.
5. **Using `lseek` on pipes/sockets:** streaming resources normally do not support seeking and may return `ESPIPE`.
6. **Using `read`/`write` as if they always transfer full counts:** handle partial reads, partial writes, EOF, and `EINTR`.
7. **Confusing descriptor flags with status flags:** `FD_CLOEXEC` attaches to the FD entry; `O_APPEND` and `O_NONBLOCK` attach to the open file description.
8. **Assuming `pread` changes the offset:** `pread` uses the specified offset and does not update the shared offset.
9. **Closing an FD too early:** another thread or process may still need to use the shared FD.
10. **Assuming `O_APPEND` makes a sequence of multiple `write` calls an atomic record:** guarantees depend on each individual write operation and the platform.

## 17. Procedure for analyzing a read/write position bug

When two threads or two processes read/write at wrong positions, check in order:

1. **Identify FD numbers:** which FD belongs to which process? Was it closed and reused?
2. **Identify how FDs were created:** via separate `open`, `dup`/`dup2`, or inherited via `fork`?
3. **Identify open file descriptions:** are the FDs sharing the same description?
4. **Check offset:** read the offset via `lseek(fd, 0, SEEK_CUR)` if the resource supports seeking.
5. **Check status flags:** inspect `O_APPEND`, `O_NONBLOCK`, and other flags via `F_GETFL`.
6. **Check descriptor flags:** inspect `FD_CLOEXEC` via `F_GETFD`.
7. **Check resource type:** regular file, pipe, socket, or device; not all types have an offset.
8. **Check synchronization:** is one thread doing `lseek` then `read` while another thread operates on the same OFD?
9. **Consider positional I/O:** use `pread`/`pwrite` if each task needs independent byte ranges.
10. **Check lifecycle:** who creates, who uses, and who is responsible for closing the FD?

## 18. Key takeaways

A file descriptor is an integer in the process's FD table. It points to an open file description, where the file offset and file status flags are stored. The underlying file object can be referenced by multiple open file descriptions simultaneously.

Two `open` calls on the same file normally create two open file descriptions and two independent offsets. `dup`/`dup2` and FDs inherited across `fork` reference the same open file description and thus share the offset and status flags. `read`, `write`, and `lseek` work on the shared offset; `pread`/`pwrite` use a specified position without changing the shared offset. Descriptor flags such as `FD_CLOEXEC` attach to each FD entry.

When designing concurrent I/O, clearly identify which FDs share an open file description, partition ownership and data regions, synchronize stateful operations, handle partial reads/writes, and close FDs at the right time. **Properly understanding the three layers—FD table, open file description, and file object—is fundamental to avoiding read/write position bugs in multithreaded and multiprocess programs.**
