# Saving, Opening, and Replaying JShell Session Contents

## 1. Why Save Session State?

JShell is an interactive environment: you enter declarations, expressions, and commands step by step; valid snippets are held in the current session's state. When you close JShell, the session's in-memory working state does not automatically become a reopenable project file.

Save and restore commands help you actively manage what you have entered:

- **/save** writes the source code of active snippets to a file.
- **/open** reads a file and processes its contents as JShell input.
- **/reload** resets the tool state and then replays the valid history of the current session.
- **/reset** clears entered declarations and restarts the execution state; startup code is run again.

An important point is distinguishing a persistent saved file from the history that JShell keeps in the running session. Use /save when you need to save to a file to keep it; use /reload when you want to rebuild state from history still managed by the current session.

## 2. /save: Saving Active Snippets

Basic syntax:

~~~text
/save <file>
~~~

This command saves the source code of active snippets to the specified file. The file can use any extension; for example, .jsh is commonly used for JShell input content.

For example, enter a variable and a method:

~~~text
jshell> int base = 21;
base ==> 21

jshell> int doubled() {
   ...>     return base * 2;
   ...> }
|  created method doubled()
~~~

Save the active contents:

~~~text
/save session.jsh
~~~

The file session.jsh contains the source code of the active snippets, such as:

~~~java
int base = 21;
int doubled() {
    return base * 2;
}
~~~

/save saves source code so it can be reloaded; it does not save screen output as a complete output transcript. If you want to keep entered commands in sequence as well, check the -history mode.

## 3. Different Save Modes

JShell provides /save forms for different purposes:

| Syntax | Saved Content |
|---|---|
| /save <file> | Source code of active snippets |
| /save -all <file> | Source code of all snippets, including overwritten, rejected, and startup code |
| /save -history <file> | Sequential history of commands and snippets entered since the JShell tool was started |
| /save -start <file> | Current startup definitions |
| /save <id> <file> | Snippets specified by ID; can save a single ID or a range of IDs |

Choose the mode based on your goal:

- Use plain /save when you want to create a clean code file to reload active declarations.
- Use /save -all when you need to keep old overwritten or rejected declarations and startup code as well.
- Use /save -history when you need to preserve the interactive sequence, including entered commands and snippets.
- Use /save -start when you want to export the current startup definitions to a separate file.
- Use /save with IDs when you only need to save a specific part of the session.

A history file can contain commands and values you entered during the session. Inspect its contents before sharing, especially if the session contained internal data, tokens, private paths, or sensitive information.

## 4. /open: Loading Contents from a File into the Session

Syntax:

~~~text
/open <file>
~~~

/open reads a file and processes its contents as JShell input. The contents can include Java declarations, expressions, and JShell commands. Snippets are evaluated in the current session; valid declarations become part of the session state.

For example, after saving session.jsh in the previous section:

~~~text
jshell> /open session.jsh
jshell> System.out.println(doubled());
42
~~~

The System.out.println statement calls the method loaded from the file and prints the result 42.

You can pass a relative filename or an operating system path. Relative filenames are resolved against the JShell process's working directory. Because /open executes contents as input, only load files that you trust and have inspected.

JShell also supports several built-in filenames such as DEFAULT, PRINTING, TOOLING, and JAVASE. These provide JShell's import groups or utility methods; when you need to know their specific contents and purpose, check the built-in help with /help /open.

## 5. Workflow for Saving and Reopening a Session

A simple workflow to preserve needed declarations:

1. Enter the required variables, methods, and types.
2. Run /list to check active snippets.
3. Run /save session.jsh to save the active source code.
4. When you need to rebuild the state, open a new JShell session or reset the current session.
5. Run /open session.jsh to reload the declarations.
6. Test-call a method or inspect a variable to confirm the contents were loaded.

Complete example:

~~~text
jshell> int base = 21;
base ==> 21

jshell> int doubled() {
   ...>     return base * 2;
   ...> }
|  created method doubled()

jshell> /save session.jsh

jshell> /reset

jshell> /open session.jsh

jshell> System.out.println(doubled());
42
~~~

/reset clears entered code and restarts the execution state; startup code is run again. Therefore, save declarations you want to keep before using /reset.

## 6. /reload: Replaying the Current Session's History

Syntax:

~~~text
/reload
~~~

