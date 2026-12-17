# Diagramming the Relationship Between Terminal, Shell, and Child Processes

When you open a terminal tab, type `sleep 5`, and press Enter, **who** reads the keystrokes? **Who** parses the command line? **Which process** runs `sleep`? If you press Ctrl+C, where does the signal go? When you type `printf 'a\n' | tr a b`, how are the two programs connected to each other? And why does running a command in a PowerShell window, Bash via WSL, or remote SSH produce **different process trees**?

Those are questions that must be answered with **verifiable diagrams**, rather than treating everything as a single thing loosely called “the terminal.”

In the **Hands-On Exercises** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson guides you to **draw and read diagrams of the terminal – shell – child process relationship yourself**. This knowledge connects with shell skills, paths, quoting, environment, `PATH`, stdin/stdout/stderr, pipelines, exit status, scripts, background jobs, and Bash/PowerShell to support reliable automation.

**After this lesson, you will be able to:**

- Distinguish a terminal emulator, pseudo-terminal, shell, process, and executable.
- Draw **two independent diagram types**: a parent–child tree by PID/PPID and a data-flow graph for stdin/stdout/stderr.
- Observe PID, PPID, TTY, process group, and session on systems with supporting tools, then cross-check against the diagram.
- Explain scenarios where a command is a **shell builtin**, external executable, subshell, pipeline, script, `exec`, or background job.
- Describe foreground/background, terminal-generated signals, job control, `wait`, and exit status.
- Compare Bash diagrams on Unix with PowerShell, Windows Terminal/CMD, WSL, SSH, and IDE integrated terminals.
- Produce a set of diagrams and technical notes reflecting **actual observed reality**, without inventing PIDs or relationships that lack evidence.

> **Safety boundary:** Only use observation commands or short-lived child processes you created yourself. Do not `kill` PIDs that do not belong to your practice session, do not stop shared services, do not modify system profiles/`PATH`, and do not write secrets into output/logs.

## 1. Required deliverables for a diagramming exercise

Each diagramming submission should include **four components**:

1. **Process tree:** which processes are parent/child, and which PIDs and PPIDs are confirmed.
2. **Terminal/data flow:** which terminal interface keystrokes/display pass through; where stdin/stdout/stderr connect.
3. **Lifecycle:** how processes are created, moved between foreground/background, waited on/exited, or signaled.
4. **Evidence and assumptions:** observation commands, capture timestamp, OS/shell, and what remains uncertain.

Example of a simple deliverable:

```text
Environment: Interactive Bash on Unix, with PTY
Observation: shell PID 4100, child PID 4120 (illustrative numbers)

  [terminal interface]
          |
  [Bash PID 4100]
          |
          +--- [sleep PID 4120]

stdin/stdout/stderr: sleep inherits fd 0/1/2 from shell, pointing to PTY
state: Bash waits for foreground job; sleep exits and Bash regains prompt control
```

**Do not copy illustrative PIDs as real PIDs.** In practice, the terminal frontend and the shell might not be a direct parent–child pair at the OS level; connectors in a drawing must be labeled as a **communication relationship** or a **parent–child relationship** so the two types are not conflated.

## 2. Three fundamental roles: terminal, shell, and command

| Component | Role | What it does **not** necessarily do |
| --- | --- | --- |
| **Terminal emulator** | Display/keyboard input UI, coordinates with terminal backend | Does not necessarily parse `grep ... \| sort ...` itself |
| **Terminal/PTY backend** | Transfers character streams, terminal control, and OS-level signals | Is not necessarily the direct OS parent of the shell |
| **Shell** | Parses command lines, expansion, redirection, pipelines, selects executables, manages jobs | Does not have to spawn a child process for every builtin |
| **External command** | Program spawned/exec'd or invoked via a runtime | Does not necessarily have its own terminal UI |
| **Shell builtin/function** | Logic executed inside the shell or shell environment depending on context | Does not always create a separate executable/process |

For example, when typing `pwd` in Bash, the command may be a **Bash builtin**, without needing an external `pwd` process. When typing `/bin/pwd`, it can be an external executable. For `cd`, changing the working directory of the **current shell** is why users normally run the `cd` builtin.

## 3. Do not use a single arrow type for every relationship

A proper diagram should use multiple edge types:

```mermaid
flowchart LR
    K["Keyboard"] -->|input| T["Terminal frontend"]
    T <-->|PTY / terminal I/O| S["Shell"]
    S -->|spawn/exec child| P["External process"]
    S -->|set up pipe| Q["Second process"]
    P -->|stdout via pipe| Q
```

In this diagram, `T ↔ S` represents **terminal communication**, while `S → P` represents **process creation**. Do not assume the terminal frontend is always the PPID of the shell. Many terminals use launchers, brokers, console hosts, SSH servers, or intermediary services.

## 4. Consistent notation conventions when drawing by hand

Use a legend:

```text
[PID 123 | bash]          : process
[PTY /dev/pts/N]          : terminal interface (not a userland process)
A --spawn--> B            : A spawns B or is the observed parent
A ~~~data~~~> B           : byte/record data transfer
A --signal--> B           : signal/control event
A ==wait==> B             : waits for B to terminate
[?]                       : insufficient evidence
```

**State the PID namespace explicitly** when comparing Windows/WSL/containers. Two processes with the same PID number in two different namespaces **do not mean the same process**.

Do not draw stdin/stdout/stderr as “child processes”; they are **streams/file descriptors or handles**, not processes.

## 5. PID, PPID, process group, session, and TTY

Commonly observed POSIX concepts:

| Field | Practical meaning |
| --- | --- |
| PID | Process ID within the observed namespace scope |
| PPID | PID of the current parent process (can change on reparenting) |
| PGID | Process group ID; critical for job control |
| SID | Session ID; multiple process groups can belong to the same session |
| TTY | Controlling terminal if the process has one; not a process |
| FD 0 | stdin |
| FD 1 | stdout |
| FD 2 | stderr |
| Exit status | Command/process result per the shell/OS contract |

A **process group** is not the PPID tree. Two processes that are siblings in the parent–child tree can still reside in the **same process group** to form a foreground pipeline job.

For an exited process, its PID can be reused by the OS. Therefore, diagrams must record the **timestamp** and not treat a PID as a permanent global identifier.

## 6. Terminal model on Unix: UI side and shell side

In a modern GUI terminal session on Unix, the typical model is:

```mermaid
flowchart TB
    U["User"] <-->|keystrokes / screen output| T["Terminal emulator"]
    T <-->|PTY master| P["PTY kernel subsystem"]
    P <-->|PTY slave /dev/pts/N| B["Bash or Zsh"]
    B --> C["Child executable"]
    P -. "terminal control" .-> C
```

The terminal emulator typically communicates with the **master end** of the PTY, while the shell and child connect to the **slave end** via file descriptors/controlling terminal. When a process writes bytes to the PTY, the frontend can display them. When the user types, the terminal line discipline and terminal settings affect how bytes reach stdin.

**The kernel PTY subsystem is not a parent process** with a PID in the `ps` tree. A frontend may use a helper/broker; therefore, a PTY connection does not prove `PPID(shell) = PID(terminal emulator)`.

## 7. Starting observation: identifying the real shell

In **interactive Bash**:

