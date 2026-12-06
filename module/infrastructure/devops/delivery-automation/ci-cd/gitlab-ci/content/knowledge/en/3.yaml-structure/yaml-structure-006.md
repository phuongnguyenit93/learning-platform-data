# Distinguishing YAML Values from Shell-Evaluated Expressions

This lesson belongs to the **YAML Structure** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides designing GitLab CI/CD pipelines with **.gitlab-ci.yml**, from jobs, stages, rules, and runners to building, testing, packaging, and deploying; while also practicing managing artifacts, cache, secrets, merge requests, and release environments. When writing configurations, a common source of errors is confusing YAML syntax, expressions evaluated by GitLab, and commands executed by the shell. These three layers process content at different times, so the same character can carry different meanings depending on where it appears.

After this lesson, you will be able to:

- Explain how YAML parses a value and when a value becomes a string.
- Distinguish YAML quotes from quotes used by the shell.
- Identify where GitLab evaluates `rules:if` expressions and where the shell expands variables.
- Safely write multiline scripts, environment variables, and strings containing special characters.
- Diagnose errors caused by YAML misparsing, GitLab misinterpreting configuration, or the shell executing commands incorrectly.

## 1. Three Processing Layers in a Pipeline

A .gitlab-ci.yml file is not executed like a shell script. Its contents pass through multiple stages:

1. **The YAML parser reads syntax and produces data:** the parser recognizes mappings, sequences, scalars, data types, quotes, and block scalars. At this step, YAML does not run echo commands, read environment variables, or execute $(date).
2. **GitLab reads and evaluates the CI/CD configuration:** GitLab checks structure, identifies jobs, stages, rules conditions, dependency relationships, and fields that support variable expansion. `rules:if` expressions are evaluated by GitLab using GitLab's expression language.
3. **The Runner executes the job:** the runner prepares the environment, constructs the script from the job's commands, and runs it using the configured shell. Inside the script section, the shell handles environment variables, shell quotes, command substitution, pipes, and redirections.

~~~mermaid
flowchart TD
    A[.gitlab-ci.yml file] --> B[YAML parser]
    B --> C[Configuration data: strings, numbers, booleans, mappings, sequences]
    C --> D[GitLab validates and creates pipeline]
    D --> E[GitLab evaluates rules:if and dependency flow]
    E --> F[Runner picks up job]
    F --> G[Shell executes script]
    G --> H[Environment variables, command substitution, pipes, commands]
~~~

The key takeaway is that `$` does not automatically mean "substitute a variable" everywhere. YAML keeps it as an ordinary character inside a scalar. GitLab only expands or evaluates variables in supported fields and phases. The shell processes variables according to shell syntax when executing the script.

| Layer | Example | Processed By? |
|---|---|---|
| YAML value | "release", false, block scalar (symbol \|) | YAML parser |
| Conditional expression | $CI_COMMIT_BRANCH == "main" in rules:if | GitLab expression evaluator |
| Variable in command | "$CI_COMMIT_BRANCH" in script | Shell when running the job |
| Command substitution | $(date -u +%Y-%m-%d) in script | Shell when running the job |

## 2. YAML Parses Values, It Does Not Execute Commands

YAML is a data representation format. Unquoted values can be recognized by the parser as specific data types instead of strings. Common types include:

| YAML Syntax | Type or Meaning Recognized by Parser | Notes in .gitlab-ci.yml |
|---|---|---|
| name: build | String | Usually suitable for job or stage names. |
| enabled: true | Boolean | This is a boolean value, not the string "true". |
| retries: 3 | Integer | Not the string "3". |
| ratio: 1.5 | Float | May lose original textual representation if exact formatting is needed. |
| value: null or value: ~ | Null | Not the string "null" or an empty string. |
| value: "false" | String | Suitable when you need to pass the word false to an environment variable. |

In GitLab CI/CD, many values such as environment variable values, versions, release codes, and configuration flags need to be passed as strings. Enclose them in quotes to prevent YAML from interpreting them as booleans, numbers, or null.

For example:

~~~yaml
variables:
  DEPLOY_ENABLED: "false"
  APP_VERSION: "1.10"
  RETRY_COUNT: "3"
  RELEASE_CHANNEL: "on"
~~~

All values above are strings. If you write DEPLOY_ENABLED: false, YAML produces boolean false; if you write APP_VERSION: 1.10, the parser may produce a floating-point number and drop the trailing decimal formatting. Words like yes, no, on, and off can also be interpreted as booleans in environments using YAML 1.1 rules. The safe practice is to wrap variable values that must remain literal text in quotes.

### YAML Quotes and Scalar Styles

