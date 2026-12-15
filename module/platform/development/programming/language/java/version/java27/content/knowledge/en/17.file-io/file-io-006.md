# Monitoring Directory Changes with WatchService

In Java 27, **WatchService** in the **java.nio.file** API allows an application to register to monitor file system-reported changes for entries inside a directory. Common scenarios include detecting newly arriving files, recognizing deleted files, updating indexes, refreshing caches, or triggering a processing step when input data changes.

The key components include:

- **WatchService:** the service that receives change notifications from the file system.
- **WatchKey:** an object representing a watch registration and holding pending events.
- **WatchEvent:** information about a change, such as creation, deletion, or modification of an entry.
- **Path:** represents the watched directory and the relative path of the changed entry.

Conceptual diagram:

~~~text
Directory data/
      |
      | register ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY
      v
  WatchService
      |
      | take() / poll()
      v
    WatchKey
      |
      | pollEvents()
      v
  WatchEvent<?> ------> process change
      |
      | reset()
      v
    wait again
~~~

**WatchService is a notification mechanism, not a complete, guaranteed-exact log of every file operation.** Events can be coalesced, delayed, or lost if queue overflow occurs. A reliable design understands the API's limits and incorporates a **state rescan** mechanism when needed.

This article focuses on current Java 27 capabilities and safe usage rules, without relying on outdated behavior or details specific to a single JVM build.

## 1. When Should You Use WatchService?

WatchService is useful when an application needs to **react to file system changes** without continuously polling the entire directory on a tight interval.

Examples:

1. A data ingestion program receives a notification when a new file is placed into an input directory.
2. A development tool monitors configuration or source files and triggers a reload step.
3. A service updates an index when files are added or removed.
4. A synchronization program marks paths that need rechecking.

However, WatchService is not suitable if the application requires every change to be recorded **exactly once**, in strict global order, or with zero drops under arbitrary load. Those requirements usually call for state reconciliation, durable event logs, or a dedicated protocol at the data-system level.

### WatchService vs. Periodic Directory Polling

| Criterion | WatchService | Periodic directory polling |
|---|---|---|
| Detection mechanism | Receives notifications from the file system provider's watch mechanism | Re-reads the state of entries in the directory |
| Latency | Depends on provider, OS, and load | Depends on polling interval |
| Overhead | Can avoid many unnecessary scans | Every scan must traverse entries |
| Missed events | Events may be coalesced, dropped, or trigger OVERFLOW | Intermediate states between two scans may be missed |
| Final state reconciliation | Needs a rescan when events are incomplete | Each scan directly yields a state snapshot |
| Subdirectory monitoring | Must register subdirectories individually | Can traverse directory trees directly |

Many real-world systems combine **WatchService for fast signaling** with **periodic or fallback rescans to verify actual state**.

## 2. Core Classes and Interfaces

Common types reside in the **java.nio.file** package.

| Component | Role |
|---|---|
| **WatchService** | Receives WatchKeys with pending events; closable via **close()** |
| **WatchKey** | Represents a registration; provides **pollEvents()**, **reset()**, **cancel()**, **isValid()**, and **watchable()** |
| **WatchEvent<T>** | Carries **kind()**, **count()**, **context()** |
| **WatchEvent.Kind<T>** | Event type |
| **StandardWatchEventKinds** | Defines **ENTRY_CREATE**, **ENTRY_DELETE**, **ENTRY_MODIFY**, **OVERFLOW** |
| **Path** | Watched directory and changed entry name |
| **FileSystem** | Provides **newWatchService()** |
| **Files** | Checks, reads, and rescans file system state |

Three standard event kinds commonly registered:

~~~java
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;
~~~

General meaning:

- **ENTRY_CREATE:** an entry was created or appeared in the watched directory.
- **ENTRY_DELETE:** an entry was deleted or disappeared from the watched directory.
- **ENTRY_MODIFY:** a modification was reported for the entry, as defined and detected by the provider.
- **OVERFLOW:** signal indicating events may have been lost or dropped; state must be re-examined rather than relying solely on received events.

Exact supported event kinds, latency, and granularity vary by file system provider.

## 3. Creating a WatchService and Registering a Directory

A **WatchService** is obtained from the appropriate **FileSystem**:

~~~java
import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.WatchService;

try (WatchService watcher =
             FileSystems.getDefault().newWatchService()) {
    // Register directories and read events.
}
~~~

**WatchService** implements **Closeable**, so try-with-resources ensures **close()** is called when leaving scope.

If a **Path** belongs to a non-default file system, obtain the watch service from that path's provider:

~~~java
WatchService watcher = directory.getFileSystem().newWatchService();
~~~

This resource must also be closed after use. Do not assume every provider supports change watching with identical capabilities and behavior.

### Registering a Path