```bash
printf 'shell PID=%s\n' "$$"
printf 'parent PID=%s\n' "$PPID"
printf 'shell flags=%s\n' "$-"
tty
```

`$$` is normally the PID associated with the shell executing the current context; `$PPID` is the Bash variable representing the parent PID according to the shell. `tty` returns the terminal name connected to standard input, or reports not a tty when run through a pipe/CI.

Record table:

| Field | Fake example | You must fill in |
| --- | --- | --- |
| Shell PID | `4100` | Real value |
| Parent PID | `4000` | Real value |
| Terminal path | `/dev/pts/2` | Real value or “not a tty” |
| Shell flags | `himBHs` | Value of the current run |

The values in the table are **illustrative only**. `$$` in some Bash subshells has a special quirk explained later; to observe the currently running process you may need `BASHPID` or `ps`.

## 8. Using `ps` to cross-check PID and PPID

On Linux/macOS/Unix with a compatible `ps` version, try:

```bash
ps -o pid,ppid,pgid,sid,tty,stat,comm -p "$$"
```

Some `ps` implementations may not support all fields/abbreviations, especially BusyBox or BSD variants; adjust according to the **target machine's tool documentation**, and do not treat a flag error as evidence that the process does not exist.

If you know the parent PID:

```bash
ps -o pid,ppid,tty,comm -p "$PPID"
```

Each `ps` line is **an observation at the instant the command ran**; the tree can change after a child exits. Do not add a parent–child edge solely because two processes share a similar name.

## 9. Observing a short-lived process without guessing PIDs

A program like `sleep` helps create a child with a measurable lifetime:

```bash
sleep 10 &
child_pid=$!
printf 'observed child=%s shell=%s\n' "$child_pid" "$$"
ps -o pid,ppid,pgid,sid,tty,comm -p "$child_pid"
wait "$child_pid"
printf 'child exit=%s\n' "$?"
```

`&` places the job in the background so the shell continues accepting commands; `$!` retrieves the PID of the **most recently backgrounded job** per Bash rules. `wait` waits for a shell-managed child and returns its status. Systems differ in `ps -o` support; if the observation command errors, check the exact `ps` variant.

**Do not run another background command before saving `$!`**, because you could then capture a different job's ID. Do not run `kill -9` just to end the demo: `sleep 10` finishes on its own shortly and is reaped by `wait`.

Expected diagram on typical Bash:

```text
[Bash PID=S] --spawn--> [sleep PID=C]
       |                    |
       +====wait===========>+

PTY: Bash may be an interactive shell, while sleep runs as a background job
PGID: depends on job control/shell mode; do not assume PGID equals PPID
```

## 10. Shell builtin: no child process necessarily appears

Compare two commands:

```bash
pwd
/bin/pwd
```

On systems with `/bin/pwd`, the first command can run the Bash builtin; the second specifies an external executable. To identify them:

```bash
type -a pwd
type -a cd
```

Not every Unix puts `pwd` at `/bin/pwd`; some have `/usr/bin/pwd`. If you need to observe an external executable, find the path via a trusted mechanism and record the exact executed path.

Diagram:

```text
Builtin command cd:
[Bash PID S] -- executes builtin in shell state

External command pwd:
[Bash PID S] --spawn--> [pwd PID C] --exit--> [Bash continues]
```

A builtin **in a pipeline or subshell** may run inside a subshell process rather than mutating the parent shell's state. Therefore, the rule “builtins do not create processes” is only a **simple baseline case**, not universally true across all contexts.

## 11. The PPID tree does not show data flow

Consider:

```bash
printf 'a\n' | tr a b
```

In many Bash builds, both stages are created by the shell and can be **two children of the same shell**. Yet the bytes printed by `printf` flow through a pipe into the stdin of `tr`. If you draw only PPID branches, you miss the pipeline flow.

Two diagrams must be separated:

```text
Process tree (illustrative):
     [bash PID=S]
        /      \
 [stage 1]   [stage 2]

Data-flow graph:
 [printf stdout] --pipe bytes--> [tr stdin]
      [tr stdout] ---------> [PTY / terminal output]
```

Not every stage is necessarily a separate process under every shell optimization or when builtins are involved; specifically, `lastpipe` in non-interactive Bash can cause the final stage to run in the current shell. **Measure with tools on the target system** rather than asserting a single structure for all Bash versions.

## 12. Paths of stdin, stdout, stderr

A Unix process typically has three standard file descriptors:

| FD | Name | Typical role |
| --- | --- | --- |
| `0` | stdin | Receives input bytes |
| `1` | stdout | Emits standard results |
| `2` | stderr | Emits diagnostics/errors |

When a command runs directly from an interactive shell, FD 0/1/2 **typically** point to the terminal. Redirection changes those bindings **for the executed command**, without turning the terminal into a child process.

Example:

```bash
printf 'hello\n' > ./demo-output.txt
```

If you run this command in a **test directory you own**, the shell opens the target file for stdout instead of the PTY. Do not run with a filename currently used by an application: `>` can **truncate the contents before the command completes**.

## 13. Redirection is an I/O edge, not a process-creation edge

With:

```bash
grep -F 'needle' ./demo-input.txt > ./demo-output.txt 2> ./demo-error.txt
```

I/O diagram:

```mermaid
flowchart LR
    F["demo-input.txt"] -->|"read by grep"| G["grep process"]
    G -->|"fd 1 stdout"| O["demo-output.txt"]
    G -->|"fd 2 stderr"| E["demo-error.txt"]
    B["Bash shell"] -->|"spawn + set up redirections"| G
```

**Do not draw three separate processes for the three files.** Files are filesystem objects; FDs are bindings from a process to a file/pipe/PTY. In practice, the shell can open descriptors before `exec`, and an open/truncate failure can prevent the command from running at all.

If the input is a real file and you are only practicing diagrams, replace it with a fake fixture. When testing program behavior, record the **absolute path of every file** rather than relying on an unspecified CWD.

## 14. Redirection order also changes the diagram

On shells supporting these redirections:

```bash
# Parser illustration only, do not invoke tools to overwrite files:
# command >output.log 2>&1
# command 2>&1 >output.log
```

These two statements differ:

| Order | Common result |
| --- | --- |
| `>output.log 2>&1` | FD 1 points to file, FD 2 is duplicated to follow FD 1; typically both go to file |
| `2>&1 >output.log` | FD 2 copies the **old stdout**, then FD 1 switches to file; stderr stays where the old stdout pointed |

Draw the order as **two FD update steps** rather than just sketching the final arrows by intuition. This is a clear example that **the shell parses and sets up I/O topology before the command executes**.

For CI logs containing sensitive data, do not merge stderr/stdout unconditionally and parse as JSON. Keep data and diagnostic channels separate by contract.

## 15. A pipeline has at least two diagram layers

A pipeline:

```bash
printf '%s\n' apple banana cherry | grep -F a | sort
```

**Data-flow** diagram:

```mermaid
flowchart LR
    P["printf"] -->|"stdout → stdin"| G["grep -F a"]
    G -->|"stdout → stdin"| S["sort"]
    S -->|"stdout"| T["Terminal"]
    G -. "stderr" .-> T
    S -. "stderr" .-> T
```

The **process relationship** diagram typically includes the shell and pipeline stages; however, some stages may be builtins/run in shell context depending on mode. A job diagram can also show **the same PGID** while the processes are siblings.

