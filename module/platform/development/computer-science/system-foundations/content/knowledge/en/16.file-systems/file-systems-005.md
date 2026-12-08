# Creating, Opening, Reading, Writing, Renaming, Deleting, and Closing Files

Most programs need to work with data outside RAM: reading configurations, saving results, writing logs, loading documents, or updating state. The operating system provides operations to create, open, read, write, rename, delete, and close files. These operations appear simple, yet each involves paths, access permissions, kernel state, buffers, and data durability.

On Unix-like systems, programs typically use system calls such as `open`, `read`, `write`, `rename`, `unlink`, and `close`. The C library provides a higher-level convenience layer such as `fopen`, `fread`, `fwrite`, and `fclose`. The two layers are related but manage buffering and errors differently.

This lesson belongs to the **File Systems** chapter in the computer system foundations track. Learners will follow the lifecycle of a file, choose appropriate open flags, handle partial reads/writes, rename and delete with proper semantics, distinguish `close` from durable writes, and apply safe file-update workflows in C programs.

## 1. Paths, directories, and file objects

A **path** identifies the location of an entry in the directory tree. A path can be:

- **Absolute:** starting from the root directory, e.g., `/var/log/app.log`.
- **Relative:** interpreted from the current working directory, e.g., `data/report.txt`.

Directories contain name entries (directory entries) mapping names to file objects in the file system. On many Unix systems, regular file objects are described by inodes or equivalent structures. An inode stores metadata such as file type, permissions, owner, size, timestamps, and references to data blocks.

Filename and file object are two distinct concepts. An object can have multiple hard links (multiple directory names referencing the same inode). A path can also pass through a symbolic link, which is an entry containing another path.

~~~mermaid
flowchart TD
    PATH["Path: /home/user/report.txt"] --> DIR["Directory entry: report.txt"]
    DIR --> INODE["Inode / file metadata"]
    INODE --> DATA["Data blocks"]
    FD["Process file descriptor"] --> OFD["Open file description"]
    OFD --> INODE
~~~

The diagram illustrates the conceptual relationship. A file descriptor is the reference a process uses after opening; a directory entry is the name in a directory; an inode represents the file object in the file system.

## 2. Basic lifecycle of a file

A common workflow:

1. Choose a path and check the parent directory.
2. Create a new file or open an existing file.
3. Read or write data.
4. If needed, rename or move the directory entry.
5. Close the file descriptor.
6. When the filename is no longer needed, delete the directory entry with `unlink`.

~~~mermaid
flowchart LR
    CREATE["Create / open"] --> ACCESS["Read / write"]
    ACCESS --> RENAME["Rename if needed"]
    RENAME --> CLOSE["Close FD"]
    CLOSE --> DELETE["Delete name with unlink when needed"]
~~~

Not every program performs all steps in this order. For example, a program can open a file read-only and close it; delete the filename while keeping the FD open; or create a temporary file, finish writing, and then rename it to publish the result.

## 3. Creating and opening files with open()

In POSIX, `open()` opens a path and returns a file descriptor (FD). On failure, it returns `-1` and sets `errno` to describe the error.

Example opening a file read-only:

~~~c
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("input.txt", O_RDONLY);
    if (fd == -1) {
        perror("open");
        return 1;
    }

    /* Read data via fd */

    if (close(fd) == -1) {
        perror("close");
        return 1;
    }
    return 0;
}
~~~

`open` does not read the entire file into RAM. It creates open state in the kernel and returns an FD so the program can perform subsequent operations.

### Access modes

Three basic access modes:

| Flag | Meaning |
|---|---|
| `O_RDONLY` | Read-only |
| `O_WRONLY` | Write-only |
| `O_RDWR` | Read and write |

Choose only one access mode. Do not combine `O_RDONLY` with `O_WRONLY` to create a read/write mode; use `O_RDWR`.

### File creation and handling flags