~~~java
import java.nio.file.Path;
import java.nio.file.WatchKey;

import static java.nio.file.StandardWatchEventKinds.*;

Path directory = Path.of("data");

try (WatchService watcher =
             directory.getFileSystem().newWatchService()) {

    WatchKey key = directory.register(
            watcher,
            ENTRY_CREATE,
            ENTRY_DELETE,
            ENTRY_MODIFY
    );

    System.out.println(key.isValid());
}
~~~

For registration to succeed, **directory** must be a valid directory, the provider must support watching, and the application must hold required permissions. Registration can throw **IOException** or exceptions related to the provider, closed service state, or invalid arguments.

**Registering a directory does not watch its subdirectories.** Standard events apply to direct entries in the registered directory. Recursive watching is covered in a later section.

### Do Not Register OVERFLOW as an Ordinary Watch Event

In most examples, applications register **ENTRY_CREATE**, **ENTRY_DELETE**, and **ENTRY_MODIFY**. **OVERFLOW** is a special condition that WatchService may emit even when omitted from the registered event list.

Therefore, your event-processing code must include an **OVERFLOW** branch, without needing to register **OVERFLOW** like an ordinary create/delete/modify operation.

## 4. Complete Example: Watching a Single Directory

The following program compiles with current Java syntax. It watches **one directory**, prints each affected path along with its event kind, and calls **reset()** after processing each WatchKey.

Save as **DirectoryWatcherDemo.java**:

~~~java
import java.io.IOException;
import java.nio.file.ClosedWatchServiceException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;
import static java.nio.file.StandardWatchEventKinds.OVERFLOW;

public final class DirectoryWatcherDemo {
    private DirectoryWatcherDemo() {}

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.err.println(
                    "Usage: java DirectoryWatcherDemo <directory>");
            return;
        }

        Path directory =
                Path.of(args[0]).toAbsolutePath().normalize();

        if (!Files.isDirectory(directory)) {
            System.err.println("Not a directory: " + directory);
            return;
        }

        try (WatchService watcher =
                     directory.getFileSystem().newWatchService()) {

            directory.register(
                    watcher,
                    ENTRY_CREATE,
                    ENTRY_DELETE,
                    ENTRY_MODIFY
            );

            System.out.println("Watching: " + directory);

            while (true) {
                WatchKey key;

                try {
                    key = watcher.take();
                } catch (InterruptedException exception) {
                    Thread.currentThread().interrupt();
                    System.out.println("Watcher interrupted");
                    break;
                } catch (ClosedWatchServiceException exception) {
                    break;
                }

                for (WatchEvent<?> event : key.pollEvents()) {
                    if (event.kind() == OVERFLOW) {
                        System.err.println(
                                "OVERFLOW: rescan directory required");
                        continue;
                    }

                    Object context = event.context();

                    if (!(context instanceof Path relativeName)) {
                        System.err.println(
                                "Unexpected event context: " + context);
                        continue;
                    }

                    Path changed =
                            directory.resolve(relativeName).normalize();

                    System.out.printf(
                            "%s: %s (count=%d)%n",
                            event.kind().name(),
                            changed,
                            event.count()
                    );
                }

                if (!key.reset()) {
                    System.out.println(
                            "Watch registration is no longer valid");
                    break;
                }
            }
        }
    }
}
~~~

Example usage in a terminal:

~~~text
javac DirectoryWatcherDemo.java
java DirectoryWatcherDemo watched
~~~

Before running, create the **watched** directory using your operating system or file manager. In another terminal, create, modify, and delete a file inside this directory.

Output may look similar to:

~~~text
Watching: .../watched
ENTRY_CREATE: .../watched/sample.txt (count=1)
ENTRY_MODIFY: .../watched/sample.txt (count=1)
ENTRY_DELETE: .../watched/sample.txt (count=1)
~~~

**This is only an example of possible output**, not a guaranteed event order or count. One write can produce multiple **ENTRY_MODIFY** events, creating a file can be accompanied by a modify event, and different providers may report different sequences.

The program uses **watcher.take()** to wait indefinitely when no events are ready. In a production system, you need controlled shutdown handling, **OVERFLOW** rescan logic, and an appropriate work-dispatching policy.

## 5. Steps in the Event-Processing Loop

Basic processing pattern:

~~~java
while (true) {
    WatchKey key = watcher.take();

    for (WatchEvent<?> event : key.pollEvents()) {
        // Handle event.
    }

    boolean valid = key.reset();
    if (!valid) {
        break;
    }
}
~~~

Three critical operations:

1. **take()** waits until a WatchKey is signaled as ready.
2. **pollEvents()** retrieves and drains pending events from the key for processing.
3. **reset()** resets the key after processing so it can be signaled again on future changes.