**Point not to confuse:** the output of `printf` **does not automatically turn into command-line arguments for `grep`**; those are bytes sent over stdin. A pipe does not re-parse shell syntax.

## 16. Pipeline processes can run concurrently

A pipe is not a sequence of “run A to completion, then run B.” The shell normally sets up the pipe and launches the stages so they **read/write concurrently**, with backpressure via the pipe buffer.

```text
time ---> 
stage A: [write------block?----finish]
stage B:    [read/process---------finish]

pipe buffer:  bytes waiting to be read
```

If the reading stage is slow, the writing stage can block when the buffer fills. If the reading stage exits early and closes the read end, the writing stage may receive `SIGPIPE` or encounter a write error depending on runtime.

Draw a pipeline as a chain of **connected byte streams**, not as a function call passing a completed string from A to B.

## 17. Pipeline exit status must be recorded per shell rules

By default, Bash typically returns the status of the **last stage** in a pipeline; when `pipefail` is enabled, the pipeline status reflects a failing stage per Bash rules.

```bash
set +o pipefail
false | true
printf 'pipeline status=%s\n' "$?"

set -o pipefail
false | true
printf 'pipeline with pipefail status=%s\n' "$?"
```

The commands above only run harmless `false`/`true` in a **test shell**, though `set -o pipefail` alters the current shell's option; you can run it in a test subshell/group to avoid leaving changes behind.

In Bash, `PIPESTATUS` provides the statuses of each pipeline stage, but **is overwritten by the next command**. Save it immediately:

```bash
false | true
stages=( "${PIPESTATUS[@]}" )
printf 'stage statuses: %s\n' "${stages[*]}"
```

`PIPESTATUS` and `pipefail` are not universally portable in POSIX `sh`. Draw the **process stages and status collection points** according to the exact shell/runtime being tested.

## 18. Subshell: a child shell with its own state

In Bash, parentheses create a **subshell environment**:

```bash
DEMO_LEVEL=parent
(
    DEMO_LEVEL=child
    printf 'inside=%s\n' "$DEMO_LEVEL"
)
printf 'outside=%s\n' "$DEMO_LEVEL"
```

Output:

```text
inside=child
outside=parent
```

A typical diagram:

```text
[Bash parent] ----subshell execution----> [Bash child context]
     |                                         |
     +--- state DEMO_LEVEL=parent              +--- DEMO_LEVEL=child
```

The shell may implement/optimize subshell contexts depending on its engine; **semantically**, variable/CWD changes inside a subshell do not propagate back to the parent shell. Do not use a PID diagram alone as a substitute for **scope** semantics.

## 19. `$$` and `BASHPID` are not always identical

In Bash:

```bash
printf 'outer: $$=%s BASHPID=%s\n' "$$" "${BASHPID-unavailable}"
(
    printf 'inner: $$=%s BASHPID=%s\n' "$$" "${BASHPID-unavailable}"
)
```

In many Bash builds, `$$` **continues to report the original shell's PID inside a subshell context**, whereas `BASHPID` reflects the PID of the Bash process running at expansion time. Thus:

```text
outer: $$=5000 BASHPID=5000
inner: $$=5000 BASHPID=5001  (example PIDs)
```

If you want to diagram the actual parent–child relationship of a subshell, do not rely on `$$` alone as proof of a new PID. `BASHPID` is **Bash-specific** and unavailable in every `sh`. You can combine `ps` if observation on the target OS is needed.

**Compatibility:** `BASHPID` may not exist in older Bash versions, such as Bash 3.2 shipped with some macOS systems. The examples use `${BASHPID-unavailable}` to clearly indicate unsupported status; when this variable is absent, use `ps` observations or spawn an independent external child to identify the PID instead of filling in fake numbers.

## 20. Command substitution is not “returning a value via environment”

Example:

```bash
value=$(printf '%s' 'hello')
printf 'value=<%s>\n' "$value"
```

Command substitution `$(...)` typically runs the command in a subshell environment and **captures stdout**, after which the shell uses the content to construct the variable value. This is **data flow from stdout back to the shell**, not the child modifying a parent variable.

Key points:

- Trailing newlines in command substitution output are stripped per shell rules.
- If `"$value"` is unquoted, word splitting and globbing can further alter argv.
- A command substitution may fork a process or be optimized by the shell for builtins; do not infer PPID from syntax without observing.
- Stderr does not automatically become variable content unless redirected.

Draw a **stdout capture** edge from the command into the shell's expansion step; do not draw a child → parent **environment assignment** edge.

## 21. `exec` replaces the process image rather than performing a standard spawn

A shell can use `exec` to **replace its own process image** with another program, without creating an extra Unix process via a typical fork+exec.

**Do not test `exec` in your working interactive shell**, because you could lose that shell session. Use a **short-lived child Bash**:

```bash
bash -c 'printf "child shell PID=%s\n" "$$"; exec sleep 2'
```

Typical case:

```text
Before exec: [interactive Bash S] --spawn--> [Bash child C]
After exec : [interactive Bash S] --parent-> [sleep PID C]
                                              ^ PID is typically preserved
```

`exec` does not necessarily keep all file descriptors if they are marked close-on-exec or redirected, but at the process-identity level it **replaces the program within the same process**. On other shells/OSes, cross-check against the actual API.

This is why when a shell wrapper runs `exec actual-service`, the `actual-service` process can **carry the wrapper's PID**, rather than introducing an extra child layer as beginners often draw.

## 22. Running a script as a child differs from `source`ing a script

Suppose a file `demo-script.sh` (example only) contains:

```bash
DEMO_COLOR=blue
printf 'current PID=%s\n' "$$"
```

Two ways:

```bash
# bash ./demo-script.sh
# . ./demo-script.sh
```

| Invocation | Typical process/scope | Effect on caller's variables |
| --- | --- | --- |
| `bash ./demo-script.sh` | A new Bash process runs the script | Does not directly modify caller variables |
| `. ./demo-script.sh` or `source` | Runs contents in current shell context | Can modify caller's variables/CWD |

**Only source code you trust**: sourcing executes shell code, rather than merely parsing `KEY=value` lines. When drawing the tree, simple `source` behavior does not need a separate script process node; however, the script itself may invoke external commands that spawn children.

## 23. Foreground job: who holds interactive terminal control?

In a Unix shell with job control, the foreground process group is typically the group the terminal directs interactive handling toward. When you run `sleep 4` in the foreground:

```text
T0: [Bash] reads command line from terminal
T1: [Bash] prepares child, places job group in foreground
T2: [sleep] runs; [Bash] waits for job
T3: [sleep] exits; Bash reclaims foreground and prints prompt
```

```mermaid
flowchart TB
    T["PTY terminal"] -->|"foreground group at T1"| J["Job: sleep"]
    B["Bash"] -->|"spawn + wait"| J
    J -->|"exit status"| B
    B -->|"prompt after job finishes"| T
```

This diagram represents **terminal control over time**, not just PPID. A shell may disable job control in non-interactive mode, so PGID/foreground behavior should be verified rather than copying one model to every shell.

## 24. A background job does not mean a process without a terminal

In interactive Bash:

```bash
sleep 5 &
job_pid=$!
jobs -l
wait "$job_pid"
```

The shell normally does not wait for `sleep` before accepting the next command. However, a background child can still **inherit stdout/stderr pointing to the terminal**; if it writes data, output can interleave with the prompt. Background does not mean:

- All three file descriptors have been closed.
- Detached from session/terminal (daemonized).
- Lives forever after the terminal closes.
- Monitored long-term by the OS/service manager.

To draw accurately, record **foreground/background job** and **where FD 0/1/2 point** separately. If a background job reads from the terminal, depending on terminal/job control it may be signaled or blocked.

## 25. Ctrl+C is a signal flow, not a `kill` call on the shell's PID

In a Unix PTY with default terminal settings, pressing **Ctrl+C** typically causes the terminal line discipline to generate **SIGINT for the foreground process group**, not a `kill` command parsed by the shell.

```mermaid
flowchart LR
    K["Ctrl+C"] --> T["Terminal line discipline"]
    T -->|"SIGINT"| G["Foreground PGID"]
    G --> P1["Process A"]
    G --> P2["Process B"]
    B["Interactive shell"] -. "typically waits/reaps status" .-> G
```

Do not draw Ctrl+C as always sent to **every child process of the shell**. Background jobs in a different group may not receive terminal-generated SIGINT. A program can also catch/ignore the signal or run with the terminal in a different mode.

A pipeline consisting of multiple processes in the same foreground group typically experiences the signal together, but that is a **process group rule**, not a parent–child relationship.

## 26. Ctrl+Z, `jobs`, `fg`, and `bg` belong to job control

In an interactive shell with job control, Ctrl+Z typically causes the terminal to send **SIGTSTP** to the foreground group; the job can transition to stopped. Then `jobs` shows job state, `fg` brings the job to the foreground, and `bg` resumes the job in the background if the shell supports it.

```text
Foreground running --Ctrl+Z/SIGTSTP--> Stopped
Stopped --bg/SIGCONT--> Background running
Stopped --fg/SIGCONT--> Foreground running
Running --exit--> Terminated
```

Do not test these operations on important processes or in CI. A shell without job control (for example, many non-interactive scripts) may not share the same foreground/stopped job model.

A **Job ID** like `%1` is a shell-managed identifier, **not identical to a PID**; a single pipeline job can contain multiple PIDs.

## 27. `wait`, zombies, and child lifecycle

On Unix, after a child exits, it can retain its exit status metadata for a period so the parent can reap it via the `wait` API. During that window, some systems show the process in a **zombie** state, no longer executing code.

Lifecycle diagram:

```text
parent creates child
         |
         v
      Running  --> Exited
                    |
                    v
            Exit status waiting for parent collection
                    |
                wait / reap
                    |
                 Reclaimed
```

Do not assert that every exited process will necessarily be observable as a zombie: it may be reaped very quickly. When a parent exits while a child is still alive, the child can be **reparented** per OS/container mechanisms and reaped by another process/subreaper.

`wait "$pid"` in Bash is only valid within the scope of children/jobs that shell can wait on; do not use `wait` to wait for **an arbitrary PID created by another process**. When investigating zombies or orphans, record the namespace, current PPID, and timestamp.

## 28. A child process can outlive its original shell

A shell can exit before a child finishes; whether the child continues, receives HUP, is reaped, or stops depends on the OS, terminal/session, job-control settings, shell behavior, service manager, and how the process was created.

Do not state simplistic rules such as “`&` guarantees it keeps running after closing the terminal” or “closing the terminal always kills every child.” Both are false in many environments.

A tree can change:

```text
T0: [shell S] --> [child C]
T1: [shell S exits]
T2: [supervisor/subreaper R] --> [child C]   (if C is still alive)
```

Therefore, **PPID is point-in-time observational data**, not an immutable historical log of who originally created the child.

To run long-lived work, use a **proper OS job runner or service manager** (systemd, Windows Task Scheduler, CI orchestration, etc.) rather than relying on a personal terminal session.

## 29. Which way do environment and working directory propagate?

In Bash:

```bash
export DEMO_MODE=parent
(
    export DEMO_MODE=child
    cd /tmp || exit 1
    printf 'child sees mode=%s\n' "$DEMO_MODE"
)
printf 'parent still sees mode=%s\n' "$DEMO_MODE"
```

This example **runs in a subshell**; `cd /tmp` only works on systems that have that directory. The parent does not automatically inherit environment or CWD changes from the subshell.

Diagram:

```mermaid
flowchart LR
    P["Parent shell env: DEMO_MODE=parent"] -->|"copy/inherit environment"| C["Subshell env: DEMO_MODE=parent"]
    C -->|"local overwrite"| D["Subshell env: DEMO_MODE=child"]
    D -. "does not propagate back" .-> P
```

A child created **after the parent changes a variable** can receive the new snapshot; an already running child does not automatically sync when the parent reassigns. Variables not `export`ed in Bash do not automatically appear in the environment of external programs.

## 30. Paths and `PATH` determine which executable is drawn

If you type:

```bash
python3 -V
```

the shell can locate `python3` based on `PATH`, builtin/function/alias resolution, and cache. Each shell, virtualenv, or container may select a different program. Verify with:

```bash
type -a python3
command -v python3
```

In diagrams, record the **verified executable path**, not just a `python3` label. For example:

```text
[bash PID S]
    |
    +--> [Python interpreter PID C, executable=...]
```

Do not blindly run unfamiliar executables located at the front of `PATH` in an untrusted workspace. `command -v` is a diagnostic tool, **does not prove a binary is safe**, and may return a shell function/builtin depending on command name.

## 31. A script does not necessarily create “one process per line”

Consider the Bash script:

```bash
#!/usr/bin/env bash
label='demo'
printf '%s\n' "$label"
pwd
sleep 1
```

`label=...` is a shell assignment; `printf` and `pwd` may be builtins; `sleep` is normally an external executable. A careful drawing:

```text
[Bash script process]
   |-- variable assignment, builtin printf/pwd (inside shell process)
   +-- spawn external sleep --> [sleep process] --> exit
```

Do not draw three processes simply because the script has three statements. If a builtin is placed inside a pipeline/command substitution, subshell creation behavior can differ.

Similarly, a script `source`d in an interactive shell can execute inside the **currently running interactive shell itself**, without creating a separate script process.

## 32. Distinguishing a function call graph from a process tree

A function:

```bash
show_label() {
    printf 'label=%s\n' "$1"
}
show_label demo
```

typically creates only a **function call edge inside the same shell process**, not a new OS process.

```text
Call graph:
main Bash code -> show_label() -> printf builtin

Process tree:
[Bash PID S]  (no mandatory child)
```

A function can invoke `sleep`/`grep` internally and spawn real children. When diagramming, mark clearly that a **function node is a logical node in code**, distinct from a process node with a PID.

The same applies in PowerShell: calling a function is not automatically equivalent to `Start-Process` or `Start-Job`.

## 33. Windows Terminal: the UI is not synonymous with PowerShell

On Windows, a **Windows Terminal** tab can host PowerShell, CMD, WSL, or another executable. Windows Terminal is a terminal frontend, not a shell language.

Windows has a console/ConPTY architecture with components such as the Windows Terminal frontend, console host/backend, and CLI process. **Exact process tree details depend on the launcher, Windows version, attachment mode, and broker**, so do not assert that every tab necessarily has:

```text
WindowsTerminal.exe -> conhost.exe -> powershell.exe
```