YAML has unquoted scalars, single-quoted scalars, double-quoted scalars, and block scalars. Each form has its own rules:

- **Unquoted:** concise, but certain words and characters have syntactic meaning. For example, # can start a comment in an appropriate position; : followed by whitespace can create a mapping boundary.
- **Single-quoted ('...'):** preserves inner content literally without processing escapes like \n. To include a literal single quote inside the scalar, write two consecutive single quotes ('').
- **Double-quoted ("..."):** supports YAML escapes such as \n, \t, \\, and \". The $ character remains an ordinary character; YAML does not expand shell variables.
- **Literal block (|):** preserves newlines, suitable for multiline scripts.
- **Folded block (>):** typically folds consecutive lines into spaces. Useful for long prose, though care is needed because folding lines can alter how the shell interprets commands.

The example below shows how YAML double quotes turn \n into a newline character in the value:

~~~yaml
variables:
  MESSAGE: "first line\nsecond line"
~~~

If you want to keep the literal backslash and n characters in the value, escape the backslash or use single quotes:

~~~yaml
variables:
  FORMAT: '%s\n'
~~~

In this example, FORMAT contains the backslash literally as written. The printf command interprets the format string when the value is passed to it.

## 3. YAML Quotes Are Not Shell Quotes

This is the most common point of confusion. Quotes surrounding a scalar only tell YAML the boundaries and how to parse the value. Once the parser finishes, the outer YAML quotes are stripped. The Runner receives the scalar content to construct the script.

For example:

~~~yaml
script:
  - 'printf "%s\n" "$CI_COMMIT_BRANCH"'
~~~

YAML single quotes wrap the entire scalar. The value after parsing is:

~~~sh
printf "%s\n" "$CI_COMMIT_BRANCH"
~~~

The shell sees double quotes around $CI_COMMIT_BRANCH, so the shell expands the variable and passes its value to printf. The outer YAML single quotes do not stop the shell from expanding the variable.

To make the shell print the literal text $CI_COMMIT_BRANCH without variable expansion, put shell single quotes inside the scalar content:

~~~yaml
script:
  - |
    printf '%s\n' '$CI_COMMIT_BRANCH'
~~~

In this case, the YAML block scalar preserves the command line as-is. The shell sees single quotes around $CI_COMMIT_BRANCH, so it prints that exact character string.

Compare the three cases:

| Scalar Content After YAML Parsing | How the Shell Interprets It | Result |
|---|---|---|
| printf '%s\n' "$CI_COMMIT_BRANCH" | Shell double quotes allow variable expansion. | Prints the branch value. |
| printf '%s\n' '$CI_COMMIT_BRANCH' | Shell single quotes preserve literal content. | Prints the text $CI_COMMIT_BRANCH. |
| printf '%s\n' $CI_COMMIT_BRANCH | Shell expands the variable, then may perform word splitting and wildcard expansion. | May produce unexpected multiple arguments if the value contains spaces or wildcard characters. |

When passing variables to commands, you should normally use shell double quotes, such as "$CI_COMMIT_BRANCH", to keep the value as a single argument and avoid word splitting or pathname expansion. This is a shell rule, independent of whether the scalar was written with YAML single quotes or double quotes.

## 4. Variables in `script` Are Expanded by the Shell at Runtime

CI/CD variables provided by GitLab to a job typically appear as environment variables. Inside script commands, the shell can read them with $VARIABLE.

~~~yaml
variables:
  BUILD_MODE: "release"

build_app:
  stage: build
  script:
    - printf 'Commit: %s\n' "$CI_COMMIT_SHA"
    - printf 'Mode: %s\n' "$BUILD_MODE"
    - ./build.sh --mode "$BUILD_MODE"
~~~

YAML merely stores the three commands as strings in the script list. When the runner executes, the shell replaces $CI_COMMIT_SHA and $BUILD_MODE with their corresponding environment values. The YAML parser does not know CI_COMMIT_SHA is a CI/CD variable and does not execute build.sh.

### Command Substitution Also Belongs to the Shell

The shell supports $(...) to run a command and replace the expression with that command's output. For example:

~~~yaml
show_build_time:
  script:
    - BUILD_TIME="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    - printf 'Build time: %s\n' "$BUILD_TIME"
~~~

When the job runs, the shell executes date, captures the result, and assigns it to BUILD_TIME. YAML simply keeps the literal expression $(date -u +%Y-%m-%dT%H:%M:%SZ) in the command string. Placing the same syntax in a configuration-only field or inside rules:if does not turn it into a shell command.

### Writing Multiline Scripts with Block Scalars