Never omit **reset()**. If a key is not properly reset, the application will not receive subsequent notifications as expected.

### WatchKey State Machine

The main states can be visualized as:

~~~text
     READY
       |
       | change detected
       v
    SIGNALED -----> key queued in WatchService
       |
       | take()/poll() retrieves key
       v
  process pollEvents()
       |
       | reset()
       +----------> READY if still valid
       |
       +----------> INVALID if registration is no longer valid
~~~

While a key is **SIGNALED**, new events may still be recorded or coalesced according to provider rules. After **reset()**, if matching events are already pending, the key can immediately be signaled again.

**A WatchKey does not represent a single event.** One key can hold multiple **WatchEvent** items; always iterate over the list returned by **pollEvents()**.

## 6. Retrieving Events with take(), poll(), and poll(timeout)

**WatchService** provides three ways to retrieve a WatchKey:

| Method | Behavior | When to use |
|---|---|---|
| **take()** | Blocks until a key is available or waiting is interrupted/service closed | Dedicated event-receiving loop |
| **poll()** | Returns a key immediately if available, or **null** | Non-blocking check |
| **poll(long timeout, TimeUnit unit)** | Waits up to the specified time, then returns a key or **null** | Periodically checking stop flags or other tasks |

Timeout example:

~~~java
import java.util.concurrent.TimeUnit;

WatchKey key = watcher.poll(5, TimeUnit.SECONDS);

if (key == null) {
    System.out.println("No events within five seconds");
} else {
    for (WatchEvent<?> event : key.pollEvents()) {
        System.out.println(event.kind().name());
    }

    if (!key.reset()) {
        System.out.println("Registration invalid");
    }
}
~~~

This snippet assumes **watcher** was already created and a directory was registered. **poll(timeout)** can also throw **InterruptedException**, so the enclosing method must handle or declare it.

### Do Not Spin in an Unthrottled poll() Loop

~~~java
// Avoid busy-waiting loops:
while (true) {
    WatchKey key = watcher.poll();
    // If null and no wait mechanism exists, this loop can burn high CPU.
}
~~~

If you want to wait for events, **take()** or **poll(timeout)** is a far more natural choice than unbounded continuous polling.

## 7. WatchEvent.kind(), count(), and context()

Each event carries three main pieces of information:

~~~java
WatchEvent.Kind<?> kind = event.kind();
int count = event.count();
Object context = event.context();
~~~

### kind(): Event Kind

For standard kinds:

~~~java
if (event.kind() == ENTRY_CREATE) {
    // Entry appeared.
} else if (event.kind() == ENTRY_DELETE) {
    // Entry disappeared.
} else if (event.kind() == ENTRY_MODIFY) {
    // Provider reported entry modification.
} else if (event.kind() == OVERFLOW) {
    // Events may have been lost: state reconciliation required.
}
~~~

Comparisons with **StandardWatchEventKinds** identify the standard event types the application cares about.

### count(): Number of Coalesced Events

A single **WatchEvent** may represent multiple equivalent occurrences coalesced together, reflected by **count()**.

~~~java
System.out.println(
        event.kind().name() + " x" + event.count());
~~~

Do not interpret **count()** as an exact count of user operations. Providers may coalesce or drop events; **count()** only describes the delivered event count under WatchService rules.

### context(): Relative Entry Name

For standard **ENTRY_CREATE**, **ENTRY_DELETE**, and **ENTRY_MODIFY** on a directory, context is typically a **relative Path** naming the changed entry inside the registered directory.

Example:

~~~text
Watched directory: /project/input
Event context:     data.csv
Combined path:     /project/input/data.csv
~~~

Handling code:

~~~java
Object context = event.context();

if (context instanceof Path relativeName) {
    Path fullPath = directory.resolve(relativeName);
    System.out.println(fullPath);
}
~~~

**Do not assume context is an absolute path.** When watching multiple directories, resolve context against the **exact directory belonging to that WatchKey**, not an arbitrary fixed directory.

For **OVERFLOW**, do not try to cast **context()** to a Path; handle that event kind separately.

## 8. What Do ENTRY_CREATE, ENTRY_DELETE, and ENTRY_MODIFY Mean in Practice?

### ENTRY_CREATE

A create event can fire when:

- A new file is created in the watched directory.
- A new subdirectory appears.
- An entry is moved or renamed into the directory, depending on how the provider reports the operation.

**ENTRY_CREATE does not guarantee the file has finished being written and is ready for immediate processing.** Another program may still be writing data, or the entry might be deleted before the watcher reads it.

Example:

~~~java
if (event.kind() == ENTRY_CREATE) {
    Path path = directory.resolve((Path) event.context());

    if (Files.isRegularFile(path)) {
        System.out.println("File currently exists: " + path);
    }
}
~~~