as a mandatory PPID tree. That can only serve as a rough communication sketch, **not PPID evidence**.

A more accurate logical diagram:

```mermaid
flowchart LR
    T["Windows Terminal UI"] <-->|terminal / ConPTY communication| C["Windows console/PTY backend"]
    C <-->|console I/O| P["PowerShell or CMD process"]
    P -->|"spawn"| X["Native Windows executable"]
```

**Practice step:** record which program the tab profile launches, then use OS tools to observe PID/`ParentProcessId` if needed. Distinguish **I/O** edges from **process parent** edges directly on the diagram.

## 34. PowerShell: identifying the current shell process

In PowerShell:

```powershell
Write-Output ("PowerShell PID={0}" -f $PID)
Write-Output ("Host name={0}" -f $Host.Name)
Write-Output ("Edition={0}" -f $PSVersionTable.PSEdition)
Get-Process -Id $PID | Select-Object Id, ProcessName, StartTime
```

`$PID` is the PID of the process hosting the runspace in the current environment; `$Host` is the PowerShell host object, **not necessarily the terminal frontend process**.

`Get-Process` reads process information via PowerShell tooling, not directly as a tree. On Windows, if WMI/CIM is available and read permissions allow, you can observe the parent:

```powershell
Get-CimInstance Win32_Process -Filter "ProcessId=$PID" |
    Select-Object ProcessId, ParentProcessId, Name
```

`Get-CimInstance Win32_Process` is **Windows-specific**. Do not run it in PowerShell on Linux and conclude `$PID` has no parent. To avoid leaking secrets, do not output `CommandLine` of arbitrary processes into logs.

## 35. PowerShell pipeline: stages are not necessarily processes

In PowerShell:

```powershell
1, 2, 3 | Where-Object { $_ -gt 1 } | ForEach-Object { $_ * 10 }
```

Many pipeline stages are **cmdlets/scriptblocks processing objects within the same PowerShell process/runspace**, rather than each stage spawning a native process like a Unix command pipeline.

Diagram:

```text
[PowerShell process PID P]
    object pipeline:
        source -> Where-Object -> ForEach-Object

No need to draw three OS child processes.
```

When PowerShell invokes native commands, child processes can appear, and byte/text streams across the native↔PowerShell boundary are handled per runtime/version. Draw **object flow** or **byte/text stream** according to context; do not copy the Bash pipeline diagram onto all PowerShell pipelines.

## 36. PowerShell `Start-Job` and `Start-ThreadJob` differ

Example of a short-lived background job, using fake values:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 1
    'finished'
}
Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
```

Local background jobs like `Start-Job` typically run in a **separate PowerShell process** per implementation. `Job.Id` is an ID in PowerShell's job management system, **not an OS PID**; for process details, use appropriate API/job properties and OS observation.

`Start-ThreadJob`, when the module/feature is available, executes on a **thread inside the PowerShell process**, not the child-process model of `Start-Job`. A PowerShell **runspace** does not automatically imply a separate process.

Draw:

```text
Start-Job:
[PowerShell parent] -> [background PowerShell process / job]

Start-ThreadJob (if available):
[PowerShell process] -> [worker thread/runspace inside same process]
```

Do not leave background jobs without deadlines/cleanup on shared systems. When experimenting, wait, receive results, and remove **only the job you created**.

## 37. PowerShell `Start-Process` creates another process, unlike a function call

`Start-Process` is commonly used to launch a native program or a program dispatched by the Windows shell. Across systems, console attachment, window creation, and process relationships can vary.

A **process-only illustrative snippet**, without running any arbitrary executable:

```powershell
# After verifying a trusted executable and arguments:
# $p = Start-Process -FilePath $approvedExe -PassThru -Wait
# $p.Id
# $p.ExitCode
```

`-PassThru` returns the process object; `-Wait` waits for it to finish per PowerShell semantics. On each runtime, verify whether `-Wait` waits for descendants and how exit codes are reported. Do not deduce that a `Start-Process` call necessarily opens a **new terminal tab**; that is a different matter.

To draw the tree on Windows, compare `$PID`, the process `Id`, and `ParentProcessId` observed **while the child is alive**. Too short-lived processes may exit before the observation tool reads them.

## 38. CMD: `start`, `call`, and new processes are not synonymous

In CMD, the following syntax has distinct meanings:

```bat
rem Illustrative only, do not execute in automated exercises:
rem echo hello
rem call other-script.cmd
rem start "" notepad.exe
```

- `echo` is a CMD internal command in normal context, requiring no `echo.exe` spawn.
- `call` can invoke another batch file and return to continue the current batch; it does not prove a new child OS process per line.
- `start` is a CMD builtin capable of launching another program/window; the resulting process tree and console attachment depend on invocation flags.

Note: in CMD, the first quoted argument to `start` can be interpreted as the **window title**, so users typically write `start "" executable`. Do not use `start` to assume a process stays a child forever or to “daemonize” jobs requiring strict supervision.

## 39. WSL: draw two process spaces, do not connect PIDs arbitrarily

PowerShell calls:

```powershell
# Read-only, only run when WSL/distro is already installed:
# wsl.exe --exec uname -s
```

`wsl.exe` is a **Windows executable**, whereas `uname` runs in the **Linux context** of WSL. Windows process IDs and Linux PIDs belong to different namespaces/OS models; do not draw a PPID arrow between `wsl.exe` and `uname` based solely on a single command call.

Logical diagram:

```mermaid
flowchart LR
    P["PowerShell / Windows PID"] -->|"launch request"| W["wsl.exe / Windows"]
    W -->|"WSL interop boundary"| L["WSL Linux runtime"]
    L -->|"Linux process execution"| U["uname / Linux PID"]
```

If an accurate PPID tree is needed, observe the **Windows side** with Windows tools and the **Linux side** with `ps` inside the exact distro; draw two separate trees linked by an **interop/launch** edge rather than fabricating cross-kernel PIDs.

A WSL tab in Windows Terminal is similar: the terminal UI is not evidence that the Linux shell has `WindowsTerminal.exe` as its PPID according to Linux `ps`.

## 40. SSH: local terminal and remote PTY belong to two hosts

Example of an interactive SSH session:

```text
Host A                                   Host B
[local terminal]                         [remote PTY]
       |                                       |
[local shell] -> [ssh client] ~~network~~> [sshd/session handling]
                                             |
                                         [remote shell]
                                             |
                                         [remote child]
```

**The SSH network path is not a parent–child edge between two OS processes.** Host A and Host B have independent PID namespaces. In interactive SSH, the remote server can allocate a PTY; in `ssh host command` without requesting a PTY, the remote command may have no controlling TTY.

Practice by drawing **two separate process trees**, one on the client side and one on the server side, connected by a network link. Avoid `ssh`ing to unauthorized servers or printing remote environments/secrets just for exercise purposes.

## 41. IDE integrated terminal and Run/Debug can produce different trees

In an IDE, two actions can differ:

```text
Integrated terminal:
[IDE] --terminal backend--> [shell] --> [command]