When commands contain :, #, quotes, or span multiple lines, a block scalar is usually easier to read and less prone to escaping errors:

~~~yaml
deploy_staging:
  stage: deploy
  script:
    - |
      set -eu
      printf 'Deploying commit %s\n' "$CI_COMMIT_SHA"
      if [ "$CI_COMMIT_BRANCH" = "develop" ]; then
        ./deploy.sh staging
      else
        echo 'This job is intended for the develop branch'
        exit 1
      fi
~~~

The | symbol preserves script lines. YAML |- strips the trailing newline of the block; |+ keeps trailing lines. For scripts, | is a predictable choice. The > symbol folds regular text lines into spaces, so it can alter command structure if used for multiline shell scripts.

The actual shell depends on the runner and executor configuration. For example, a runner may use Bash, sh, or PowerShell. Examples in this lesson use POSIX shell syntax; if a job runs on PowerShell, variable syntax, quoting, conditionals, and command substitution differ.

## 5. `rules:if` Is a GitLab Expression, Not a Shell Command

GitLab evaluates rules:if when deciding whether a job is added to the pipeline and when it runs. The value of `if` is an expression written in GitLab syntax. It can reference CI/CD variables and compare values, but it does not run OS commands.

~~~yaml
deploy_production:
  stage: deploy
  script:
    - ./deploy.sh production
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
    - when: never
~~~

YAML parses the `if` scalar into the string $CI_COMMIT_BRANCH == "main". The GitLab expression evaluator reads that string and compares the CI_COMMIT_BRANCH variable with main. The runner only executes script if the job is included in the pipeline and triggered under the corresponding condition.

In rules:if:

- Use GitLab expression operators, such as ==, !=, &&, ||, =~, and !~ in supported contexts.
- Use quotes to represent strings according to expression syntax and to ensure YAML parses the scalar cleanly.
- Do not use shell syntax such as $(git branch), ;, pipes, or if [ ... ] expecting GitLab to execute them.

Example condition based on pipeline source:

~~~yaml
run_for_merge_request:
  script:
    - echo "Validating merge request"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Here, the outermost single quotes are YAML quotes. The double quotes around merge_request_event are part of the GitLab expression after YAML parsing. No shell runs this expression.

If you need to evaluate a condition using a shell command while the job is running, place it inside script:

~~~yaml
check_branch_in_job:
  script:
    - |
      if [ "$CI_COMMIT_BRANCH" = "main" ]; then
        echo 'Main branch'
      else
        echo 'Other branch'
      fi
~~~

The two examples look similar but run at different times: rules:if decides about the job before the runner executes; `if` inside script is evaluated by the shell while the job is running.

## 6. Common Errors When Mixing Layers

| Syntax or Symptom | Why Is It a Problem? | Fix |
|---|---|---|
| variables: DEPLOY: false | YAML creates a boolean, while environment variables usually require strings. | Write DEPLOY: "false". |
| variables: VERSION: 1.10 | YAML may recognize a float, losing the intended text formatting. | Write VERSION: "1.10". |
| Using YAML single quotes around "$TOKEN" thinking the variable will not expand. | YAML quotes are stripped before the shell runs; the shell still sees double quotes and expands the variable. | Use shell single quotes inside the scalar content if you need literal $TOKEN. |
| Putting $(date) in variables: expecting the command to run. | YAML and variable configuration fields are not a shell. | Compute the value inside script, then assign it to a shell variable in the job. |
| Putting if [ "$BRANCH" = "main" ] in rules:if. | rules:if uses GitLab expressions, not shell conditional syntax. | Use $CI_COMMIT_BRANCH == "main" in rules:if, or move the check into script. |
| Writing an unquoted scalar with : or a # comment outside a string position. | YAML may treat the character as mapping syntax or a comment. | Use quotes or a \| block scalar. |
| Using > for a multiline script and seeing commands merged together. | A folded scalar converts regular newlines into spaces. | Use \| to preserve command line structure. |
| Writing echo $VALUE when the value contains spaces or wildcards. | The shell may split a value into multiple arguments or expand filenames. | Use printf '%s\n' "$VALUE" or quote variables appropriately. |

### Example of Diagnosing a Parse Error

Suppose a configuration contains:

~~~yaml
script:
  - echo Build: $CI_COMMIT_SHA # release
~~~

The unquoted scalar has a `:` followed by a space, so YAML may interpret this as mapping syntax instead of a complete shell command. The `#` may also start a comment. A clean fix is to use a block scalar:

~~~yaml
script:
  - |
    echo "Build: $CI_COMMIT_SHA # release"
~~~