Here, **Files.isRegularFile(path)** is a point-in-time check, not a guarantee that the file will continue to exist throughout processing.

### ENTRY_DELETE

By the time **ENTRY_DELETE** is received, the entry may already be gone:

~~~java
if (event.kind() == ENTRY_DELETE) {
    Path deleted = directory.resolve((Path) event.context());

    System.out.println("Removed: " + deleted);
}
~~~

You cannot assume **Files.readString(deleted)** can read the pre-deletion content. If you need previous versions of data, the application must store snapshots or cache contents beforehand.

### ENTRY_MODIFY

A single write or metadata change may generate one or more modify notifications depending on the provider.

~~~java
if (event.kind() == ENTRY_MODIFY) {
    Path changed = directory.resolve((Path) event.context());
    System.out.println("Check current state of " + changed);
}
~~~

It is better to treat **ENTRY_MODIFY** as a signal that **state should be rechecked**, rather than proof that writing finished and changed exactly once.

### Rename or Move

There is no universal standard event named **ENTRY_RENAME** in **StandardWatchEventKinds**. A rename/move operation may be reported as delete and create notifications, or in other provider-specific ways. Never rely on always receiving a clean delete-create pair to infer exact rename relationships.

## 9. OVERFLOW: Lost or Dropped Events

**OVERFLOW** is a condition that must be designed for from the start. When too many changes occur, the queue or underlying watch mechanism may fail to retain every notification.

~~~java
for (WatchEvent<?> event : key.pollEvents()) {
    if (event.kind() == OVERFLOW) {
        System.err.println("Events may have been lost");
        // Trigger rescan and state reconciliation.
        continue;
    }

    // Normal event handling.
}
~~~

Simply ignoring **OVERFLOW** can leave an application's index or cache **out of sync with the actual state** of the directory.

### Recovery Strategy

A sound approach:

1. Maintain previously tracked state—such as known paths, metadata, or content fingerprints.
2. On **OVERFLOW**, mark the current state as **needing reconciliation**.
3. Re-traverse the directory using **Files.list()**, **DirectoryStream**, or **Files.walkFileTree()** as needed.
4. Reconcile the scanned state against the prior index, detecting newly present or vanished entries.
5. For files that still exist, recheck relevant data; do not compare names alone if the application cares about contents.
6. Continue receiving events and reconcile again if needed to catch changes occurring during the scan.

Example helper collecting current direct entry names:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

static Set<Path> snapshotEntries(Path directory) throws IOException {
    try (Stream<Path> entries = Files.list(directory)) {
        return entries
                .map(Path::getFileName)
                .collect(Collectors.toSet());
    }
}
~~~

**snapshotEntries()** reads entry names at traversal time and closes the Stream from **Files.list()**. This is an example of **reconciling a list of names**, not an atomic record of all changes, and it will not detect content edits to a file whose name stays unchanged.

For critical systems, design domain-specific snapshots (size, modification time, content, or version) and accept that scanning a changing directory **does not automatically produce a consistent transaction**.

## 10. Race Conditions: Event Arrives After the File Changed Again

WatchService reports that **an event was detected**; it does not lock the file to preserve state until the application processes it.

Example sequence:

~~~text
App A: creates report.csv
             |
WatchService: emits ENTRY_CREATE
             |
App A: writes more data and renames file
             |
App B: receives WatchKey
             |
App B: checks report.csv (may no longer exist)
~~~

Therefore:

- **Files.exists(path)** or **Files.isRegularFile(path)** only confirms state at check time, not that a subsequent operation will succeed.
- Do not treat a single **ENTRY_CREATE** as a guarantee that the file is ready to read.
- If opening a file fails because it was deleted/moved or platform-locked, handle the error appropriately rather than assuming the watcher malfunctioned.
- When processing input files, applications should use a protocol confirming file completion when required.

### Temp-File Write Followed by Publishing Target Name

If you control the **data writer**, one way to reduce the risk of reading incomplete files is:

1. Write all data into a separate temporary file in the same directory or compatible file store.
2. Close the write stream and verify the data.
3. Move the temporary file to the target name when ready, using move/atomic move if supported by the file system.
4. On the watcher side, watch for the agreed target name and open it for reading.

Conceptual example:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path temporary = Path.of("data", "report.tmp");
Path published = Path.of("data", "report.csv");

// temporary was already written and closed in the preceding step.
Files.move(
        temporary,
        published,
        StandardCopyOption.ATOMIC_MOVE
);
~~~

**ATOMIC_MOVE is not supported by every file system or situation**; the call can throw **AtomicMoveNotSupportedException**. Design an appropriate fallback and existing-target policy. More importantly, a successful move does not turn WatchService into a lossless event channel: readers still need to verify state and recover from **OVERFLOW**.

