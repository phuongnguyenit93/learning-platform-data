# `rules:if` with Variables, Logical Expressions, and Regular Expressions

In GitLab CI/CD, `rules:if` lets you decide whether a job is added to a pipeline based on variable values and conditional expressions. This allows a single `.gitlab-ci.yml` file to apply different testing, build, and deployment flows for branches, tags, merge requests, or different pipeline sources.

`if` expressions are evaluated by GitLab when creating the pipeline, before GitLab Runner executes `script`. Therefore, their syntax is the CI/CD expression language, not shell syntax. This lesson covers how to check variables, combine logical conditions, and use regular expressions to select the right jobs.

## 1. Basic Structure of `rules:if`

A job can declare a `rules` list. Each rule can contain `if` to test an expression:

~~~yaml
unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Run unit tests for merge requests"
~~~

GitLab evaluates rules from top to bottom and uses the first matching rule. If the `if` expression is true, the job is added to the pipeline, unless that rule sets `when: never`. If no rule matches, the job is not added to the pipeline.

When a rule matches without declaring `when`, GitLab uses the job's `when`; if the job does not declare it either, it defaults to `on_success`. A `when` attribute inside a rule takes precedence over a job-level `when`.

Expressions are commonly wrapped in YAML single quotes, using double quotes for string literals being compared. This keeps the entire expression as a single scalar and prevents YAML from misinterpreting `:` or special characters:

~~~yaml
rules:
  - if: '$CI_COMMIT_BRANCH == "main"'
~~~

## 2. Checking Whether Variables Are Defined and Their Values

In `rules:if` expressions, variables are referenced with the `$VARIABLE` syntax. You can check whether a variable exists, is empty, or has a specific value.

| Expression | Meaning |
| --- | --- |
| `$VARIABLE == null` | Variable is not defined. |
| `$VARIABLE != null` | Variable is defined, even if its value is empty. |
| `$VARIABLE == ""` | Variable is defined but has an empty value. |
| `$VARIABLE != ""` | Variable has a non-empty string value. |
| `$VARIABLE` | Variable is defined and non-empty. |

For example, add a deploy job only when `DEPLOY_ENV` is present:

~~~yaml
deploy:
  stage: deploy
  rules:
    - if: '$DEPLOY_ENV != null && $DEPLOY_ENV != ""'
  script:
    - echo "Deploy to configured environment"
~~~

You can use the shorthand expression `$DEPLOY_ENV` if you only need to check that the variable has a non-empty value. However, when you need to distinguish an undeclared variable from a declared-but-empty variable, use `null` and `""` separately.

A non-empty string such as `"false"` or `"0"` is still treated as truthy (having a value) when using the variable name alone in an expression. If you need a Boolean check per project convention, compare explicitly against the agreed-upon string:

~~~yaml
publish-image:
  stage: package
  rules:
    - if: '$PUBLISH_IMAGE == "true"'
  script:
    - echo "Publish image"
~~~

Equality `==` and inequality `!=` comparisons are case-sensitive. For example, `"Production"` differs from `"production"`. If you need a case-insensitive comparison, use a regex with the `i` flag.

## 3. Comparing Two Variables and Combining Conditions

You can compare the values of two variables directly. A variable must be on the left-hand side of the comparison:

~~~yaml
deploy-default-branch:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - echo "Deploy default branch"
~~~

In the example, the job is added only when the current branch matches the project's default branch. The right-hand side can also be a CI/CD variable; there is no need to pass values to a shell for comparison.

The two basic logical operators are:

- `&&`: AND, true when both sides are true.
- `||`: OR, true when at least one side is true.

For example, run integration tests only when the pipeline is a merge request or a push to the default branch, and `RUN_INTEGRATION` equals `true`:

~~~yaml
integration-tests:
  stage: test
  rules:
    - if: '($CI_PIPELINE_SOURCE == "merge_request_event" || $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH) && $RUN_INTEGRATION == "true"'
  script:
    - echo "Run integration tests"
~~~

Parentheses group the OR conditions before combining them with the AND condition. GitLab evaluates parenthesized expressions first; `&&` has higher precedence than `||`. Use parentheses when an expression has multiple operators to make intent explicit and avoid misreading evaluation order.