| Flag | Meaning |
|---|---|
| `O_CREAT` | Create the file if it does not exist |
| `O_EXCL` | When paired with `O_CREAT`, fail if the name already exists |
| `O_TRUNC` | Truncate the file to size 0 when opened appropriately for writing |
| `O_APPEND` | Each write operation positions at the end of the file under append semantics |
| `O_CLOEXEC` | Set close-on-exec for the FD upon creation |
| `O_SYNC` | Request synchronous write completion per platform definition |
| `O_DSYNC` | Request synchronizing data and metadata needed to read that data back |
| `O_NONBLOCK` | Non-blocking mode for supported resource types |

`O_TRUNC` must be used cautiously. Opening an important file with `O_WRONLY | O_TRUNC` can erase all old contents as soon as `open` succeeds.

## 4. Creating new files and access permissions

When using `O_CREAT`, `open` takes an additional `mode` argument to specify initial permissions:

~~~c
int fd = open("new-file.txt",
              O_WRONLY | O_CREAT | O_EXCL,
              0644);
~~~

`0644` typically corresponds to:

- Owner: read and write.
- Group: read.
- Other users: read.

Actual permissions are also affected by the process's **umask**. You can picture it as:

\[
\text{actual mode}=\text{requested mode}\;\&\;\sim\text{umask}.
\]

For example, if the requested mode is `0666` and `umask` is `0022`, the created permissions usually become `0644`. Do not assume every machine has the same umask; you can view it with the `umask` command in the shell.

When combining `O_CREAT` with `O_EXCL`, the kernel checks and creates the new name in a way that avoids a "check nonexistent then create" race. If the file already exists, `open` fails with `EEXIST`. This is the appropriate pattern when a program needs to create a new name without overwriting an existing file.

If you use `O_CREAT` without `O_EXCL`, `open` can open an already-existing file. The `mode` is only used when creating a new file; it does not automatically change the permissions of an existing file.

## 5. Reading files with read()

`read()` takes an FD, a buffer address, and the maximum number of bytes to read:

~~~c
char buffer[4096];
ssize_t n = read(fd, buffer, sizeof(buffer));

if (n == -1) {
    perror("read");
} else if (n == 0) {
    /* End of file (EOF) */
} else {
    /* There are n bytes of data in buffer */
}
~~~

Return values:

- Positive number: actual number of bytes read.
- `0`: reached EOF for a regular file, or the write side of a pipe/socket was closed under the corresponding semantics.
- `-1`: error; check `errno`.

`read` only commits to reading **at most** the requested number of bytes. It may return fewer because of being near EOF, little data currently available in a pipe/socket, signals, or device characteristics. Programs need to loop until enough data is read, EOF is reached, or an error occurs.

### Reading an entire file in chunks

~~~c
char buffer[4096];
for (;;) {
    ssize_t n = read(fd, buffer, sizeof(buffer));
    if (n == 0) {
        break; /* EOF */
    }
    if (n < 0) {
        if (errno == EINTR) {
            continue;
        }
        perror("read");
        break;
    }

    /* Process exactly n bytes; do not assume buffer is NUL-terminated */
}
~~~

The snippet uses `errno` and `EINTR`, so `errno.h` must be included. Data read from a file can be text or binary; do not use `strlen` or string functions unless the data is guaranteed to end with a NUL byte.

## 6. Writing files with write()

`write()` writes up to the requested number of bytes from a buffer:

~~~c
const char message[] = "Hello, file system\n";
ssize_t n = write(fd, message, sizeof(message) - 1);
if (n == -1) {
    perror("write");
} else if ((size_t)n < sizeof(message) - 1) {
    /* Partial write: unwritten data remains */
}
~~~

`write` can write fewer bytes than requested. This can happen with pipes, sockets, signals, resource limits, or devices. Programs need to loop to write the remaining data.

### The write_all() function

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all(int fd, const void *buffer, size_t length) {
    const char *p = buffer;
    size_t done = 0;

    while (done < length) {
        ssize_t n = write(fd, p + done, length - done);
        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        done += (size_t)n;
    }
    return 0;
}
~~~