If you do not control the file producer, you can wait for the file to stabilize, periodically check length/metadata, or receive a separate completion signal from the source; bound wait times and handle errors instead of looping forever.

## 11. Watching Multiple Directories

A single WatchService can register multiple directories within provider limits. Each registration returns a **WatchKey**; when receiving a key, you need to know which directory it represents.

You can maintain a **Map<WatchKey, Path>**:

~~~java
import java.nio.file.Path;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.util.HashMap;
import java.util.Map;

Map<WatchKey, Path> directories = new HashMap<>();

WatchKey keyA = dirA.register(
        watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);
directories.put(keyA, dirA);

WatchKey keyB = dirB.register(
        watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);
directories.put(keyB, dirB);
~~~

This snippet assumes **dirA**, **dirB**, and **watcher** are already declared with appropriate exception handling.

When receiving events:

~~~java
WatchKey key = watcher.take();
Path watchedDirectory = directories.get(key);

if (watchedDirectory != null) {
    for (WatchEvent<?> event : key.pollEvents()) {
        if (event.kind() == OVERFLOW) {
            // Rescan the appropriate directory.
            continue;
        }

        if (event.context() instanceof Path relative) {
            Path changed = watchedDirectory.resolve(relative);
            System.out.println(changed);
        }
    }
}

if (!key.reset()) {
    directories.remove(key);
}
~~~

**key.watchable()** also returns the registered Watchable object. For Path registrations, that is the corresponding Path; keeping an explicit map remains useful when managing metadata or lifecycles across many directories.

Never resolve the context of a key belonging to **dirB** against **dirA**. That produces a wrong path and can cause the application to process the wrong file.

## 12. WatchService Does Not Automatically Watch Recursively

Registering a root directory does not watch its subdirectories. Example:

~~~text
workspace/
├── a.txt
└── nested/
    └── b.txt
~~~