Run/Debug:
[IDE] --debug adapter/launcher--> [application process]
```

This is a **logical diagram**, not a guarantee that the actual PPID of the shell or application is the IDE process. Some IDEs use helpers/servers/brokers, remote development, containers, or WSL; therefore, the process tree may contain intermediate layers.

When comparing “running in terminal” vs “clicking Run,” record:

- Executable/interpreter path.
- Working directory.
- Process ID and PPID while alive.
- Environment/config source.
- Terminal/console/stdio attachment.
- Debug adapter or wrapper process if evidenced.

Do not conclude an app cannot find its config simply because it is “in the same IDE”; the two launchers may use **different CWD or environments**.

## 42. CI and cron: processes without an interactive terminal still run normally

In a CI runner or cron, a shell may have stdin connected to a pipe, file, `/dev/null`, or another handle. Output can be collected by a log collector. Thus:

```bash
tty
```

may return `not a tty` and exit nonzero. This is not evidence that the shell failed to run; it only states stdin is not attached to a controlling terminal in the way `tty` checks.

Logical diagram:

```mermaid
flowchart TB
    R["CI runner / scheduler"] -->|"spawn job"| B["Shell non-interactive"]
    B -->|"spawn"| C["Build/test command"]
    C -->|"stdout/stderr"| L["Log collector / file/pipe"]
    D["No interactive terminal"] -. "stdin may be null/pipe" .-> C
```

Do not add a fake terminal emulator node to every CI tree. **Without a terminal frontend**, there are still **process trees and I/O streams**.

## 43. Container: PID namespace and PID 1 easily cause confusion

A process can see different PIDs **from inside a container** versus on the host when PID namespaces are used. For example, `PID 1` inside a container might be the application process or a tiny init, while from the host that same process has a higher PID.

When drawing:

```text
Host view:
[runtime/service] ... [container init/app, host PID H]

Container PID namespace:
[PID 1: app/init]
    +-- [PID 7: worker]
```

**Do not merge two trees by raw PID numbers.** Use namespace/host labels, container IDs, and runtime-provided mappings when authorized. PID 1 has notable signal-handling and child-reaping characteristics; inside a container, an application that fails to reap children can leave zombies behind.

The container runtime itself is not a terminal emulator; `docker exec -it` provides different interactive/TTY behavior than a background container process.

## 44. Snapshot differs from process create–exit history

A `ps` command or Windows process listing only shows **processes currently present at the moment of observation**. A command running in a few milliseconds can spawn a child and exit before the snapshot is taken.

Three types of evidence:

| Evidence | What is observable | Limitations |
| --- | --- | --- |
| `ps`/Task Manager snapshot | Current PID, PPID, state | Misses short-lived children |
| Application's own logs/instrumentation | Spawn/exit times, filtered argv | Must be designed ahead; risks information leaks |
| OS tracing/process event tools | Stream of create/exit events | Requires privileges, overhead, policy, and suitable environment |

When a command is shorter than observation time, create a **short-lived `sleep` child in the sandbox**, rather than elevating privileges or enabling system-wide tracing just to see a PID. For professional tasks, use platform-appropriate tracing within policy, and do not treat unmeasured sketches as evidence.

## 45. Do not confuse a “manages” relationship with parentage

A CI controller, terminal app, IDE, PowerShell Job object, or Kubernetes controller can **manage** a task without being the immediate OS parent of the running process.

Distinguishing conventions:

```text
A --PPID--> B           : OS parent observed for B
A ~~manages~~> B        : controller manages lifecycle of B
A ~~terminal-I/O~~> B   : terminal/console/PTY connection
A ~~network~~> B        : network communication, across host/namespace
A ~~data-pipe~~> B      : bytes flowing from stdout to stdin
```

Do not depict every edge with a single “A calls B” arrow. Build diagrams with a **legend and evidence**, as this is the primary goal of the exercise.

## 46. Lab A — Diagram your own interactive Bash session

**Goal:** identify the shell, terminal interface, and actual parent in a Bash session with a PTY.

**Prerequisites:** interactive Bash on Linux/macOS/WSL; if unavailable, draw a predicted diagram and label it “unmeasured.” Do not modify startup files to force conditions.

**Observation steps** (read-only):

```bash
printf 'PID=%s PPID=%s BASHPID=%s\n' "$$" "$PPID" "${BASHPID-unavailable}"
printf 'interactive flags=%s\n' "$-"
tty
ps -o pid,ppid,pgid,sid,tty,comm -p "$$"
```

**Results table:**

| Subject | PID | PPID | PGID | SID | TTY |
| --- | --- | --- | --- | --- | --- |
| Bash | Record real | Record real | Record real if available | Record real if available | Record real |
| Parent reported by `ps` | Record real | Record real if available | — | — | — |
| Terminal frontend | Record only if verified | Do not assume | Do not infer | Do not infer | Do not infer |

**The drawing must contain two distinct edge labels**: a PPID edge from parent to Bash, and a PTY edge between frontend/backend and Bash. If the parent process has an unexpected name (helper/broker), keep the observation intact; do not relabel it as the terminal emulator.

**Expected deliverable:** a diagram with complete process identities and legend, no fake PIDs, plus a note explaining why `tty` does not return the terminal emulator PID.

## 47. Lab B — Diagramming builtin vs external executable

**Goal:** observe that not every statement spawns a child OS process.

**Step 1:** in test Bash:

```bash
type -a printf
type -a pwd
type -a sleep
printf 'inside shell PID=%s\n' "${BASHPID-unavailable}"
```

**Step 2:** spawn an external child:

```bash
sleep 4 &
pid=$!
ps -o pid,ppid,comm -p "$pid"
wait "$pid"
```

**Draw two diagrams:**

```text
Builtin path:
 [Bash S] --builtin printf--> [same shell execution]

External child path:
 [Bash S] --spawn--> [sleep C] --> exit; Bash waits/reaps C
```

**Verification questions:** `type -a printf` may list both a builtin and an external executable. Why is looking solely at the command name insufficient to conclude which OS process is created? What evidence does observing `ps` while `sleep` is alive provide?

## 48. Lab C — Two separate diagrams for one pipeline

**Goal:** draw child process relationships **and** byte flow without conflating them.

**Test step:**

```bash
printf '%s\n' 'a' 'ab' 'c' | grep -F 'a' | sort
```

Data flows from `printf` into `grep` and `sort` then to stdout; because it is brief, `ps` is normally not fast enough to catch all stages.

**Diagrams to submit:**

```text
PROCESS TREE (illustrative only, depends on Bash implementation):
          [Bash]
       /     |     \
 [printf]  [grep] [sort]

BYTE FLOW (logical pipeline structure):
 [printf] --stdout/pipe--> [grep] --stdout/pipe--> [sort] --stdout--> PTY