The function handles partial writes and retries when the call is interrupted by a signal before any bytes are written. If `write` has written part of the data before being interrupted, it normally returns the number of bytes written; the loop updates the pointer and continues with the rest.

## 7. Read/write position, lseek(), and O_APPEND

For regular files, the open file description holds the **file offset**—the byte position of the next read or write operation. After a successful `read` or `write`, the offset typically advances by the number of bytes actually processed.

`lseek()` changes the offset:

~~~c
off_t position = lseek(fd, 0, SEEK_SET);
if (position == (off_t)-1) {
    perror("lseek");
}
~~~

Reference points:

- `SEEK_SET`: from the start of the file.
- `SEEK_CUR`: from the current position.
- `SEEK_END`: from the end of the file.

If multiple FDs share the same open file description, they share the offset. Pipes and sockets do not support normal seeking; `lseek` may fail with `ESPIPE`.

`O_APPEND` requires each write operation to place the write position at the end of the file under append semantics. This is useful for logs, though it does not turn a sequence of multiple `write` calls into a single atomic record. If multiple processes write concurrently, you need to design write sizes and counts, use locking, or use a dedicated writer when interleaving must be avoided.

## 8. Closing files with close()

`close(fd)` releases the file descriptor in the process's FD table. When no references remain to the open file description, the kernel can release the corresponding open state.

~~~c
if (close(fd) == -1) {
    perror("close");
}
~~~

Closing FDs promptly helps avoid resource leaks. Every successful `open` should have a code path guaranteeing `close`, even if an intermediate read/write operation fails.

However, **`close` does not mean the data is durable on the storage device**. For regular files, `write` may only update the page cache; the kernel can write data down to the device later. If an application needs to request data synchronization, look at `fsync` or `fdatasync`.

Some delayed write errors may only be reported on `fsync` or `close`. Therefore, if data matters, do not ignore the return values of these operations.

On Linux, when `close` returns `EINTR`, the FD has usually already been released; do not blindly retry `close` because the FD number may already have been reused. Exact behavior varies across Unix-like systems; cross-platform programs should follow the documentation of the target system.

## 9. Renaming or moving files with rename()

`rename(oldpath, newpath)` changes the name or location of a directory entry:

~~~c
if (rename("draft.txt", "final.txt") == -1) {
    perror("rename");
}
~~~

If both paths reside on the same file system, `rename` is usually an atomic operation with respect to namespace observation: other processes see either the old name or the new name in its before/after state, never an intermediate partially copied stage. This is very useful when publishing a completely written file.

Points to note:

- If the target is an existing regular file, `rename` can replace the target directory entry according to system rules.
- If the source and target reside on two different file systems, `rename` typically fails with `EXDEV`.
- Permissions on parent directories and file-type conditions can cause `rename` to fail.
- Renaming a symbolic link moves the link entry; it does not rename the target that the link points to.
- Namespace-atomic `rename` does not by itself guarantee the change is persisted across a power loss.

Do not use a "delete target first, then rename source" workflow if an atomic update is needed: between the two operations, the target name may not exist. Use `rename` directly when replacement semantics are appropriate.

## 10. Deleting filenames with unlink()

`unlink(path)` removes a directory entry:

~~~c
if (unlink("old-report.txt") == -1) {
    perror("unlink");
}
~~~

For a regular file, `unlink` removes one name referencing the inode. If the inode has no remaining hard links and no processes keep the file open, the file system can reclaim the corresponding data and metadata.

If a process still holds an open FD, it can continue reading/writing through that FD after the filename has been unlinked. The file is no longer accessible by the deleted name, yet the data object continues to exist until the last open reference is closed and other reclamation conditions are met.

~~~mermaid
flowchart TD
    NAME["Directory entry: data.log"] --> INODE["Inode"]
    FD["Open FD"] --> OFD["Open file description"]
    OFD --> INODE
    UNLINK["unlink(data.log)"] --> REMOVE["Remove directory entry"]
    REMOVE -.->|"FD still open"| INODE
    INODE --> FREE["Reclaim when no links and no open references remain"]