When registering only **workspace/**, the application generally observes changes to **a.txt** and the **nested/** entry itself in the root directory, but **does not automatically** receive changes deep inside **nested/**.

To watch an entire directory tree, a general approach is:

1. Traverse existing directories using **Files.walkFileTree()**.
2. Register **each directory** with the WatchService.
3. Maintain a map from WatchKey to Path.
4. When a new directory appears, register it along with any subdirectories that may already have been created inside it.
5. When a key becomes invalid, remove its registration from the map.
6. On **OVERFLOW**, rescan and reconcile **the entire** affected scope.

Helper snippet for registering a directory tree:

~~~java
import java.io.IOException;
import java.nio.file.BasicFileAttributes;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.util.Map;

import static java.nio.file.StandardWatchEventKinds.*;

static void registerTree(
        Path root,
        WatchService watcher,
        Map<WatchKey, Path> directories) throws IOException {

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult preVisitDirectory(
                Path dir,
                java.nio.file.attribute.BasicFileAttributes attrs)
                throws IOException {

            WatchKey key = dir.register(
                    watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);
            directories.put(key, dir);

            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

This snippet is a helper function, not a complete program. **BasicFileAttributes** resides in **java.nio.file.attribute**; writing out the package in the parameter clarifies the exact type used.

**Files.walkFileTree()** by default does not follow symbolic links to other directories. If you choose to follow links, design policies for cycles, permissions, allowed watch scope, and resource limits.

### Handling Newly Created Directories

Upon receiving **ENTRY_CREATE**, check whether the new entry is currently a directory:

~~~java
import java.nio.file.LinkOption;

if (event.kind() == ENTRY_CREATE
        && event.context() instanceof Path relative) {

    Path created = watchedDirectory.resolve(relative);

    if (Files.isDirectory(created, LinkOption.NOFOLLOW_LINKS)) {
        registerTree(created, watcher, directories);
    }
}
~~~

This snippet assumes **watchedDirectory**, **watcher**, **directories**, and **event** exist inside the event loop.

There is a **race window**: the new directory may already contain files before the application registers it. Changes made before registration may not be delivered as events. Therefore, after registering a new subtree, the application should scan its contents to discover pre-existing entries rather than relying solely on subsequent events.

Additionally, **Files.isDirectory()** can return false because the entry was already deleted or due to an I/O error. Do not treat a false result as proof that the entry was never a directory.

## 13. Recursive Watching Example with WatchKey Management

The example below illustrates an event loop watching multiple directories and registering newly created subdirectories automatically. It demonstrates key management, though it **is not a full reconciliation system**: **OVERFLOW** notifications and changes occurring during registration/scanning must be handled in production applications.

Save as **RecursiveWatcherDemo.java**:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashMap;
import java.util.Map;

import static java.nio.file.StandardWatchEventKinds.*;

public final class RecursiveWatcherDemo {
    private final WatchService watcher;
    private final Map<WatchKey, Path> directories = new HashMap<>();

    private RecursiveWatcherDemo(WatchService watcher) {
        this.watcher = watcher;
    }

    private void registerTree(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult preVisitDirectory(
                    Path dir, BasicFileAttributes attributes)
                    throws IOException {

                WatchKey key = dir.register(
                        watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);
                directories.put(key, dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    private void run() throws InterruptedException {
        while (!directories.isEmpty()) {
            WatchKey key = watcher.take();
            Path directory = directories.get(key);

            if (directory == null) {
                key.reset();
                continue;
            }

            for (WatchEvent<?> event : key.pollEvents()) {
                if (event.kind() == OVERFLOW) {
                    System.err.println(
                            "OVERFLOW in " + directory
                            + ": rescan required");
                    continue;
                }

                if (!(event.context() instanceof Path relative)) {
                    continue;
                }

                Path changed = directory.resolve(relative).normalize();

                System.out.println(
                        event.kind().name() + ": " + changed);

                if (event.kind() == ENTRY_CREATE
                        && Files.isDirectory(
                                changed, LinkOption.NOFOLLOW_LINKS)) {
                    try {
                        registerTree(changed);
                        System.out.println(
                                "Registered new subtree: " + changed);
                        // Production code should also rescan the subtree.
                    } catch (IOException exception) {
                        System.err.println(
                                "Cannot register subtree "
                                + changed + ": " + exception);
                    }
                }
            }

            if (!key.reset()) {
                directories.remove(key);
                System.out.println(
                        "Stopped watching: " + directory);
            }
        }
    }

    public static void main(String[] args)
            throws IOException, InterruptedException {

        if (args.length != 1) {
            System.err.println(
                    "Usage: java RecursiveWatcherDemo <directory>");
            return;
        }

        Path root = Path.of(args[0]).toAbsolutePath().normalize();

        if (!Files.isDirectory(root)) {
            System.err.println("Not a directory: " + root);
            return;
        }

        try (WatchService watcher =
                     root.getFileSystem().newWatchService()) {

            RecursiveWatcherDemo app = new RecursiveWatcherDemo(watcher);

            app.registerTree(root);
            System.out.println("Watching tree: " + root);
            app.run();
        }
    }
}
~~~

Important notes:

- Every directory in the tree is registered individually.
- **Map<WatchKey, Path>** identifies the exact directory for each event.
- Upon **ENTRY_CREATE** for a directory, the program attempts to register that whole subtree.
- When **reset()** returns false, the key is removed from the map.
- If a directory is deleted and its key becomes invalid, the application stops using that key.
- Under heavy concurrent changes in the tree, events may be missed before a new subtree is registered.
- **OVERFLOW currently only logs a warning**: production code must add rescan and state-reconciliation logic.
- The program provides no interactive quit command; long-running services need a proper shutdown mechanism.

Never treat **recursive watching** as a simple on/off flag on WatchService. It is application-level logic managing multiple registrations and state reconciliation.

## 14. reset(), cancel(), and Invalid Keys

A WatchKey can become invalid when:

- The application explicitly calls **cancel()**.
- The watched directory or object is no longer permitted to be watched by the provider.
- The WatchService is closed.
- Another file system provider condition invalidates the registration.

Example:

~~~java
WatchKey key = directory.register(
        watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);

if (key.isValid()) {
    System.out.println("Registration valid");
}

key.cancel();
System.out.println(key.isValid()); // false
~~~

**cancel()** cancels the watch registration; it does not delete any directory or file on disk.

**reset()** returns a boolean indicating whether the key remains valid after resetting. When it returns **false**, remove that registration from your tracking structure and stop expecting further events from that key.

### Directory Deleted and Recreated

If a watched directory is deleted and later recreated with the same name, do not assume the old WatchKey automatically watches the new directory object.

The application must detect invalidation, re-verify the path, and **re-register** when appropriate. With a recursive watcher, re-registration may also require rescanning the directory tree to catch new subtrees.

## 15. Closing WatchService and Stopping the Event Loop

**WatchService** is a resource that must be closed when no longer needed:

~~~java
try (WatchService watcher =
             FileSystems.getDefault().newWatchService()) {
    // Register and process events.
}
~~~

When **close()** is called, WatchService stops accepting registrations and events per open-service rules, and associated keys become invalid. A thread blocked in **take()** may wake up with **ClosedWatchServiceException**.

A long-running application should have a controlled shutdown path, such as:

1. A lifecycle manager requests shutdown.
2. Close the WatchService to wake up the waiting thread.
3. The watcher thread catches **ClosedWatchServiceException** as a stop signal if closing was intentional.
4. Release related resources and await worker completion if required by the application contract.

Do not use **System.exit()** or abrupt termination as a normal resource-management strategy.

### InterruptedException

**take()** and **poll(timeout)** are interruptible operations:

~~~java
try {
    WatchKey key = watcher.take();
    // Handle key.
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    // Exit or propagate cancellation to the caller.
}
~~~

If you catch **InterruptedException** without rethrowing it, restore the interrupt flag with **Thread.currentThread().interrupt()** so the cancellation signal is not lost.

### WatchService and Concurrent Processing

Do not assume each event is dispatched on its own thread or that each event is an independent transaction. Usually, one dedicated thread pulls keys and dispatches bounded work to another processor for controllable execution.

If multiple threads process file contents, avoid sharing mutable **Map**s, indexes, or caches without proper synchronization. Receiving notifications from WatchService does not automatically make application data structures thread-safe.

## 16. Do Not Perform Heavy I/O Directly Inside the Event Loop

A common design mistake: on every **ENTRY_MODIFY**, immediately run a slow task directly on the thread calling **take()**.

Example:

~~~java
for (WatchEvent<?> event : key.pollEvents()) {
    // Slow work here delays pulling subsequent keys in the watcher loop.
    // parseLargeFile();
    // reindexWholeRepository();
}
key.reset();
~~~

When the watch loop cannot return to drain events fast enough, the queue fills up and increases the likelihood of **OVERFLOW**.

A practical architecture separates the two concerns:

~~~text
WatchService / WatchKey
          |
          v
    Detect path
          |
          v
    Bounded queue
          |
          v
  Content worker(s)
          |
          v
 Update index / state
~~~

Notes:

- **Keep the watch loop lightweight:** read events, resolve paths, mark work needed, reset the key.
- **Coalesce duplicate work:** multiple **ENTRY_MODIFY** events for the same path do not necessarily require immediate repeated reprocessing.
- **Bound the queue:** avoid unbounded allocation when file producers outpace workers.
- **Plan for overload:** mark a full rescan or index refresh needed rather than silently dropping data.
- **Provide a clean stop point:** on service shutdown, decide whether queued work finishes or cancels per contract.

Detecting via events and processing against current state is usually far more reliable than treating each event as an "execute once" command.

## 17. Debouncing and Avoiding Redundant Reprocessing

An editor may write a file using several small operations over a short window. WatchService may emit multiple consecutive change events.

Instead of processing every **ENTRY_MODIFY** immediately, an application can **debounce**:

1. When an event arrives for path **P**, store the latest detection timestamp.
2. If another event arrives for **P**, update the timestamp.
3. Wait for an application-configured quiet period.
4. Inspect the actual state of **P** and process it.
5. If further changes are detected during processing, mark **P** for reprocessing.

This is only a performance and stability optimization. **Debouncing does not guarantee a file write is finished**, especially if writes pause for long gaps or occur over a network file system.

For critical ingestion systems, a "write complete" publishing protocol, temp-file rename, or explicit completion signal is much more reliable than relying on a fixed timeout.

## 18. Securing Paths and Untrusted Data

A watcher application may monitor directories receiving files from external parties. Never treat event contents, filenames, or paths as inherently safe.

Key precautions:

- Use **Path.resolve()** to combine paths; avoid manual string concatenation with **/** or **\\**.
- Check file types and access permissions before processing, while recognizing state can change right after checking.
- Do not assume **ENTRY_CREATE** always refers to a regular file: it could be a directory, symbolic link, or another entry type.
- If the application may only process a specific directory tree, enforce clear path-scope and symbolic-link policies.
- A **normalize()** check does not prevent all out-of-scope accesses, especially when symbolic links or directory trees change concurrently.
- Never execute file contents merely because a new event arrived.
- Do not use WatchService as the sole security mechanism to prevent unauthorized changes; it does not provide a complete, tamper-proof audit log.