```

**Important note:** if `printf` is a Bash builtin, the pipeline may run inside a subshell or special context; the labels in the tree are **pipeline stages**, not a guarantee of a dedicated PID per stage in every runtime. Only record PIDs once observed.

**Extension:** redirect `sort`'s stdout to a test file and redraw **one FD edge**; does the process tree necessarily change?

## 49. Lab D — Diagramming a background child and `wait`

**Goal:** distinguish background status from parentage.

```bash
sleep 6 &
pid=$!
printf 'created child PID=%s\n' "$pid"
jobs -l
ps -o pid,ppid,pgid,sid,tty,comm -p "$pid"
wait "$pid"
rc=$?
printf 'wait returned status=%s\n' "$rc"
```

**Drawing task:** record shell S, child C, spawn edge, “background” annotation, `wait` relationship, and post-exit state. If the shell has job control, record PGID from `ps`; do not write `PGID=C` without measuring.

**Questions:** why is `sleep 6 &` not equivalent to an independent daemon service surviving logout? If `jobs -l` shows nothing in a non-interactive environment, does that mean the child does not exist?

To complete safely, **wait for the child to exit on its own**; do not send signals to other PIDs.

## 50. Lab E — Subshell, scope, and `exec`

**Goal:** recognize a new context and a replaced process image.

**Step A — subshell:**

```bash
DEMO_N=parent
printf 'outer $$=%s BASHPID=%s\n' "$$" "${BASHPID-unavailable}"
(
    DEMO_N=inner
    printf 'inner $$=%s BASHPID=%s value=%s\n' "$$" "${BASHPID-unavailable}" "$DEMO_N"
)
printf 'after DEMO_N=%s\n' "$DEMO_N"
```

Draw two state scopes and explain why the inner assignment does not change the outer one. Only fill in the child's PID if verified via `BASHPID`/`ps`; avoid using `$$` as the child PID.

**Step B — `exec` only inside a child:**

```bash
bash -c 'printf "before exec PID=%s\n" "$$"; exec sleep 2'
```

Draw **before/after**: child Bash C exists first, then process C executes the `sleep` image. Do not test `exec sleep 2` directly in your main terminal shell, as it replaces the shell and terminates the session when `sleep` exits.

**Question:** how does `exec` differ from `source`? One replaces the process image; the other runs code in the current shell context.

## 51. Lab F — Interpreting Ctrl+C signals and job control on paper

**Goal:** connect terminal-generated signals to the **foreground PGID**, not to “all children.”

Suppose at time T a shell has:

```text
Shell PID 7000, PGID 7000
Foreground pipeline: PID 7010, 7011 sharing PGID 7010
Background job: PID 7020, PGID 7020
```

**No need to create these processes for real.** Draw:

1. Hypothetical PPID tree: Bash is parent of 7010, 7011, 7020.
2. PGID grouping: foreground group 7010 holds two stages.
3. Ctrl+C signal edge from terminal to foreground group.
4. Bash waiting on pipeline and collecting status.

**Conceptual answer:** Ctrl+C typically affects **foreground group 7010** under default terminal settings, and does not automatically send SIGINT to background group 7020. Processes can handle signals in their own ways.

If studying in a non-interactive environment without a TTY, note why the Ctrl+C/foreground-group model **cannot be applied literally**.

## 52. Lab G — Comparing Bash, PowerShell, WSL, and SSH

**Goal:** choose the right relationship model for four environments.

| Scenario | What to observe/draw | Common mistake |
| --- | --- | --- |
| Bash + `sleep` | PID/PPID and PTY | Drawing terminal emulator as default PPID |
| PowerShell + cmdlet pipeline | OS process and object-flow logic | Drawing one OS child per cmdlet |
| Windows PowerShell → WSL command | Windows tree, Linux tree, interop boundary | Treating a Windows PID as a Linux PPID |
| Interactive SSH | Local/remote trees, network, PTY | Merging two hosts into one PPID tree |

For PowerShell on Windows:

```powershell
Write-Output ("PID={0}" -f $PID)
Get-CimInstance Win32_Process -Filter "ProcessId=$PID" |
    Select-Object ProcessId, ParentProcessId, Name
```

For Bash inside WSL if already available:

```bash
printf 'WSL shell PID=%s\n' "$$"
ps -o pid,ppid,comm -p "$$"
```

**Lab deliverable:** four small diagrams plus a paragraph explaining which edges are PPID and which are PTY/network/interop/object-flow. When only one OS is available, use theoretical tables for the other OSes; **do not install WSL or an SSH server** just to finish the lesson.

## 53. Report template and diagram evaluation rubric

Use the same **report template** to compare across runs:

```text
Exercise name:
Observation date/time:
OS and version:
Shell and version:
Terminal frontend (if identifiable):
Controlling TTY / console mode:
Observation commands:

Process nodes (PID/PPID/PGID/SID/TTY if available):
    ...
Edges:
    PPID/parent-child:
    stdin/stdout/stderr:
    PTY/terminal:
    network/WSL interop (if any):
    signal/wait:
Lifecycle timeline:
    T0:
    T1:
    T2:
Uncertainties:
Why the diagram matches the evidence:
```

Be careful **not to record full argv/environment** that may contain tokens, passwords, or sensitive personal paths. Include only minimal technical metadata; if PIDs are collected on a shared environment, respect observation permissions.

**Self-assessment rubric (100 points):**

| Criterion | Points |
| --- | ---: |
| Accurate count of **verified process nodes** and namespace boundaries | 20 |
| Distinguishing **PPID** from PTY, I/O, network, and logical calls | 20 |
| Accurate drawing of stdin/stdout/stderr and pipe paths | 15 |
| Explaining builtins, subshells, `exec`, foreground/background | 15 |
| Timeline of spawn/wait/exit, exit status, and signals where relevant | 10 |
| Evidence: OS, shell, observation commands, timestamp | 10 |
| Safety compliance: test-only commands, no secret leaks, no impact on other processes | 10 |

A submission is **not considered verified** if the diagram fills in fake PIDs/PPIDs without marking them illustrative. Conversely, writing **“parent frontend unverified”** with a reason is sound scientific method, not a flaw.

## 54. Set of 35 diagramming and analysis exercises

The exercises below can be done on paper first; only execute observations **restricted to your own test shell/processes**. Each exercise should include a process tree, data flow (if applicable), timeline, and a one-sentence conclusion.

**Exercise 1 — Identifying terms.** Draw five nodes: terminal frontend, PTY, Bash, external `sleep`, output file. Label each node **process**, **kernel interface**, or **file**; explain why they cannot share a single edge type.

**Exercise 2 — One terminal tab.** In your active Bash, record `$$`, `$PPID`, `tty` output, and `ps -p "$$"`. Draw the shell, observed parent, and terminal I/O relationship; do not extrapolate the frontend PID.

**Exercise 3 — Terminal device.** A Bash instance returns `/dev/pts/3`. Is `pts/3` the PID of the terminal app? Redraw PTY master/slave and where the shell sits.

**Exercise 4 — Builtin.** Use `type -a cd` and `type -a pwd`. Diagram `cd /tmp` in Bash; why must it affect the shell's working directory instead of only a separate child?

**Exercise 5 — External executable.** Use `sleep 4 &`, save `$!` immediately, inspect PID/PPID with `ps`, then `wait`. Draw the child before and after exiting; do not put illustrative PIDs in place of real numbers.

**Exercise 6 — Distinguishing functions.** Write a Bash function calling only the `printf` builtin; draw the call graph and process tree separately. Why is a function not automatically a process?

**Exercise 7 — Simple pipeline.** Draw two diagrams for `printf 'a\n' | tr a b`: an assumed process tree and the guaranteed pipeline byte flow; note the builtin caveat.

**Exercise 8 — Three stages.** For `printf '%s\n' a ab | grep a | sort`, label stdout/stdin at each junction. If one stage fails, which shell option governs the pipeline exit status?

**Exercise 9 — Pipeline and stderr.** A command writes stdout to a pipe and stderr to the terminal. Draw the two separate edges; why does `|` in standard Bash not automatically push stderr through the pipe?

**Exercise 10 — Redirection.** Draw FD 1/FD 2 when using `>file 2>&1` and `2>&1 >file`. Explain why the order changes stderr's destination.

**Exercise 11 — Truncate risk.** When can `tool > /some/file` affect the file—before or after `tool` succeeds? Analyze on paper only; do not touch real files.

**Exercise 12 — Subshell scope.** Assign a dummy variable outside `(...)` and change it inside. Draw both scopes and show why the outer variable remains unchanged.

**Exercise 13 — `$$` vs `BASHPID`.** In Bash supporting `BASHPID`, compare the PID shown outside and inside a subshell. Why can `$$` stay unchanged while the current process differs?

**Exercise 14 — Command substitution.** For `x=$(printf 'hi\n')`, draw stdout capture into variable `x` and explain trailing newline handling. Why is this not the child modifying the parent's environment?

**Exercise 15 — `exec`.** Draw before/after for `bash -c 'exec sleep 2'`. When is the process PID preserved while the program inside the process changes?

**Exercise 16 — Script invocation.** Compare `bash ./script.sh` and `. ./script.sh` on a test file that only modifies a dummy variable. Diagram the difference in process and scope.

**Exercise 17 — Background job.** Diagram `sleep 5 &`, `jobs -l`, and `wait "$pid"`. Does background mean stdin/stdout/stderr are detached from the terminal?

**Exercise 18 — Job ID.** The shell prints `[1] 4321` upon creating a job. Distinguish `1` from `4321`, and explain why one pipeline job can contain multiple PIDs.


**Exercise 19 — Ctrl+C.** A foreground group has two processes and a background group has one process. Draw the typical SIGINT target when the user presses Ctrl+C; do not send a real signal.

**Exercise 20 — Ctrl+Z.** Draw job state transitions for foreground → stopped → background running → foreground running. Without job control, which assumptions no longer hold?

**Exercise 21 — `wait` and exit.** Bash spawns child PID C and waits via `wait C`. Draw the lifecycle until the child is reaped. Why can `wait` not be used to wait on an arbitrary PID on the machine?

**Exercise 22 — Reparent.** A shell terminates before its child. Draw two PPID snapshots before and after, labeled with timestamps and OS namespace. Why is current PPID alone insufficient to know who originally spawned a process?

**Exercise 23 — Environment.** Parent exports `DEMO_LEVEL=one` then spawns child; child sets `two`. Draw environment propagation direction and explain why the parent does not automatically see `two`.

**Exercise 24 — CWD.** An external command spawns while the shell is in `/home/demo`. The command changes its own CWD; does the shell's CWD change too? Draw separate process states.

**Exercise 25 — PATH.** `type -a python3` reports multiple locations. Distinguish executable lookup from terminal/PTY; record the executable path only after verification.

**Exercise 26 — Three-line script.** A script contains a variable assignment, builtin `printf`, and external `sleep`. Draw the accurate process tree without creating one process node per line.

**Exercise 27 — Windows Terminal.** Draw frontend, ConPTY/console backend, PowerShell, and a Windows executable. Mark logical/PTY edges and PPIDs that require further measurement with CIM.

**Exercise 28 — PowerShell object pipeline.** For `1,2,3 | Where-Object { $_ -gt 1 } | ForEach-Object { $_ * 10 }`, draw the object flow and compare with a Unix pipeline using two native executables.

**Exercise 29 — PowerShell background jobs.** Diagram the difference between `Start-Job` and `Start-ThreadJob` per typical implementations. Distinguish PowerShell Job ID from OS PID.

**Exercise 30 — CMD.** Compare `echo hello`, `call other.cmd`, and `start "" tool.exe`. Mark what PPID facts cannot be determined from text alone.

**Exercise 31 — WSL.** PowerShell calls `wsl.exe --exec uname -s`. Draw a Windows tree, a Linux tree, and an interop edge. Why can a Linux PID not be treated as a Windows child PID?

**Exercise 32 — SSH.** Draw local shell → SSH client, network path, remote sshd/session handling → remote shell. Contrast remote PTY allocation with a remote command without a PTY.

**Exercise 33 — CI without TTY.** A pipeline runs inside a runner and `tty` reports not a tty. Draw shell, native child, and log collector, explaining why the job still works normally.

**Exercise 34 — Container PID namespace.** A process sees PID 1 inside the container and a different host PID. Draw both views with namespace labels, indicating where init/reaping is needed.

**Exercise 35 — Capstone exercise.** Design a diagram containing: terminal frontend, PTY, Bash shell, command substitution generating fake data, a two-stage pipeline, and a background `sleep` waited on with `wait`. Produce two independent diagrams—**process tree** and **data-flow**—add PGID grouping if evidenced, spawn/exit timeline, read-only observation commands, and at least three things you **cannot conclude** from a single `ps` snapshot. If running hands-on, create only your own short-lived children and do not send signals to unrelated processes.

## 55. Takeaways

- **Terminal frontend, PTY/console backend, shell, and child executable are distinct components.** A tab name does not prove the executable/shell or PID relationship.
- **The PPID tree and the data-flow graph are not the same diagram.** A pipeline can consist of siblings in the process tree while bytes flow from an earlier stage's stdout to a later stage's stdin.
- **PTY/terminal, pipes, file descriptors, and files are not processes.** Draw I/O edges separately; do not invent fake PID nodes.
- **PID/PPID, PGID, SID, and TTY explain different aspects.** The foreground process group governs Ctrl+C/Ctrl+Z, while PPID represents the current parent relationship.
- **Shell builtins and functions do not necessarily spawn children.** External executables typically do, though pipelines, subshells, and shell optimizations change execution behavior.
- **Quoting, arguments, and `PATH` determine which executable runs**, not PTY relationships; when diagramming the target program, verify the real executable and version.
- **Subshells do not mutate parent state backward**; command substitution captures stdout. In Bash supporting `BASHPID`, `$$` may not reflect the current process inside a subshell.
- **`exec` replaces the process image**, potentially preserving the PID. `source` runs code in the current shell context; these are two distinct mechanisms.
- **Background `&` does not mean full terminal detachment**; `wait`, job groups, signal handling, and process lifetime must be drawn according to actual conditions.
- **A PowerShell object pipeline does not mean one OS process per stage.** `Start-Job`, thread jobs, and `Start-Process` follow different execution models.
- **Windows Terminal, WSL, SSH, IDEs, CI, and containers introduce brokers, namespaces, or network boundaries.** Do not connect PIDs arbitrarily across Windows/Linux/hosts, and do not assume the terminal frontend is the shell's PPID.
- **A `ps`/process-listing snapshot is only one instant in time**; parents can exit, processes can be reparented, PIDs can be reused, and short-lived children can be missed.
- **A valid lab submission requires evidence and a legend**: label real measurements, assumptions, edge types, timeline, stdin/stdout/stderr, signals, and areas with insufficient data.
- **Use harmless observation commands and short-lived children**, avoiding impact on others' processes or printing environments/command arguments containing secrets.

Accurately diagramming **the relationship between terminal, shell, and child processes** lets you explain why the terminal is an interface, how pipelines wire data between processes, when the shell waits or does not wait for children, and where signals/exit status actually travel. Start with a **logical diagram**, add **observed PID/PPID/PGID/TTY**, and refine the drawing to match the exact OS and shell in use. An evidence-backed diagram is far more valuable than a tidy tree that conflates different relationship types.