The following example corresponds to the condition: the default branch, or the `release` branch, provided in both cases that `DEPLOY_ALLOWED` has a non-empty value:

~~~yaml
deploy:
  stage: deploy
  rules:
    - if: '($CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH || $CI_COMMIT_BRANCH == "release") && $DEPLOY_ALLOWED'
  script:
    - echo "Deployment is allowed"
~~~

Do not place quotes around only part of a combined expression. If quoting is needed for YAML, wrap the entire expression in single quotes and use double quotes for string literals inside.

## 4. Negating Conditions

You can use `!=` to check that two values differ and `!~` to check that a string does not match a regex. For example, skip a deploy job on the `main` branch:

~~~yaml
deploy-feature:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH != "main"'
  script:
    - echo "Deploy non-main branch"
~~~

Or add a job only when the branch name does not start with `draft/`:

~~~yaml
review-deploy:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH !~ /^draft\//'
  script:
    - echo "Deploy review environment"
~~~

In GitLab 18.11 and later, expressions also support the `!` negation operator to negate an expression or grouped expression, such as `!$VARIABLE` or `!($VARIABLE == "main")`. When compatibility with older versions is needed, use `!=`, `!~`, or order rules with `when: never` instead of this newer operator.

Note: negating a variable name checks whether the variable is empty or undefined, not whether it holds the Boolean string `"false"` or number `"0"`. To check for a specific value, use an explicit comparison, such as `$FEATURE_ENABLED != "true"`.

## 5. Matching with Regular Expressions

The `=~` operator checks whether a value matches a regular expression; `!~` checks that it does not match. Regex patterns must be enclosed in forward slashes `/.../` and are evaluated using RE2 syntax.

Example running a job only on branches prefixed with `feature/`:

~~~yaml
feature-tests:
  stage: test
  rules:
    - if: '$CI_COMMIT_BRANCH =~ /^feature\//'
  script:
    - echo "Run feature branch tests"
~~~

Regular expressions are case-sensitive by default. You can add the `i` flag at the end of the pattern for case-insensitive matching:

~~~yaml
release-check:
  stage: test
  rules:
    - if: '$CI_COMMIT_BRANCH =~ /^release\//i'
  script:
    - echo "Run release checks"
~~~

Regular expressions match substrings by default. If you want to match only the entire branch name against a pattern, use `^` at the start and `$` at the end. For example, `/^release-v[0-9]+\.[0-9]+$/` matches `release-v2.4` but does not match `test-release-v2.4-extra`.

Some common symbols in RE2:

| Symbol | Meaning | Example |
| --- | --- | --- |
| `^` | Start of string | `/^feature/` |
| `$` | End of string | `/hotfix$/` |
| `.` | Any single character | `/v1.0/` |
| `[abc]` | One character in the set | `/^v[123]$/` |
| `[0-9]` | One digit | `/^release-[0-9]+$/` |
| `+` | One or more times | `/^feature-.+$/` |
| `*` | Zero or more times | `/^hotfix-.*$/` |
| `?` | Zero or one time | `/^colou?r$/` |
| `(...)` | Expression group | `/^(feature|bugfix)\//` |
| `\.` | Literal dot | `/^v[0-9]+\.[0-9]+$/` |

RE2 does not support some features from other regex engines, including lookahead, lookbehind, and backreferences. If a pattern requires those features, rewrite it using simpler groups and matches supported by RE2.

## 6. Storing Regex Patterns in CI/CD Variables

The right-hand side of `=~` or `!~` can be a CI/CD variable containing a regex pattern. The variable's value must include the leading and trailing `/` delimiters:

~~~yaml
variables:
  RELEASE_BRANCH_PATTERN: '/^release-v[0-9]+\.[0-9]+$/'

release-tests:
  stage: test
  rules:
    - if: '$CI_COMMIT_BRANCH =~ $RELEASE_BRANCH_PATTERN'
  script:
    - echo "Run release branch tests"
~~~

In the example, `RELEASE_BRANCH_PATTERN` holds the full regex. GitLab uses that value as the pattern to match against `CI_COMMIT_BRANCH`.