~~~

`unlink` is not an absolute secure-deletion tool. On file systems with journals, copy-on-write, snapshots, SSDs, or backups, old data can remain in other copies or physical regions. To protect sensitive data, design proper encryption and key management rather than relying on `unlink` to guarantee physical overwriting.

To delete an empty directory, use `rmdir()`. Regular `unlink` does not delete directories. Deleting a directory tree requires traversing each entry and handling symlinks carefully; do not follow symlinks outside the intended scope.

## 11. Creating temporary files and updating files safely

A common mistake is directly overwriting a configuration or data file while another application is reading it. If the process stops mid-write, the file may contain only part of the new content.

A commonly used update pattern:

1. Create a new temporary file in the same directory as the target file.
2. Write all the new content to the temporary file.
3. Call `fsync` if you need to request flushing the file's data to the storage device.
4. Close the temporary file and check for errors.
5. Use `rename` to replace the target name with the new file.
6. If durability of the name change across crashes is needed, `fsync` the parent directory.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Tmp as Temp file
    participant FS as File system
    App->>FS: open temp with O_CREAT | O_EXCL
    FS-->>App: FD
    App->>Tmp: write all new content
    App->>FS: fsync(temp FD)
    App->>FS: close(temp FD)
    App->>FS: rename(temp, target)
    FS-->>App: Target name points to new content
    App->>FS: fsync(parent directory) if durability needed
~~~

The temporary file should be on the same file system as the target so `rename` does not hit `EXDEV`. `O_CREAT | O_EXCL` helps avoid accidentally opening and overwriting an existing temporary name. In real applications, use `mkstemp` or safe temporary file creation APIs to generate unique names; do not invent time-based names without checking for races.

`rename` provides atomicity of the name change in the namespace, but crash durability is a separate matter. If surviving crashes or power loss is required, the ordering of `fsync` on the file, `rename`, and `fsync` on the directory must follow the file system and operating system documentation.

## 12. C stdio library: fopen(), fread(), fwrite(), fclose()

The C library provides a higher-level API than POSIX FDs. `fopen()` returns a `FILE` pointer instead of an FD number:

~~~c
FILE *fp = fopen("notes.txt", "r");
if (fp == NULL) {
    perror("fopen");
    return 1;
}

char buffer[256];
size_t n = fread(buffer, 1, sizeof(buffer), fp);
if (ferror(fp)) {
    perror("fread");
}

if (fclose(fp) == EOF) {
    perror("fclose");
}
~~~

Some commonly used `fopen` modes:

| Mode | Meaning |
|---|---|
| `r` | Open an existing file for reading |
| `w` | Open for writing; create new or truncate old file |
| `a` | Open for writing at the end; create if nonexistent |
| `r+` | Open an existing file for reading and writing |
| `w+` | Read/write; create new or truncate old file |
| `a+` | Read and write; write operations at the end of the file |

`fread` and `fwrite` operate in item counts, not necessarily bytes if `size` is greater than 1. For binary data, `size` of 1 is commonly used to get byte counts.

### Buffering in stdio

A `FILE` stream usually has user-space buffering:

- **Fully buffered:** written data is kept in the buffer until the buffer is full or flushed.
- **Line buffered:** usually flushes on encountering a newline on certain streams such as a terminal.
- **Unbuffered:** data is passed down to the lower layer immediately according to library mechanics.

`fflush(fp)` pushes data from the C library's buffer to the underlying I/O layer, but it does not by itself guarantee the data is durable on the device. If device synchronization is needed, flush the stream and then use `fsync(fileno(fp))` where appropriate. `fclose` also flushes and closes the stream; check its return value because errors can appear at this step.

Do not mix stdio operations and direct `read`/`write` on the same file without proper synchronization. The two layers have separate buffers and position state; mixing them can result in unexpected data ordering or offsets.

