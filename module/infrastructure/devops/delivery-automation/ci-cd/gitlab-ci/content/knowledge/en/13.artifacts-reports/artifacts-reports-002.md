# artifacts:paths and selecting the right files to collect

In a GitLab CI/CD pipeline, a build or test job often generates many files: installer packages, manifest files, logs, reports, and temporary files. If a job finishes without declaring output storage, these files may no longer be available for download or for passing to jobs in later stages. The **artifacts:paths** field tells GitLab which files and directories to collect after the job finishes running.

Choosing the right artifact paths helps the pipeline preserve necessary outputs, reduce transfer sizes, and avoid accidentally including secret files or temporary data in downloadable packages. This lesson guides you through identifying the working directory, using globs, excluding files, verifying results, and choosing appropriate retention durations.

## 1. What is an artifact and what does paths do?

An artifact is the output of a job saved by GitLab so users can download it or other jobs can use it. Artifacts typically include build packages, manifest files, test reports, or logs that need to be retained.

**artifacts:paths** is a list of paths relative to the project working directory used by the Runner for the job, typically corresponding to the **CI_PROJECT_DIR** variable. GitLab collects files matching these paths when the job completes and uploads them as the job's artifacts.

Simple example:

~~~yaml
build_app:
  stage: build
  script:
    - mkdir -p dist
    - printf 'Build completed\n' > dist/build-info.txt
  artifacts:
    paths:
      - dist/
      - build-info.txt
    expire_in: 1 week
~~~

The job creates the **dist/** directory and the **build-info.txt** file. GitLab saves the contents of **dist/** along with the file in the project root directory. Users can open the job page to download the artifacts for a period of one week.

Paths in **paths** are calculated from the project directory. If the repository structure is:

~~~text
my-project/
├── .gitlab-ci.yml
├── build-info.txt
├── dist/
│   ├── app.tar.gz
│   └── manifest.json
└── src/
~~~

then valid paths in the example above are **build-info.txt**, **dist/**, **dist/app.tar.gz**, or **dist/manifest.json**. Do not use arbitrary paths on the Runner machine such as **/tmp/output** or **C:\temp\output** to declare project artifacts. Copy the outputs you want to keep into a directory inside the project working directory before the job ends.

## 2. Selecting the right output directories and files

Before writing **artifacts:paths**, clearly determine which outputs have value after the job finishes:

| Output | Should it be saved? | Reason |
|---|---|---|
| Build package used for deployment or release | Yes | It is the primary output needed by later jobs or users. |
| Manifest containing version, commit, and checksum | Yes, when traceability is needed | Helps identify which source a package was built from. |
| Test or coverage reports | Yes, if downloading or inspection is needed | Preserves evidence and analysis data for the run. |
| Logs needed for incident investigation | Yes, when useful | Supports diagnostics after the job finishes. |
| Dependency cache or package manager directories | Usually no | Cache is specifically designed for dependencies; packaging them as artifacts usually causes bloat. |
| Temporary files, tokens, private keys, config files with passwords | No | Not shared outputs and could expose secrets. |

An easy-to-manage way to organize outputs is to place files that need saving into one or a few dedicated directories, such as **dist/**, **reports/**, or **test-results/**. Then the artifact configuration stays concise and easy to review.

~~~yaml
package_app:
  stage: build
  script:
    - npm ci
    - npm run build
    - mkdir -p reports
    - printf 'commit=%s\n' "$CI_COMMIT_SHORT_SHA" > reports/build-info.txt
    - find dist reports -type f -print
  artifacts:
    paths:
      - dist/
      - reports/build-info.txt
    expire_in: 14 days
~~~

This example assumes the build command creates the **dist/** directory. The **find** command prints the list of files before the job finishes so you can verify actual paths against the artifact list. If the directory does not exist or lacks expected files, fix the build command or paths before troubleshooting the upload step.

Do not select the entire repository with a glob matching every file at every level when you only need the build package. Broad configurations easily pull source files, dependencies, large logs, or unnecessary data into artifacts.

## 3. Using specific paths and glob patterns

**paths** accepts file paths, directories, and glob patterns to select multiple files. Commonly used wildcards:

| Pattern | Common meaning | Example |
|---|---|---|
| Single asterisk | Matches multiple characters within a single path level | Selects ZIP files directly inside the dist/ directory. |
| **?** | Matches a single character | **reports/test-?.xml** matches names like **test-1.xml**. |
| Double asterisk | Matches across multiple directory levels | Selects XML files in subdirectories under reports/. |
| Directory path | Collects contents inside the directory | **dist/** saves outputs in the build directory. |

Example saving only the release package and XML reports:

~~~yaml
artifacts:
  paths:
    - "dist/*.zip"
    - "reports/**/*.xml"
    - "reports/summary.txt"
  expire_in: 30 days