For new files, you can skip symbolic links if your application should not follow them:

~~~java
import java.nio.file.LinkOption;

if (event.kind() == ENTRY_CREATE
        && event.context() instanceof Path relative) {

    Path candidate = directory.resolve(relative);

    if (Files.isRegularFile(
            candidate, LinkOption.NOFOLLOW_LINKS)) {
        System.out.println("Regular file now: " + candidate);
    }
}
~~~

This snippet is only a point-in-time filter; it **does not provide TOCTOU protection** (*time-of-check to time-of-use*). When handling sensitive data, design file opening and interaction with platform-appropriate access restrictions and safety properties.

## 19. Operating System and File System Provider Differences

The standard Java API provides common WatchService, WatchKey, and WatchEvent abstractions, while the underlying mechanism is determined by the file system provider and operating system.

Factors that may vary:

- Which event kinds are supported and when they fire.
- Change detection latency.
- How similar events are coalesced.
- How file renames or moves are represented.
- Limits on how many directories can be watched.
- Behavior on network file systems, external drives, or virtual file systems.
- Registration invalidation when directories are deleted or become inaccessible.
- Handling of symbolic links and newly created subdirectories.

**Never base correctness on a single event sequence observed on one developer machine.** Test on the actual operating systems and file system types used in production.

### WatchService Does Not Guarantee Instant Detection