## 13. Distinguishing close, fflush, fsync, and fdatasync

| Operation | Main effect | What does it guarantee? |
|---|---|---|
| `fflush(FILE *)` | Pushes stdio user-space buffer to the I/O layer | Does not guarantee data has reached the device |
| `close(fd)` | Closes the FD, releasing the process's reference | Does not implicitly guarantee data durability |
| `fsync(fd)` | Requests synchronizing file data and required metadata | Requests the kernel to push changes to storage per system contract |
| `fdatasync(fd)` | Synchronizes data and metadata required to retrieve that data | May avoid synchronizing metadata unnecessary for reading the data back |

`fsync` is not an absolute guarantee against all hardware, firmware, or misreporting device failures. Actual durability also depends on the file system, driver, storage device, and the device's write cache.

When creating or renaming a file, calling `fsync` on the file's FD does not necessarily make the directory entry durable. If you need to ensure the new name still exists after a crash, the application typically also needs to `fsync` the parent directory after `rename` on systems that support it.

## 14. Access permissions and common errors

Common errors when performing file operations:

| `errno` | Common situation | How to check |
|---|---|---|
| `ENOENT` | Path or directory component does not exist | Check path and working directory |
| `EEXIST` | Created with `O_CREAT \| O_EXCL` but name already exists | Use a new name or handle existing file |
| `EACCES` / `EPERM` | Missing permissions or denied by protection policy | Check file permissions, parent directories, and user |
| `EISDIR` | Write operation inappropriate for a directory | Check object type |
| `ENOTDIR` | Intermediate path component is not a directory | Check each path component |
| `ENOSPC` | Out of disk space or inodes | Check file system and quota |
| `EDQUOT` | User/group quota exceeded | Check quota |
| `EMFILE` | Process has used all allowed FDs | Check for FD leaks and limits |
| `ENFILE` | System out of open file entries | Check system load and configuration |
| `EROFS` | Read-only file system | Check mount status |
| `EXDEV` | `rename` between two file systems | Use verified copy and replace on target file system |
| `EIO` | I/O error from lower layer | Check device, kernel logs, and data |

`errno` describes the error of the most recent call when a function returns an error value. Read `errno` before calling another function that might modify it. `perror` prints a readable message; `strerror` converts an `errno` code into a string.

## 15. Protecting paths and avoiding race conditions

You should not assume input paths are always trustworthy. If a program runs with elevated privileges and opens a user-supplied path, an attacker can swap a symbolic link or directory entry between the check step and the `open` step.

Some principles:

- Avoid the pattern of checking with `access()` and then calling `open()`; the path state can change between the two calls.
- When you need to create a new file without overwriting, use `O_CREAT | O_EXCL`.
- Set `O_CLOEXEC` immediately when creating an FD to avoid leaking across `exec`.
- Use a private directory with appropriate permissions for temporary files.
- For programs handling untrusted paths, consider `openat()` relative to a trusted directory FD and flags such as `O_NOFOLLOW` depending on the platform.
- Check the file type with `fstat()` on the already-open FD if security decisions depend on the object actually opened.

`O_NOFOLLOW` on Linux/POSIX usually affects only the final component of the path; it does not by itself resolve all symlink cases in parent directories. Linux has `openat2` with stronger resolve flags, but that is a Linux-specific API and is not available on every Unix-like system.

## 16. Practice with shell commands

In a separate lab directory, you can observe the equivalent operations at the shell level:

~~~bash
mkdir -p file-lab
cd file-lab
printf 'first line\nsecond line\n' > sample.txt
cat sample.txt
printf 'third line\n' >> sample.txt
cat sample.txt
cp sample.txt backup.txt
mv backup.txt renamed.txt
ls -l
rm renamed.txt
rm sample.txt
~~~

Meaning:

- `>` creates or truncates the file before writing.
- `>>` opens in append mode.
- `cat` reads and prints contents.
- `cp` creates a copy of a file.
- `mv` renames or moves a directory entry; across different file systems, the tool may have to copy and delete instead of an atomic rename.
- `rm` deletes a filename via an operation equivalent to `unlink` for regular files.

Only run delete commands inside a lab directory you created. Do not replace example paths with important data directories without checking carefully.

## 17. Integrated C example: create, write, read, rename, and delete

The following program executes the entire lifecycle within a working directory:

1. Create a temporary file with `O_CREAT | O_EXCL` so it does not overwrite a file with the same name.
2. Write the entire content, handling partial writes and `EINTR`.
3. Call `fsync` before closing the file.
4. Reopen and read data in chunks.
5. Rename the file using `rename`.
6. Delete the new name using `unlink`.

~~~c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <unistd.h>

static int write_all(int fd, const void *buffer, size_t length) {
    const char *p = buffer;
    size_t done = 0;

    while (done < length) {
        ssize_t n = write(fd, p + done, length - done);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        done += (size_t)n;
    }
    return 0;
}

int main(void) {
    char temporary[128];
    char final_name[128];
    const char content[] = "File lifecycle demo\nSecond line\n";
    char buffer[64];
    int fd = -1;
    int result = EXIT_FAILURE;

    int n = snprintf(temporary, sizeof(temporary),
                     "lifecycle-%ld.tmp", (long)getpid());
    if (n < 0 || (size_t)n >= sizeof(temporary)) {
        fprintf(stderr, "temporary path is too long\n");
        return EXIT_FAILURE;
    }
    n = snprintf(final_name, sizeof(final_name),
                 "lifecycle-%ld.txt", (long)getpid());
    if (n < 0 || (size_t)n >= sizeof(final_name)) {
        fprintf(stderr, "final path is too long\n");
        return EXIT_FAILURE;
    }

    fd = open(temporary,
              O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC,
              0600);
    if (fd == -1) {
        perror("open temporary");
        return EXIT_FAILURE;
    }

    if (write_all(fd, content, sizeof(content) - 1) == -1) {
        perror("write");
        goto cleanup;
    }
    if (fsync(fd) == -1) {
        perror("fsync");
        goto cleanup;
    }
    if (close(fd) == -1) {
        fd = -1;
        perror("close after write");
        goto cleanup;
    }
    fd = -1;

    fd = open(temporary, O_RDONLY | O_CLOEXEC);
    if (fd == -1) {
        perror("open for read");
        goto cleanup;
    }

    for (;;) {
        ssize_t count = read(fd, buffer, sizeof(buffer));
        if (count == 0)
            break;
        if (count < 0) {
            if (errno == EINTR)
                continue;
            perror("read");
            goto cleanup;
        }
        if (write_all(STDOUT_FILENO, buffer, (size_t)count) == -1) {
            perror("write stdout");
            goto cleanup;
        }
    }

    if (close(fd) == -1) {
        fd = -1;
        perror("close after read");
        goto cleanup;
    }
    fd = -1;

    if (rename(temporary, final_name) == -1) {
        perror("rename");
        goto cleanup;
    }

    if (unlink(final_name) == -1) {
        perror("unlink");
        goto cleanup;
    }

    puts("rename and unlink completed");
    result = EXIT_SUCCESS;

cleanup:
    if (fd >= 0)
        (void)close(fd);
    if (result != EXIT_SUCCESS)
        (void)unlink(temporary);
    return result;
}
~~~

Compile and run:

~~~bash
gcc -Wall -Wextra -std=c11 lifecycle.c -o lifecycle
./lifecycle
~~~

The program uses temporary and target names tied to the PID to reduce collision risk in the lab directory. The file is created with mode `0600`, meaning only the owner has read/write permission before applying `umask`. The program calls `fsync` for the file data; the example does not call `fsync` on the parent directory and therefore does not fully illustrate guaranteeing the filename persists after power loss. After running successfully, the filename has been renamed and then unlinked.

