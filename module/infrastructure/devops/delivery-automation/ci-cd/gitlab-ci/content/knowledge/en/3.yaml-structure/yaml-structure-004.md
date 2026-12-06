# Indentation, Lists, Strings, and Special Characters in YAML

The `.gitlab-ci.yml` file describes a pipeline using YAML. YAML uses whitespace and data structures to represent stages, jobs, variables, commands, and execution conditions. Therefore, even a small change in indentation or quotes can cause GitLab to interpret the configuration differently or reject pipeline creation.

This lesson belongs to the **YAML Structure** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module guides designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, deploying, and managing artifacts, cache, secrets, merge requests, and release environments. Mastering YAML syntax helps you describe these automation steps more clearly, verify them easily, and avoid errors safely.

## Objectives

After this lesson, you will be able to:

- Read mapping, sequence (list), and scalar (single value) structures in YAML.
- Indent consistently to express parent-child relationships between keys and elements.
- Choose between unquoted strings, single-quoted strings, double-quoted strings, and multiline strings.
- Handle `:`, `#`, brackets, control characters, and variable expressions in `.gitlab-ci.yml`.
- Distinguish YAML syntax errors from GitLab CI configuration errors and verify configurations with CI Lint.

## 1. How Does YAML Represent Data?

YAML primarily uses three structural types:

- **Mapping**: a collection of key-value pairs. Each key precedes a colon, followed by its value.
- **Sequence**: an ordered list. Each item starts with a hyphen and a space.
- **Scalar**: a single value, such as a string, number, boolean, or null.

Standalone YAML example:

```yaml
project:
  name: sample-api
  active: true
  maintainers:
    - An
    - Binh
```

In this example, `project` is a nested mapping. `name` and `active` are keys with scalar values. `maintainers` is a sequence of two strings. The `-` creates a list item; child keys of `project` are indented deeper than the `project` level.

In `.gitlab-ci.yml`, these structures appear constantly:

```yaml
stages:
  - validate
  - test

variables:
  NODE_ENV: "test"

unit_test:
  stage: test
  script:
    - npm ci
    - npm test
```

`stages` is a list of stage names; `variables` is a mapping of variables; `unit_test` is a mapping describing a job. `script` is a list of commands that the runner executes.

## 2. Indentation Defines Structure

YAML uses indentation to indicate which item belongs to which key or list element. Use spaces—typically two spaces per nesting level—and keep indentation consistent throughout the entire file. Do not use tabs for indentation.

Valid example:

```yaml
build_app:
  stage: build
  script:
    - npm ci
    - npm run build
```

`stage` and `script` are at the same level inside the `build_app` job. The two commands are items in the `script` list, so they are indented deeper than the `script` key.

Incorrect example because `script` is not at the same level as `stage`:

```yaml
build_app:
  stage: build
   script:
    - npm run build
```

The `script` key has one extra space compared to `stage`, making the structure inconsistent. GitLab may report a YAML parsing error before creating the pipeline.

### Indentation with Lists Containing Mappings

A list element can also be a mapping. This case commonly appears in `rules`, `needs`, `services`, and several other settings.

```yaml
deploy:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
    - if: '$CI_COMMIT_TAG'
      when: on_success
```

Each `-` starts an item in the `rules` list. The `if` and `when` keys are indented deeper than `-` because they belong to that item's mapping. The second item begins in the same column as the first item.

Do not align visually by guesswork. When adding a new key, compare it against sibling keys above it and explicitly verify which mapping or sequence it belongs to.

## 3. Lists and Nested Types in GitLab CI

GitLab CI keys that commonly use sequences include:

| Key | Role | Example |
| --- | --- | --- |
| `stages` | Declares stage order | `- build`, `- test`, `- deploy` |
| `script` | Commands inside a job | `- npm ci`, `- npm test` |
| `before_script` | Commands run before `script` | `- node --version` |
| `after_script` | Commands run after the main script | `- echo "finished"` |
| `tags` | Selects runners with matching tags | `- linux`, `- docker` |
| `rules` | List of conditions determining whether a job is added to the pipeline and how it runs | `- if: ...` |

Example of `rules` containing multiple mappings:

```yaml
publish:
  stage: deploy
  script:
    - ./scripts/publish.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: manual
    - if: '$CI_COMMIT_TAG'
      when: on_success
    - when: never
```

GitLab evaluates rules from top to bottom and uses the first matching rule. In this example, the job can run manually on the `main` branch, runs automatically when the pipeline is for a tag, and is excluded from the pipeline if none of the earlier rules match. `when: never` acts as the fallback rule to exclude the job in remaining cases.

Some keys expect a scalar instead of a list. For instance, `stage` takes a single stage name, and `image` takes an image name. Do not put a `-` before these values:

```yaml
test_api:
  stage: test
  image: node:22-alpine
  script:
    - npm test
```

In `.gitlab-ci.yml`, a job is typically a mapping with keys such as `stage`, `image`, `tags`, `rules`, `variables`, and `script`. GitLab accepts `script` as either a single string or a list of strings; using a list makes each command stand out clearly. Verify the data types accepted by each key in the GitLab CI/CD documentation; valid YAML is not necessarily valid CI configuration.