Even for local directories, notifications may not be delivered immediately after a write. If an application has strict processing latency requirements, define acceptable delays, timeout policies, and fallbacks instead of treating WatchService as hard real-time.

### Resource Limits

Registering many directories—especially large trees—can consume OS resources or hit provider limits. Bound the watch scope, log registration failures, close watchers no longer needed, and reconcile periodically when appropriate.

## 20. Troubleshooting and Common Scenarios

| Symptom | Possible cause | Resolution |
|---|---|---|
| No events arriving | Not registered, watching wrong directory, unsupported provider, or key not reset | Verify path, check registration, and ensure **take() → pollEvents() → reset()** cycle |
| **take()** blocks forever | No key signaled, wrong watch scope, or a timeout is needed | Use **poll(timeout)** when periodic checks are required; verify directory |
| Single file creation triggers multiple events | Provider emits both create and modify or coalesces differently | Design idempotent handling and deduplicate work per path |
| Events still arrive after deleting a file | Events delivered late; state already changed | Check current state; never assume the path still exists |
| Missing events in subdirectories | WatchService does not watch recursively automatically | Register each subdirectory; watch for new directories |
| **OVERFLOW** occurs | Queue or notification mechanism couldn't retain all events | Rescan and reconcile; remove heavy I/O from the watch loop |
| **reset()** returns false | Key is no longer valid | Remove key and consider re-registering if the directory exists |
| **ClosedWatchServiceException** thrown | Service was closed | Check lifecycle and shutdown signals |
| **InterruptedException** thrown | Waiting thread was interrupted | Honor cancellation; restore interrupt flag if caught without rethrowing |
| Registration fails | Not a valid directory, I/O error, or provider limitation | Check permissions, path, provider, and exception details |
| File processed while still being written | WatchService fires before producer finishes | Use atomic publish protocol or verify completion state |
| File move/rename doesn't emit expected events | No universal rename event contract | Track and reconcile state rather than relying on fixed event pairs |
| High CPU usage | Unthrottled **poll()** loop or repeated reprocessing | Use **take()**/**poll(timeout)**, debouncing, and bounded queues |
| Behavior differs between local and network drives | Different underlying provider mechanisms | Test in target deployment environment with fallback rescans |

## 21. Pre-Deployment WatchService Checklist

Before shipping a directory watcher in a Java 27 application, confirm:

- Does the directory actually exist and belong to a file system provider supporting WatchService?
- Are **ENTRY_CREATE**, **ENTRY_DELETE**, and **ENTRY_MODIFY** registered appropriately for your needs?
- Does the **take()**, **poll()**, or **poll(timeout)** loop align with the application's shutdown design?
- Does every WatchKey properly drain **pollEvents()** and call **reset()**?
- When **reset()** returns false, does the application remove the key and re-register if needed?
- Is **OVERFLOW** handled with rescanning and reconciliation rather than being ignored?
- When constructing full paths, is event context resolved against the WatchKey's exact directory?
- Have you avoided assuming each file operation maps 1-to-1 to a single event?
- Have you avoided treating **ENTRY_CREATE** as "write complete"?
- Is there a clean error path if a file is modified or deleted before processing?
- If watching recursively, are all existing directories and newly created subdirectories registered?
- Do you rescan new subtrees to catch changes that occurred before registration completed?
- Is WatchService closed and are interrupts handled cleanly on shutdown?
- Is heavy work decoupled from the event loop to minimize **OVERFLOW** risk?
- Are duplicate events coalesced/throttled, queues bounded, and overload policies defined?
- Are paths, symbolic links, permissions, and inputs validated against security requirements?
- Has the watcher been tested on the target OS and file system of the real deployment environment?

## Conclusion

**WatchService** enables Java 27 applications to react to file system-reported directory changes through the cycle **register Path → obtain WatchKey → read WatchEvent → reset WatchKey**. Standard events **ENTRY_CREATE**, **ENTRY_DELETE**, and **ENTRY_MODIFY** identify paths that need rechecking; **OVERFLOW** indicates event delivery may be incomplete.

To build a reliable watcher, keep four key limitations in mind: **events can be coalesced or lost; file creation does not mean writing is finished; watching is not automatically recursive; and notifications do not replace verifying actual file system state**.

In modern Java applications, the right design keeps the watch loop lightweight, manages WatchKeys and WatchService lifecycles cleanly, processes repeated changes idempotently, and combines **state rescanning/reconciliation** whenever needed.