`rename` can replace an existing regular file at `final_name`. Run the example in a separate lab directory; if you need to preserve an existing target file, choose another target name or use a non-replacing rename mechanism appropriate for your operating system.

## 18. Lab exercises and analysis questions

Perform in a separate directory:

1. Create a text file and write three lines.
2. Open the file read-only, read using an 8-byte buffer, and print the number of bytes each `read` returns.
3. Open the file with `O_WRONLY | O_APPEND` and append a line.
4. Reopen the file with `O_WRONLY | O_TRUNC` and observe the old content being erased. Perform this only on a lab file.
5. Create a new file with `O_CREAT | O_EXCL`; try creating the same name again and observe `EEXIST`.
6. Rename the file and then delete the name with `unlink`.
7. Open a file, unlink its name while the FD is still open, then continue reading through the FD, and finally `close`.
8. Compare `fflush`, `fclose`, and `fsync` by reading the API documentation and identifying which layer each operation handles.

Answer:

1. Why can `read` return fewer bytes than requested without being an error?
2. Why must `write` be looped to handle partial writes?
3. How does `O_CREAT` differ from `O_EXCL`? Why are the two flags often combined when creating a new name?
4. What happens when opening an existing file with `O_TRUNC`?
5. How does `rename` within the same file system differ from copy-then-delete?
6. Why can an unlinked file still be read through an open FD?
7. Does `close` guarantee data is already on the storage device?
8. When updating an important configuration, why should you write a temporary file and then `rename`?
9. Why do `fsync` on a file and `fsync` on a directory serve different purposes?
10. Why should you not use `access()` followed by `open()` to check permissions on an untrusted path?

## 19. Common misconceptions

1. **Assuming `open` reads the whole file:** `open` only sets up open state and returns an FD.
2. **Assuming `read` always returns all requested bytes:** `read` returns at most the requested count; partial reads and EOF must be handled.
3. **Assuming `write` always writes everything:** `write` can return fewer bytes than requested.
4. **Assuming `O_CREAT` always creates a new file:** if the name already exists, `open` can open that file unless `O_EXCL` is used.
5. **Assuming `O_TRUNC` only erases when calling `write`:** the file can be truncated as soon as `open` succeeds with the appropriate flags.
6. **Assuming `rename` always copies data:** `rename` on the same file system usually updates directory entries; across file systems it may fail with `EXDEV`.
7. **Assuming `unlink` immediately erases physical data:** `unlink` removes the name; data is reclaimed when no links and open references remain, depending on file system mechanisms.
8. **Assuming `close` is equivalent to `fsync`:** `close` releases the FD; it does not implicitly sync data to the device.
9. **Assuming `fflush` guarantees durability:** `fflush` only pushes the stdio buffer down to the underlying I/O layer.
10. **Assuming deleting a file means secure erasure:** journals, snapshots, copy-on-write, and SSDs can retain copies of the data.
11. **Assuming checking a path before `open` is safe enough:** the path can be altered between the two operations.
12. **Assuming every FD is seekable:** pipes and sockets are streams and do not support normal `lseek`.

## 20. Key takeaways

Create and open files using `open` with the appropriate access mode and flags; `O_CREAT` creates when absent, `O_EXCL` prevents overwriting an existing name, `O_TRUNC` clears old content, and `O_APPEND` writes at the end. `read` and `write` handle actual byte counts, so programs must handle partial I/O, `EINTR`, and EOF. `close` releases the FD but does not itself guarantee durable data.

`rename` changes directory entries and is usually atomic within the same file system; `unlink` removes a name, though the file object can continue existing while open FDs or other hard links remain. `fopen`/`fread`/`fwrite`/`fclose` provide a buffered stdio layer; `fflush`, `close`, and `fsync` serve different roles. For critical data, create a temporary file, write completely, synchronize when needed, and then `rename` to publish the new content. **Clearly understanding the differences among filename, file object, FD, buffers, and durability helps programs manipulate files correctly and safely.**