~~~

Quoting glob patterns helps YAML preserve special characters and clarifies that the value is a string. When using globs, verify actual filenames, case sensitivity, and directory depth. A pattern with only a single asterisk after the dist directory does not select ZIP files in subdirectories; if outputs reside deeper, use a double-asterisk pattern or specify the full path.

A build directory can contain many file types. If you only want to save the release package, choose the exact extension or output path rather than collecting the entire directory. If a job creates multiple files with dynamic names, use a narrow glob pattern that sufficiently covers those files and verify the result with a listing command.

## 4. Excluding unnecessary files with exclude

The **artifacts:exclude** attribute removes paths from the set of files selected by **paths**. This allows keeping an output directory while omitting files that do not need to be downloaded, such as source maps, temporary files, or large reports.

~~~yaml
build_frontend:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    exclude:
      - "dist/**/*.map"
      - "dist/tmp/**/*"
    expire_in: 1 week
~~~

In this example, GitLab collects outputs in **dist/**, then excludes **.map** files and contents inside **dist/tmp/**. **exclude** does not automatically exclude recursively just because you write a directory name. If you need to omit all contents in a subdirectory, write a pattern covering the files inside as in the YAML configuration above.

**exclude** only applies to files already selected within the job's artifact scope. If a path is not selected by **paths** or **untracked**, there is no need to add it to **exclude**. Check exclusion patterns carefully: an overly broad pattern can exclude the release package or manifest you need to keep.

## 5. Distinguishing paths, exclude, and untracked

The three attributes serve different purposes:

| Attribute | Function |
|---|---|
| **paths** | Selects files and directories to save as artifacts. |
| **exclude** | Omits certain files already within the scope selected by **paths** or **untracked**. |
| **untracked: true** | Adds files untracked by Git to artifacts, in addition to paths declared in **paths**. |

**untracked: true** can be useful when a job generates many new files whose names are not fixed. However, it can also pull debug files, local configuration files, or temporary data not intended for sharing into artifacts. This attribute ignores rules in **.gitignore**, so files ignored by Git may still be included in artifacts. If you must use **untracked**, combine it with **exclude** and inspect the package contents after the run.

~~~yaml
collect_outputs:
  stage: test
  script:
    - mkdir -p reports
    - printf 'temporary result\n' > reports/result.txt
    - printf 'debug details\n' > debug.log
  artifacts:
    paths:
      - reports/
    untracked: true
    exclude:
      - "debug.log"
    expire_in: 2 days
~~~

In this example, the artifact includes the contents of **reports/** and files untracked by Git, except **debug.log**. Before enabling **untracked**, check whether the script might create secret files or unexpected files. For release pipelines, declaring specific **paths** is usually easier to control.

## 6. Using variables in artifact paths

GitLab Runner supports expanding CI/CD variables in several artifact attributes such as **name**, **paths**, and **exclude**. This expansion is performed by the Runner before globs are evaluated; it is not shell command interpolation inside the YAML file.

Example saving outputs per branch:

~~~yaml
artifacts:
  name: "package-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
  paths:
    - "dist/$CI_COMMIT_REF_SLUG/"
  expire_in: 1 week
~~~

**CI_COMMIT_REF_SLUG** creates a name component better suited for paths or filenames than raw branch names that may contain slashes. **CI_COMMIT_SHORT_SHA** helps distinguish artifacts across commits. Ensure the build command actually writes outputs into the expanded directory.

Do not put shell syntax like **$(date)** or command substitution into **paths** expecting the Runner to execute it. If dynamic directory names are needed, create the directory in **script**, use an appropriate CI/CD variable, and write outputs to the declared path.

## 7. When are artifacts uploaded?

Choosing files and setting upload conditions are two separate decisions. **paths** determines **which files** are selected; **artifacts:when** determines **which job status** triggers an upload.

| **artifacts:when** | Behavior |
|---|---|
| **on_success** | Upload when the job succeeds; this is the default. |
| **on_failure** | Upload when the job fails. |
| **always** | Attempt upload regardless of whether the job succeeds or fails, except in certain cases when the job times out. |

Example saving test logs even when tests fail:

~~~yaml
test_app:
  stage: test
  script:
    - mkdir -p test-results
    - npm run test:ci
  artifacts:
    when: always
    paths:
      - test-results/junit.xml
    expire_in: 7 days
~~~

The path must still exist when the job finishes. In the example, the **test:ci** script in package.json must be configured to run the test suite with a JUnit reporter and write the file to **test-results/junit.xml**. If tests fail before creating the XML file, **when: always** cannot generate that file on behalf of the test tool. Check the reporter configuration and ensure the tool writes results even when tests fail.

Artifacts from earlier jobs are typically downloaded into the working directory of jobs in later stages. If you only want to receive artifacts from certain jobs, use **dependencies** or **needs:artifacts** according to the pipeline structure. This controls whether later jobs download outputs; it does not change the **paths** list chosen by the artifact-producing job.

## 8. Distinguishing artifacts:paths from artifacts:reports

**artifacts:paths** saves files for users to download and other jobs to use. **artifacts:reports** declares report formats for GitLab to parse and display in the UI, such as JUnit, coverage, or security reports.

~~~yaml
test_app:
  stage: test
  script:
    - mkdir -p test-results
    - npm run test:ci
  artifacts:
    when: always
    paths:
      - test-results/
    reports:
      junit: test-results/junit.xml
    expire_in: 7 days
~~~

Here **reports:junit** enables GitLab to parse test results and display test details. Reports are uploaded regardless of whether the job succeeds or fails; **artifacts:when** does not change that rule. **paths** also keeps the XML file for users to download, though regular paths still follow **artifacts:when**. Declaring a report does not replace selecting the file in **paths** when you want that file to appear as a regular downloadable artifact.

## 9. Retention duration and artifact names

**expire_in** specifies how long artifacts are kept before expiring. For example:

~~~yaml
artifacts:
  name: "release-$CI_COMMIT_REF_SLUG"
  paths:
    - dist/*.tar.gz
    - dist/manifest.json
  expire_in: 30 days
~~~

Choose retention duration based on purpose:

- Debug reports or temporary test results may only need to be kept for a few days.
- Artifacts used for review or acceptance testing may need to be retained longer so the team can re-download them.
- Release packages requiring long-term retention should be pushed to a package registry or an appropriate release storage system, rather than relying on temporary job artifacts.

If **expire_in** is not declared, GitLab uses the instance default expiration. By default, GitLab keeps artifacts from the latest pipeline on each ref and the latest successful pipeline if those are two different pipelines; this setting can also retain artifacts from the latest failing pipeline or one blocked by a manual job. Artifacts kept under this rule do not expire according to **expire_in**. If you need to control storage usage, check the **Keep artifacts from most recent successful jobs** setting at the project or instance level.

**name** sets the filename of the downloaded artifact archive. You can include a branch slug or commit in the name so users can identify its origin. The archive name does not change the paths inside the artifact nor the selected file contents.

## 10. Verifying the right files before upload

A syntactically valid **paths** configuration can still fail to create the expected artifact if the script writes files elsewhere. Before ending the job, verify:

1. The output directory exists.
2. The expected files are created with the exact name and path.
3. The files have content and are not empty files left by a failed build step.
4. Glob patterns match the actual files.
5. Files omitted by **exclude** are not outputs that need to be kept.
6. No tokens, private keys, **.env** files, or credentials exist inside the collected directory.

Example check before upload:

~~~yaml
package_app:
  stage: build
  script:
    - mkdir -p dist
    - ./scripts/package.sh dist/app.tar.gz
    - test -s dist/app.tar.gz
    - find dist -type f -print
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/manifest.json
    expire_in: 14 days
~~~

The **test -s** command fails the job if the package does not exist or has zero size. **find** lets you see which files exist in the output directory. Once the pipeline runs, open the job page and check the Artifacts section to confirm GitLab uploaded the right archive.

## 11. Common errors

| Symptom | Cause | How to resolve |
|---|---|---|
| Job reports no artifact files found | Paths in **paths** do not match where the script creates files. | List files before the job ends and fix paths relative to the project root. |
| Artifact contains too many files | Using an overly broad directory or glob. | Narrow **paths**, move outputs to keep into a dedicated directory, and use **exclude** for auxiliary files. |
| Cannot exclude files in subdirectories | **exclude** only specifies the directory name without specifying the contents to omit. | Use a glob pattern covering files inside the subdirectory, as shown in the exclude example. |
| Artifact is missing newly created files | Files are ignored by Git or not written to the working directory; configuration selects other **paths**. | Check file location, **.gitignore**, **untracked**, and the **paths** list. |
| Artifact is not uploaded when job fails | **artifacts:when** is using the default **on_success**. | Use **when: always** or **on_failure** when failure logs need to be kept. |
| Downstream job does not see artifacts | Downstream job does not download artifacts from the producing job or artifacts expired. | Check stages, **needs**, **dependencies**, and retention duration. |
| Artifact contains secret files | Selected the entire working directory or enabled **untracked** too broadly. | Use specific paths, remove sensitive files from outputs, and inspect the archive. |
| Artifact name has wrong branch | Using a branch variable unsuitable for filenames or paths. | Use **CI_COMMIT_REF_SLUG** and check how the Runner expands variables. |

If GitLab reports that no files match the artifact paths, start from the output creation log and the file listing in the working directory. Do not fix **paths** by expanding it to the entire repository before knowing where the missing file is.

## 12. Hands-on exercise

In a test repository, create a build job and perform the following:

1. Create a **dist/** directory containing a **.tar.gz** package, a manifest, and a source map file.
2. Declare **artifacts:paths** to keep only the package and manifest.
3. Add **exclude** to omit source maps and temporary directories.
4. Try replacing explicit paths with a glob, then compare the list of files in the archive.
5. Enable **untracked: true**, create an untracked debug file, and observe whether it gets collected; add **exclude** to omit it.
6. Intentionally fail a test step and use **artifacts:when: always** to preserve reports for investigation.
7. Open the job page, download the artifact, and verify that the archive contains the expected files without temporary files or secrets.

## 13. Self-check

- [ ] I know that **artifacts:paths** uses paths relative to the project directory.
- [ ] I can select output files and directories appropriate to the job's purpose.
- [ ] I use single asterisk, question mark, and double-asterisk patterns with the right scope.
- [ ] I understand that **exclude** omits files from the selected set and requires explicitly specifying subdirectory contents.
- [ ] I can distinguish **paths**, **exclude**, and **untracked**.
- [ ] I know how to use CI/CD variables in artifact paths and names.
- [ ] I distinguish the **when** upload condition from file selection with **paths**.
- [ ] I distinguish downloadable artifacts from reports parsed by GitLab via **artifacts:reports**.
- [ ] I inspect archives after upload to avoid storing secret files or unnecessary data.

## References

- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: artifacts:paths, exclude and untracked](https://docs.gitlab.com/ci/yaml/#artifactspaths)
- [GitLab Docs: Downloading artifacts from earlier stages](https://docs.gitlab.com/ci/jobs/job_artifacts/#fetching-artifacts)
