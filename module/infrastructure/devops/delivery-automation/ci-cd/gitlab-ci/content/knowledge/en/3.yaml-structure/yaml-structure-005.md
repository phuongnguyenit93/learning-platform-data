# Multiline Strings with `|` and `>`

In GitLab CI/CD, the **.gitlab-ci.yml** file uses YAML to describe pipelines, jobs, and the commands GitLab Runner needs to execute. A shell command can be quite long, or a job may need to run multiple commands in sequence. YAML provides two block string styles commonly used for these cases: **literal block** with **|** and **folded block** with **>**.

These two symbols determine how YAML handles newline characters inside the string. They are not shell operators when placed in a YAML scalar declaration position. Understanding the difference helps you write readable configurations while preserving the exact meaning of your commands.

## 1. Block Strings in YAML

A scalar is a single value such as a string, number, or boolean. YAML lets you write a string across multiple lines using a block scalar. After **|** or **>**, content begins on the next line and must be indented deeper than the declaration line:

~~~yaml
job_name:
  script:
    - |
      echo "First line"
      echo "Second line"
~~~

In this example, **-** starts an item in the **script** command list; **|** indicates that this item is a block string. YAML strips the common leading indentation from each content line, then preserves or folds newline characters depending on the scalar style.

Content lines must be indented consistently. Use spaces, not tabs, for YAML indentation. If a line is indented less than required, YAML may report an error or interpret the content unexpectedly. When content is inside a list item such as **- |**, keep the command lines indented deeper than the line containing **-**.

## 2. `|` Preserves Newlines

The **|** symbol is called the literal style. YAML preserves newline characters between content lines, so each command line remains on its own line in the resulting string.

~~~yaml
check_context:
  stage: test
  script:
    - |
      set -e
      echo "Starting checks"
      printf 'Project: %s\n' "$CI_PROJECT_PATH"
      printf 'Commit: %s\n' "$CI_COMMIT_SHORT_SHA"
      test -n "$CI_COMMIT_SHA"
~~~

The **script** item above contains a string with multiple command lines. When GitLab Runner executes the job, the shell receives the command block with its line breaks intact. The **echo**, **printf**, and **test** commands are therefore separated by newlines just like in a standard shell script.

**set -e** instructs the shell to stop when a regular command returns a non-zero exit code. This is useful in a multiline block: if an intermediate check or command fails, the job does not keep running subsequent commands as if everything succeeded. For complex conditional constructs or shell pipelines, check how your shell handles errors and explicitly check exit codes when necessary.

Choose **|** when you need multiple independent commands, **if** blocks, loops, heredocs, or a script snippet that requires preserved newlines for the shell to parse it correctly.

## 3. `>` Folds Lines into Spaces

The **>** symbol is called the folded style. Instead of keeping every newline, YAML typically converts newlines between consecutive content lines into a single space. This style is suitable when you want to format a long string across multiple lines in the YAML file while keeping the final result on a single line.

~~~yaml
show_pipeline:
  stage: test
  script:
    - >
      printf 'project=%s commit=%s pipeline=%s\n'
      "$CI_PROJECT_PATH"
      "$CI_COMMIT_SHORT_SHA"
      "$CI_PIPELINE_ID"
~~~

The shell receives a single **printf** command with arguments separated by spaces. Line breaks in the YAML file only aid readability; they do not create boundaries between shell commands.

This point is crucial. If you write:

~~~yaml
script:
  - >
    echo "First command"
    echo "Second command"
~~~

YAML folds the two lines into a single string roughly equivalent to:

~~~sh
echo "First command" echo "Second command"
~~~

The shell runs a single **echo** command with multiple arguments, rather than running two separate echo commands. If the goal is to run multiple commands, use **|** or declare each command as a separate item in the **script** list.

The **>** style is best suited for wrapping a single long command across lines, such as a command with many options or arguments. Do not use it to separate independent commands.

## 4. Comparing `|` and `>`

| Characteristic | Literal **|** | Folded **>** |
|---|---|---|
| Newlines between content lines | Preserved | Typically converted to a space |
| Common use case | Multiple shell commands or content requiring preserved formatting | A single long command formatted across multiple lines |
| Good example | **set -e**, followed by **mkdir**, **cp**, **test** | A **printf**, **curl**, or build command with many arguments |
| Risk when misused | A multiline block may need explicit error handling | Separate command lines may be merged into one command |

With both styles, blank lines have special meaning. In a folded block, a blank line creates a paragraph break and preserves a newline rather than merely folding into a space. Lines indented deeper than the common indentation level may also keep their own line breaks. Therefore, if a configuration includes blank lines or special indentation, validate the YAML and inspect the actual string the job receives.

## 5. Controlling Trailing Newlines

In addition to literal or folded style, YAML provides a *chomping indicator* to control how trailing newlines at the end of a block are handled. There are three common options:

| Syntax | Trailing Newline Handling |
|---|---|
| **|** or **>** | Keeps a single trailing newline by default (clip); extra trailing blank lines are removed. |
| **|-** or **>-** | Removes all trailing newlines (strip). |
| **|+** or **>+** | Keeps all trailing newlines and blank lines (keep). |

The example below illustrates these indicators in YAML variable values:

~~~yaml
variables:
  MESSAGE_DEFAULT: |
    Build completed
    Ready for review
  MESSAGE_NO_FINAL_NEWLINE: |-
    Build completed
    Ready for review
  MESSAGE_KEEP_TRAILING_LINES: |+
    Build completed
    Ready for review

~~~

The difference lies at the end of the value. With **|**, the value ends with one newline. With **|-**, the trailing newline is stripped. With **|+**, blank lines added at the end of the block are also preserved. Multiline variables can be useful when a job needs to pass text content to another tool; choose the ending style that matches the format expected by that tool.

These indicators also work with folded blocks. For instance, **>-** both folds content lines according to folded rules and strips the trailing newline. Chomping indicators do not change line-folding rules in the middle of the string.

## 6. Practical Example: Generating a Build Info File

A common use case is generating a report or metadata file after a build. Use **|** to write multiline shell commands and a heredoc to preserve the file content formatting:

~~~yaml
write_build_info:
  stage: package
  script:
    - |
      set -e
      cat > build-info.txt <<EOF
      Project: $CI_PROJECT_PATH
      Commit: $CI_COMMIT_SHORT_SHA
      Pipeline: $CI_PIPELINE_ID
      EOF
      cat build-info.txt
  artifacts:
    paths:
      - build-info.txt
    expire_in: 1 week
~~~

YAML strips the common indentation before passing the content to the shell. As a result, the closing heredoc delimiter **EOF** is aligned properly for the shell to recognize it. With **<<EOF**, the shell expands environment variables inside the content using the job's current values. If you want the heredoc content to preserve literal **$** characters without variable expansion, quote the delimiter in single quotes, such as **<<'EOF'**.

After the job succeeds, GitLab saves **build-info.txt** as an artifact according to **artifacts.paths**. You can open the job details page to download the file and verify the commit or pipeline that generated it. Artifact paths are relative to the project working directory in the job.

## 7. Common Errors

| Symptom | Cause | Fix |
|---|---|---|
| GitLab reports invalid YAML | Block content is improperly indented or uses tabs for indentation. | Use spaces and indent content lines deeper than the **|** or **>** declaration line. |
| Two shell commands are merged together | Used **>** when each line was meant to be a separate command. | Switch to **|** or split each command into separate **script** items. |
| One long command is split into multiple commands | Used **|** when only wrapping a single command for readability. | Use **>** and verify spacing between arguments after folding. |
| Job succeeds even though a command in the block failed | The final exit code of the block did not reflect an earlier failure. | Use **set -e**, chain commands with **&&**, or check exit codes explicitly. |
| Generated file has unexpected trailing blank lines | Wrong chomping indicator chosen. | Use **|-** to strip the trailing newline or **|+** to keep trailing blank lines as required. |
| Heredoc does not terminate | Heredoc delimiter is indented inside the shell string or delimiter names do not match. | Check content after YAML strips common indentation; place the closing delimiter with exact name and alignment. |

Another note: a **#** character inside a block scalar is part of the string content, not a YAML comment. When the string is passed to the shell, the shell may interpret **#** as a comment according to shell rules. Similarly, YAML does not expand environment variables inside block strings; replacing **$CI_PROJECT_PATH** or other variables happens when the shell runs the command.

## 8. Hands-On Practice

Create a test job in **.gitlab-ci.yml** and complete the following tasks:

1. Use **|** to print the project name, commit SHA, and pipeline ID on three separate lines.
2. Use **>** to write a long **printf** command across multiple YAML lines that produces a single-line output.
3. Use **|** with a heredoc to write build information to a file, then declare that file in **artifacts.paths**.
4. Try changing **|** to **>** in an example with two echo commands and observe the log to see how the two lines are folded together.
5. Use **|-** and **|+** in two string values, then check the number of trailing newlines received by a tool.

Before pushing, run CI Lint or GitLab's configuration validator to catch syntax errors. After pushing, open the pipeline, read the job log, and download the artifact to inspect the actual output. Running on a Runner confirms that the configuration is both valid YAML and executes as expected in the shell.

## 9. Self-Check

- [ ] I can explain that **|** preserves newlines between content lines.
- [ ] I can explain that **>** folds consecutive content lines into spaces.
- [ ] I know to choose **|** for multiple shell commands and **>** for a single long command.
- [ ] I understand how **|-**, **|**, and **|+** handle trailing newlines differently.
- [ ] I know why consistent indentation is necessary and why tabs must be avoided in YAML.
- [ ] I have tested a job and inspected the log or artifact in GitLab.