## 4. Writing Strings and Choosing Quotes

YAML supports unquoted strings, single-quoted strings, and double-quoted strings. Choose the style that preserves your value as intended.

### Unquoted Strings

Simple strings can be written directly:

```yaml
image: node:22-alpine
stage: test
description: Run unit tests
```

However, certain characters have syntactic meaning. If a value contains a colon followed by whitespace, a `#` that could start a comment, or starts with a special character, wrap the string in quotes.

### Single-Quoted Strings

Single quotes are useful when a value needs to contain double quotes or GitLab expressions:

```yaml
variables:
  RELEASE_NOTE: 'Deploy: "candidate" #2'

check_branch:
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
```

The `:` and `#` characters in `RELEASE_NOTE` remain part of the string because the entire value is enclosed in single quotes. In `if`, the outer single quotes belong to YAML syntax; the inner double quotes are part of the GitLab expression.

If you need a literal single quote inside a single-quoted string, write two consecutive single quotes:

```yaml
variables:
  MESSAGE: 'It''s ready to deploy'
```

The parsed value is `It's ready to deploy`.

### Double-Quoted Strings

Double quotes allow escape sequences such as `\n`, `\t`, `\"`, and `\\`:

```yaml
variables:
  WINDOWS_PATH: "C:\\build\\output"
  TWO_LINES: "first line\nsecond line"
  MESSAGE: "The job says: \"passed\""
```

Inside double-quoted strings, backslashes act as escape characters. If you want a literal `\`, you usually need to write `\\`. When escapes are not needed, single quotes are often easier to read.

### Values That Look Like Numbers, Booleans, or Null

YAML can interpret certain unquoted values as data types such as numbers, booleans, or null. Words like `true`, `false`, `yes`, `no`, `on`, `off`, `null`, or digit-only strings may be interpreted differently depending on the YAML version and parser.

In GitLab CI, environment variable values usually need to be strings. Wrap them in quotes if you want to preserve exact text:

```yaml
variables:
  FEATURE_ENABLED: "false"
  RELEASE_CHANNEL: "on"
  BUILD_NUMBER: "0012"
  EMPTY_LABEL: "null"
```

For example, `BUILD_NUMBER: "0012"` preserves leading zeros. Written unquoted, a parser might interpret it as a numeric value and lose the original formatting.

## 5. Handling Special Characters

Some characters are used by YAML as delimiters or indicators. They can appear normally inside quoted strings, but require care in unquoted values.

| Character | Common Meaning in YAML | Safe Way to Write |
| --- | --- | --- |
| `:` | Separates key and value when followed by whitespace | Quote strings like `'Deploy: production'` |
| `#` | Starts a comment when outside quotes and in an appropriate position | Quote values containing `#`, e.g., `"build #12"` |
| `-` | Starts a list item when followed by whitespace | Quote strings starting with a hyphen if ambiguous |
| `[ ]`, `{ }` | Flow-style sequence and mapping structures | Quote if they are literal text characters |
| `&`, `*` | Anchor declaration and alias reference | Quote if storing these characters as literal text |
| `!` | YAML tag directive | Quote strings starting with `!` |
| `|`, `>` | Starts literal or folded multiline block scalar | Use proper block scalar syntax or quote if literal text |
| `'`, `"` | String delimiters | Choose the appropriate quote style or escape per rules |

Error-prone example if written unquoted:

```yaml
variables:
  RELEASE_NOTE: Deploy: production #2
```

The parser may treat `:` as a structural separator and everything after `#` as a comment, resulting in an unintended value or invalid YAML. Write instead:

```yaml
variables:
  RELEASE_NOTE: 'Deploy: production #2'
```

### Quotes in `script` Commands

Shell commands can contain colons, brackets, `#`, or quotes. When a command contains characters that YAML might misinterpret, quote the entire command scalar:

```yaml
script:
  - 'printf "Status: %s\n" "$CI_JOB_STATUS"'
  - 'echo "Build #2 is ready"'
```

The outermost single quotes are YAML syntax and are stripped when YAML is parsed. The shell receives the command with the inner double quotes intact. Quotes belonging to the shell command continue to work in the shell after GitLab passes the command to the runner.

An important distinction: YAML does not expand the `$CI_JOB_STATUS` variable itself. YAML only stores the string content. Variables are supplied by GitLab in the job environment, and the shell expands variables when executing commands. For `rules:if`, GitLab evaluates the expression using GitLab CI's expression syntax.

## 6. Multiline Strings: `|` and `>`

YAML has two block scalar styles commonly used to represent multiline text:

- `|` (literal) preserves newline characters within the content.
- `>` (folded) folds normal text lines into spaces; blank lines still create paragraph breaks.

In `script`, use `|` when you want to write multiple shell commands on separate lines:

```yaml
verify:
  stage: test
  script:
    - |
      echo "Checking runtime"
      node --version
      npm ci
      npm test
```