Variables inside the regex content are not expanded further. For example, if `PATTERN` has the value `'/^$PREFIX-/'`, GitLab does not replace `$PREFIX` inside the pattern with the value of `PREFIX`. Store the complete final pattern in one variable or write the pattern directly in the expression.

Do not use nested variables to construct dynamic variable names in `rules:if`. Expressions should reference known CI/CD variables directly so results remain predictable and easy to verify.

## 7. Matching Scope and Ref Considerations

When using regex to match ref names, GitLab matches only the branch or tag name portion. If a ref is displayed with a repository path, the repository path portion is matched literally, not as a regex. The `@` character separates the ref from the repository path; if you need to match a literal `@` character in a ref name, use the hex code `\x40` in the pattern.

Example validating a branch or tag against a version pattern:

~~~yaml
version-check:
  stage: test
  rules:
    - if: '$CI_COMMIT_REF_NAME =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
  script:
    - echo "Validate version ref"
~~~

`CI_COMMIT_REF_NAME` can represent either a branch or tag name. If the task is meant only for tags, target `CI_COMMIT_TAG`; if it is meant only for branches, target `CI_COMMIT_BRANCH`:

~~~yaml
tag-release:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/'
  script:
    - echo "Release a semantic version tag"
~~~

## 8. Combining `if` with Other Rules

A rule can combine `if` with conditions such as `changes` or `exists`. When multiple conditions appear in the same rule, all must be true for the rule to match. For example, run backend tests in a merge request only when files in the backend directory change:

~~~yaml
backend-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
      changes:
        - backend/**/*
        - shared/**/*
  script:
    - echo "Run backend tests"
~~~

In this example, the pipeline source condition and the file change condition are evaluated together. If the pipeline is a merge request but no matching files changed, the job is not added.

Pay attention to `rules:changes` when used with pipelines that lack a corresponding push event, such as scheduled or manually triggered pipelines. In those cases, consider `compare_to` to specify the baseline ref; otherwise, `changes` may always evaluate to true.

## 9. Common Mistakes and How to Verify

- **Placing a variable on the right-hand side of a standard comparison:** write `$VARIABLE == $OTHER_VARIABLE`, rather than reversing a literal on the left like `"value" == $VARIABLE`.
- **Confusing undefined variables with empty variables:** use `null` to check for undefined and `""` to check for an empty value.
- **Assuming `"false"` evaluates to false:** it is still a non-empty string; compare explicitly with `"true"` or `"false"`.
- **Missing `/` delimiters around regex:** `=~` and `!~` require the regex pattern to be wrapped in forward slashes.
- **Forgetting start/end anchors:** `/release/` also matches `pre-release-test`; use `^` and `$` when you need a full-string match.
- **Using regex features outside RE2:** lookarounds and backreferences are not supported in these expressions.
- **Expecting nested variables to expand:** variables inside regex content are not expanded further; do not construct dynamic variable names in expressions.
- **Placing a general rule before a specific rule:** the first matching rule ends evaluation; order rules intentionally.
- **Forgetting expressions run before the Runner:** inspect rule results in CI Lint and the pipeline's job list, not in shell logs when the job was never created.

CI Lint helps catch syntax errors and evaluates configurations in certain contexts. When testing variable-based conditions, test representative values for both true and false cases, such as default branch, feature branch, valid tag, malformed tag, empty variable, and undeclared variable.

## 10. Practice

Create three jobs: `branch-build`, `tag-release`, and `merge-request-check`. Use `rules:if` so the first job runs only on branch pushes, the second runs only on tags matching the `vX.Y.Z` version pattern, and the third runs only in merge requests. Observe the job list when pushing a branch, pushing a tag, and creating a merge request.

Next, create a `DEPLOY_ALLOWED` variable and add a `deploy` job only when the variable equals `"true"` and the current branch is either the default branch or the `release` branch. Test the values `true`, `false`, an empty string, and an undeclared variable to distinguish each check.

Finally, move the version regex pattern into a `RELEASE_BRANCH_PATTERN` variable, try omitting the `/` delimiters, adding an unexpected prefix, and enabling the `i` flag. Use CI Lint to validate the configuration and explain why regex patterns need delimiters, why anchors change matching results, and why GitLab uses RE2 for `rules:if`.

## References

- [GitLab Docs: Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