/reload resets the code and execution state of the JShell tool, then replays valid snippets along with /drop commands in the exact order they were entered. The history range starts from when the JShell tool was launched or from the most recent /reset, /reload, or /env.

You can use quiet mode:

~~~text
/reload -quiet
~~~

With -quiet, JShell does not display the replay progress; errors that occur are still shown.

Another option:

~~~text
/reload -restore
~~~

-restore asks JShell to restore the history belonging to the previous session span, bounded by JShell tool launches, /reset, /reload, or /env. It is useful when you need to recover a previous session state within the history JShell still holds.

Distinguish /reload and /open:

| Command | Source Used to Rebuild State |
|---|---|
| /reload | Valid history that the JShell tool still holds in the session |
| /reload -restore | History of the previous session within the span JShell still manages |
| /open session.jsh | Contents of the specified file |
| /reset | Clears entered declarations and reruns startup code |

/reload does not replace saving files. Once the JShell process has exited and the in-memory history is gone, use the file saved with /save and then /open to reload the contents.

## 7. Saving and Using Startup Definitions

JShell can run startup definitions when launched. To save the current startup definitions:

~~~text
/save -start startup.jsh
~~~

You can then specify the startup file when launching JShell:

~~~bash
jshell --startup startup.jsh
~~~

The --startup option uses the specified file as the set of startup definitions instead of the default startup definitions for that run.

If you need to launch without running startup definitions:

~~~bash
jshell --no-startup
~~~

Distinguish three kinds of content:

- Interactive snippets: declarations you enter during a session.
- Startup definitions: content loaded automatically when JShell starts.
- Session files: content you save with /save and explicitly reload with /open.

Avoid putting environment-specific declarations into a shared startup file if other machines do not have the same class path, module path, or required libraries.

## 8. Choosing the Right Save Mode

| Need | Appropriate Command | Reason |
|---|---|---|
| Keep currently used declarations to reopen later | /save session.jsh | Compact file containing only active snippets |
| Keep old, failed, or overwritten snippets as well | /save -all full-session.jsh | Includes all snippet sources under -all mode |
| Keep the sequence of entered commands | /save -history history.txt | Saves sequential history of commands and snippets |
| Share startup configuration | /save -start startup.jsh | Exports current startup definitions |
| Save a specific snippet | /save 5 selected.jsh | Saves only the snippet with the selected ID |
| Replay current history | /reload | Rebuilds state from history still held in JShell |
| Load contents from a saved file | /open session.jsh | Reads and evaluates file contents in the session |

If you need to share a small example, plain /save is usually enough, then inspect the file before sending. If you need to record the experimentation process, use -history. If you need to create a custom startup for a team, use -start and check the dependencies required by the startup file.

## 9. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| /open cannot find the file | Relative path is resolved from a different working directory | Check the current directory or use a full path |
| Loading a file reports an error on a snippet | File is missing dependencies, has incompatible declarations, or contains invalid commands | Read the error on that snippet, add dependencies or fix source contents, then reload |
| /save does not contain old declarations | /save defaults to saving only active snippets | Use /save -all if you need overwritten, rejected, and startup snippets too |
| Saved file has no old output | /save saves source code, not an output log | Add print statements to the file if you want to run and produce output on /open |
| /reload does not restore a long-closed session | The history used by /reload belongs to the span managed by the JShell tool | Use a file saved with /save and reload it with /open |
| /reset loses work-in-progress declarations | /reset clears entered code and restarts execution state | Save first with /save; then use /open to reload |
| Startup file fails on another machine | Environment or dependencies differ from the machine that created the file | Check JDK, class path, module path, and required libraries |
| History file contains data that should not be shared | -history saves entered commands and snippets | Inspect and remove sensitive data before sharing |

When /open encounters an error on a snippet, read the specific message to determine whether it is a syntax or dependency error. Do not assume the entire file loaded successfully just because the /open command was invoked.

## 10. Built-in Help

Commands can be looked up directly inside JShell:

~~~text
/help /save
/help /open
/help /reload
/help /reset
~~~

The help of the running JDK version is the direct reference for syntax and options. If documentation examples differ from results on your machine, check the JDK version and read the built-in help before changing your workflow.

A safe working habit is to save snippets you want to keep with /save, inspect the file, and then use /open to reload when needed. Use /reload for history still managed by JShell and /reset when you intentionally want to restart the execution state.