Lines in the block must be indented deeper than the `- |` line. When parsed, YAML produces a scalar containing the command lines with newline characters; the runner executes that content as a script block.

The `>` style is useful when you want to wrap a long text value across multiple lines in the file while keeping the result as a single line:

```yaml
variables:
  RELEASE_SUMMARY: >
    The application was built and tested
    before publishing to the staging environment.
```

The value of `RELEASE_SUMMARY` is folded into a single line with spaces between regular lines. Do not use `>` if you want each shell command executed on its own line; use `|` for that purpose.

### Controlling Trailing Newlines

You can add a chomping indicator after `|` or `>`:

| Syntax | Behavior for Trailing Newlines |
| --- | --- |
| `|` or `>` | Keeps one trailing newline (clip, default) |
| `|-` or `>-` | Removes trailing newline and trailing blank lines (strip) |
| `|+` or `>+` | Keeps all trailing newlines and blank lines (keep) |

Usually, `|` is the clearest choice for multiline scripts. Only use `-` or `+` when the exact trailing formatting matters to the consuming tool.

## 7. Complete `.gitlab-ci.yml` Example

The following example combines mappings, sequences, scalars, indentation, quoted strings, and `rules` expressions:

```yaml
stages:
  - validate
  - test

variables:
  NODE_ENV: "test"
  ENABLE_DIAGNOSTICS: "false"
  RELEASE_NOTE: 'Pipeline: "verify" # sample'

validate:
  stage: validate
  image: node:22-alpine
  script:
    - 'printf "Environment: %s\n" "$NODE_ENV"'
    - |
      node --version
      npm ci
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: on_success

test:
  stage: test
  image: node:22-alpine
  script:
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
      when: on_success
```

Reading the configuration in order:

1. `stages` is a sequence specifying that the `validate` stage runs before `test`.
2. `variables` is a mapping; values are quoted to preserve string types, including the text `false` and content containing `:` or `#`.
3. `validate` and `test` are two jobs. Each job has child mappings/keys for `stage`, `image`, `script`, and `rules`.
4. `script` is a sequence of commands. The second item of `validate` is a `|` block scalar containing multiple shell commands.
5. `rules` is a sequence of mappings. The `if` expressions are quoted per YAML syntax; GitLab evaluates the expression contents.

Both jobs in the example are only added to pipelines for merge requests or the `main` branch. To apply this to a real project, adjust the image, commands, and conditions to match the project's environment; ensure the runner can pull the image and has permission to pick up the jobs.

## 8. Common YAML Errors and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `mapping values are not allowed here` | `:` appears in an unquoted string or indentation is wrong | Quote strings containing colons and recheck indentation levels |
| `did not find expected key` | A child key is misaligned or missing a separator | Align sibling keys at the same level and check `:` delimiters |
| `found character that cannot start any token` | Tab or special character in an invalid position | Replace indentation tabs with spaces; quote values containing special characters |
| Variable value is altered | Parser interpreted an unquoted value as a number, boolean, or null | Enclose values that must stay literal in quotes |
| Text after `#` disappears | `#` was interpreted as the start of a comment | Quote the entire string containing `#` |
| Job has `script` but config is rejected | YAML may be valid, but data types or keys do not match GitLab CI schema | Check key names and value types against GitLab CI/CD documentation |
| Job does not run despite valid YAML | `rules`, `workflow`, stage, tags, or runner conditions are not met | Check pipeline results and logs; inspect conditions and runners separately |

## 9. Verifying with CI Lint

After editing `.gitlab-ci.yml`, check the configuration using GitLab's CI Lint or Pipeline Editor:

1. Open the project in GitLab and navigate to the CI/CD section, then open CI Lint or Pipeline Editor (exact location varies by UI version).
2. Paste the `.gitlab-ci.yml` content or select the configuration to validate.
3. Run Validate and read any error messages, including the lines or positions indicated by GitLab.
4. Fix any issues and re-validate before committing the configuration.
5. Once the configuration is valid, run the pipeline and inspect each job's log to confirm commands execute properly.

CI Lint verifies YAML syntax and GitLab CI configuration structure. A valid result does not guarantee jobs will succeed: runners may be offline, tags may not match, images may fail to pull, environment variables may be missing, or application commands may fail. Always inspect pipeline logs to diagnose runtime failures.

## Completion Checklist

- [ ] Can distinguish mappings, sequences, and scalars.
- [ ] Use spaces and consistent indentation; never use tabs to indent YAML.
- [ ] Write lists and nested mappings correctly in `script`, `tags`, and `rules`.
- [ ] Know when to quote strings and how to handle `:`, `#`, quotes, and special characters.
- [ ] Choose `|` for multiline content needing preserved newlines and understand how `>` folds lines.
- [ ] Distinguish valid YAML syntax from valid GitLab CI configuration and verify with CI Lint.

Once you can read and write these constructs confidently, you can edit `.gitlab-ci.yml` intentionally, understand why the parser interprets each value the way it does, and troubleshoot configuration errors faster before moving on to designing multi-job, multi-stage pipelines.