After YAML parsing, the runner receives a single command string. The shell expands $CI_COMMIT_SHA; `#` is inside shell double quotes so it is preserved as string content.

## 7. How to Trace a Value Through Each Layer

When a configuration behaves unexpectedly, do not just stare at the original YAML line. Determine step by step what data each layer receives:

1. **Check YAML syntax:** verify indentation, colons, comments, quotes, scalar types, and block scalars. A parse error prevents GitLab from creating a valid configuration.
2. **Check GitLab configuration semantics:** check whether the field has the type GitLab expects; whether rules:if has a valid expression; whether the job is added to the pipeline; and whether variable expansion is supported in that field.
3. **Check shell command content:** determine the exact command that the scalar becomes after YAML parsing. Pay attention to remaining shell quotes, $VARIABLE, and $(command).
4. **Check runner environment:** confirm the shell, executor, environment variables, and access permissions match. A command valid in Bash may be invalid in PowerShell.
5. **Read the job log:** check which commands actually ran, what output was printed, what the exit code was, and at which step the error occurred. Do not print tokens or secrets for debugging.

In the job log, GitLab may display commands after certain preparation steps. However, logs do not always reveal every detail of how the parser or GitLab interpreted the configuration. If the configuration fails to parse, check CI Lint results or configuration error messages before investigating the shell.

## 8. Comprehensive Practice

Consider the following configuration:

~~~yaml
variables:
  DEPLOY_ENABLED: "true"
  RELEASE_LABEL: "candidate-1.10"

publish_candidate:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
    - when: never
  script:
    - |
      printf 'Release: %s\n' "$RELEASE_LABEL"
      if [ "$DEPLOY_ENABLED" = "true" ]; then
        BUILD_DATE="$(date -u +%Y-%m-%d)"
        printf 'Build date: %s\n' "$BUILD_DATE"
        ./publish.sh --label "$RELEASE_LABEL" --date "$BUILD_DATE"
      else
        echo 'Publishing is disabled'
        exit 1
      fi
~~~

Read the configuration in the exact processing order:

- **YAML parser:** receives DEPLOY_ENABLED and RELEASE_LABEL as strings; creates the publish_candidate job; stores rules and script according to YAML structure.
- **GitLab:** evaluates $CI_COMMIT_BRANCH == "main". The job is only added to the pipeline when the condition matches, and waits for manual triggering due to when: manual. The when: never branch acts as the fallback rule.
- **Runner and shell:** when the job runs, the shell expands $RELEASE_LABEL and $DEPLOY_ENABLED; evaluates `if`; executes `date` via command substitution; assigns the result to BUILD_DATE; and then calls publish.sh.

If you change DEPLOY_ENABLED: "true" to DEPLOY_ENABLED: true, YAML may produce a boolean instead of a string. If you move the shell conditional expression into rules:if, GitLab will not execute it as shell code. If you wrap the entire command in YAML single quotes, that still will not stop the shell from expanding $RELEASE_LABEL when the command content contains shell double quotes.

## 9. Self-Check

**Scenario 1:** In script, you write - 'echo "$CI_COMMIT_BRANCH"'. Do the outer single quotes prevent the shell from expanding the variable?

Answer: No. The outer single quotes are YAML quotes and are stripped after parsing. The shell receives echo "$CI_COMMIT_BRANCH", in which the shell double quotes allow variable expansion.

**Scenario 2:** You need to print the literal text $CI_COMMIT_BRANCH to the log. How should you write it?

Answer: Wrap the variable in shell single quotes, for example:

~~~yaml
script:
  - |
    printf '%s\n' '$CI_COMMIT_BRANCH'
~~~

**Scenario 3:** Can rules:if use $(git branch --show-current) to get the branch?

Answer: No. rules:if is evaluated by GitLab using GitLab's expression language before any shell runs. Use an appropriate CI/CD variable such as $CI_COMMIT_BRANCH in the expression.

**Scenario 4:** Why should you write APP_VERSION: "1.10" instead of APP_VERSION: 1.10?

Answer: A version is textual data. Leaving it unquoted can cause YAML to parse it as a float and alter its representation. Quotes keep the value as a string.

**Scenario 5:** When writing a multiline script, should you prefer | or >?

Answer: Usually prefer | because it preserves newlines and command structure. > folds regular lines into spaces, which is better suited for prose or content meant to be wrapped onto a single line.

When you clearly identify what data YAML stores, which expressions GitLab evaluates, and how the shell executes commands, you can write cleaner .gitlab-ci.yml files and pinpoint the exact layer causing an error. This distinction is especially helpful when working with CI/CD variables, rules conditions, strings with special characters, and multi-step deployment scripts.
