# Understanding `always`, `never` Tags and Dynamic Task Listing Limits

In Ansible, `tags` help select which portion of work to run when a playbook performs many steps: installing packages, deploying configurations, verifying, troubleshooting, or running maintenance. Two special tags, `always` and `never`, alter the default task selection rules. When combining them with `include_tasks` or `include_role`, operators must also understand an important limitation: **`--list-tasks` and `--list-tags` cannot see dynamically loaded content during listing**.

This lesson belongs to the **Reusable Content** chapter in the Ansible infrastructure configuration automation track. The concepts connect directly to organizing playbooks, roles, variables, pre-run change verification, and operating consistently across multiple machines. The focus is on accurately predicting which tasks are selected, which are skipped, and what listing tools cannot display.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the rules of `tags: always` and `tags: never`, including tasks carrying multiple tags.
- Predict the effect of `--tags`, `--skip-tags`, and their precedence order.
- Distinguish tag inheritance in `import_tasks`/`import_role` from dynamic loading in `include_tasks`/`include_role`.
- Explain why tasks and tags inside a dynamic include may be absent from `--list-tasks` or `--list-tags` output even though they execute at runtime.
- Structure playbooks for clear tag filtering and controlled change verification.

## 2. Background: How Do Tags Select Tasks?

A task can have zero, one, or multiple tags:

```yaml
- name: Configure web service
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
  tags: [web, config]
```

Attaching tags does not automatically isolate tasks into a separate run; it provides labels for Ansible to filter at runtime. Common invocations:

| Command | Meaning |
| --- | --- |
| `ansible-playbook site.yml` | Runs eligible default tasks; tasks tagged solely `never` are skipped. |
| `ansible-playbook site.yml --tags config` | Selects tasks tagged `config` and eligible tasks carrying `always`. |
| `ansible-playbook site.yml --tags "config,web"` | Selects tasks matching **at least one** of the two tags, plus `always` tasks. |
| `ansible-playbook site.yml --skip-tags web` | Excludes tasks carrying `web`, even if they also carry other tags. |
| `ansible-playbook site.yml --tags all` | Selects all regular tasks while still skipping tasks guarded solely by `never`. |
| `ansible-playbook site.yml --tags "all,never"` | Requests tasks normally excluded by `never` from the default run as well. |

Ansible also supports the selectors `tagged` (tasks with tags) and `untagged` (tasks without tags). These are **command-line selectors**, not replacements for domain labels. When `--skip-tags` and `--tags` are combined, **skip rules override select rules**.

Two distinct steps must be separated:

1. **Tag-based task selection:** an unselected task will not proceed to normal execution.
2. **Conditional evaluation/execution:** a selected task can still be blocked by `when: false`, fail due to missing permissions, or hit another runtime condition. `always` does not bypass `when`.

## 3. `always`: Selected by Default, Still Excludable

`always` is a reserved tag name in Ansible. Tasks tagged `always` are normally selected even when the operator filters by an unrelated tag:

```yaml
- name: Display target environment
  ansible.builtin.debug:
    msg: "Deploy to {{ inventory_hostname }}"
  tags: always

- name: Apply web configuration
  ansible.builtin.debug:
    msg: "Configure web"
  tags: web
```

With `--tags web`, both the environment display task and the web configuration task are selected. With `--tags database`, the `always` task is still selected while the `web` task is skipped.

However, the name `always` **does not mean invulnerable**:

- `--skip-tags always` excludes tasks carrying `always`.
- `--skip-tags web` also excludes a task carrying `[always, web]`.
- `when` and other execution conditionals remain in effect.
- An `always` task inside a dynamic include will not execute if the include itself is not selected to open; a child tag cannot force Ansible into a skipped include branch.

**Relation to fact gathering:** the implicit `Gathering Facts` task typically carries the `always` tag. Therefore, running `--tags config` does not mean Ansible necessarily skips gathering facts. Exceptions occur when the enclosing play is tagged and excluded, or when relevant tags are explicitly skipped. If a play does not need facts, set `gather_facts: false` to make your intent explicit. Ansible's role argument validation tasks can also carry the `always` tag.

An easily confused detail: `tags: always` is completely different from the `always:` section in a `block`/`rescue`/`always` error-handling construct. The `always:` block section is a post-block branch; it **does not grant the `always` tag** to tasks inside it.

## 4. `never`: Excluded from Default Runs, Explicitly Callable

`never` is also a special tag. A task tagged only `never` is skipped in default runs, even when `--tags all` is passed:

```yaml
- name: Print diagnostic variables on request
  ansible.builtin.debug:
    var: hostvars[inventory_hostname]
  tags: [never, diagnose]
```

This task has **two** valid ways to be invoked: `--tags never` or `--tags diagnose`. Crucially, `never` does not act as an absolute lock when the task simultaneously carries another tag.

| Run Mode | Task Carrying `[never, diagnose]` |
| --- | --- |
| Without `--tags` | Skipped |
| `--tags all` | Skipped |
| `--tags never` | Selected |
| `--tags diagnose` | Selected |
| `--tags "all,never"` | Selected |
| `--tags diagnose --skip-tags never` | Excluded because `--skip-tags` takes higher precedence |

**Be careful with tag inheritance.** If a `never`-tagged task sits inside a play, block, role, or static import that also carries `maintenance`, the task can be triggered by `--tags maintenance`. Likewise, if a dynamic include uses `apply: {tags: maintenance}`, child tasks can receive that extra tag. Consequently, `never` is useful for designing on-demand tasks, but it is not an authorization or change-approval mechanism. Risky steps still require `when` guards, inventory limits, access controls, and proper operational procedures.

## 5. Practice: One Playbook, Multiple Selection Outcomes

The following example runs on the control node itself and uses only `ansible.builtin.debug`; it modifies no system configuration. Create two files:

**File `site.yml`**

```yaml
---
- name: Demonstrate special tags and dynamic include
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: A - Message always selected
      ansible.builtin.debug:
        msg: "A: always"
      tags: [always]

    - name: B - Load operational tasks
      ansible.builtin.include_tasks: tasks/operations.yml
      tags: [ops]

    - name: C - Diagnostics only on request
      ansible.builtin.debug:
        msg: "C: diagnose"
      tags: [never, diagnose]

    - name: D - Regular untagged work
      ansible.builtin.debug:
        msg: "D: untagged"
```

**File `tasks/operations.yml`**

```yaml
---
- name: B1 - Check operational state
  ansible.builtin.debug:
    msg: "B1: ops"
  tags: [ops]

- name: B2 - Deep check on request
  ansible.builtin.debug:
    msg: "B2: never + ops"
  tags: [never, ops]
```

Run the following variations and note which task names actually get selected:

| Command (arguments after `ansible-playbook site.yml`) | Expected Outcome |
| --- | --- |
| *(none)* | A, B (include), B1, D. B2 and C are skipped due to `never`. |
| `--tags ops` | A, B, B1, B2. B2 runs because it also has the requested `ops` tag. |
| `--tags diagnose` | A, C. B is not selected, so B1/B2 are never loaded. |
| `--tags never` | A, C. B2 does **not** run because task B (include) only has `ops` and was skipped. |
| `--tags "all,never"` | A, B, B1, B2, C, D. |
| `--tags ops --skip-tags never` | A, B, B1. B2 is excluded despite having `ops`. |
| `--skip-tags always` | B, B1, D. A is excluded; B2/C remain filtered out by `never`. |

Direct verification commands:

```bash
ansible-playbook -i localhost, site.yml
ansible-playbook -i localhost, site.yml --tags ops
ansible-playbook -i localhost, site.yml --tags never
ansible-playbook -i localhost, site.yml --tags ops --skip-tags never
```

Two memorable lessons from this experiment:

1. `never` paired with a regular tag can be selected using that regular tag.
2. With `include_tasks`, **inner tasks are evaluated only after the include itself has been selected and executed**. Thus, `--tags never` cannot pierce through an include carrying only `ops` to reach B2.

## 6. How Do Static Imports and Dynamic Includes Differ?

Ansible has two families of task and role reuse mechanisms:

- **Static loading:** `ansible.builtin.import_tasks`, `ansible.builtin.import_role`, and play-level `roles:`. Content is expanded during the playbook parsing phase.
- **Dynamic loading:** `ansible.builtin.include_tasks`, `ansible.builtin.include_role`. Ansible loads content only when execution reaches the include task and its conditions permit.

| Characteristic | `import_tasks` / `import_role` | `include_tasks` / `include_role` |
| --- | --- | --- |
| When child tasks appear | During playbook parsing (static) | At runtime, when reaching the include |
| Tags on the calling statement | Inherited down to child tasks | Default to applying only to the include task |
| `--list-tasks` | Lists child tasks | Cannot list child tasks |
| `--list-tags` | Sees child task tags | Unaware of tags existing only inside dynamic content |
| Using `loop` on the call itself | Cannot be used like a dynamic include | Supports loops |
| Best suited for | Stable task structure, easy pre-run inspection | Loading tasks based on runtime conditions or variables |

Example of two similar-looking constructs with different tag inheritance:

```yaml
# Static: the deploy tag propagates to tasks inside deploy.yml.
- name: Statically load deployment steps
  ansible.builtin.import_tasks: tasks/deploy.yml
  tags: deploy

# Dynamic: the deploy tag only selects the include task itself.
- name: Dynamically load deployment steps
  ansible.builtin.include_tasks: tasks/deploy.yml
  tags: deploy
```

In the dynamic example, passing `--tags deploy` allows Ansible to load `deploy.yml`, yet child tasks without `deploy` or `always` may still be filtered out. This is a common reason learners say "the include ran, yet nothing inside executed."

### Approach A: Selecting Individual Tasks Inside an Include

If child tasks should define their own labels, let the include be entered and then filter by child tags:

```yaml
# site.yml
- name: Load selectively runnable tasks
  ansible.builtin.include_tasks: tasks/maintenance.yml
  tags: always
```

```yaml
# tasks/maintenance.yml
- name: Check configuration
  ansible.builtin.debug:
    msg: "Check"
  tags: config

- name: Check logs
  ansible.builtin.debug:
    msg: "Read logs"
  tags: logs
```

With `--tags config`, the `always`-tagged include is entered, then only `Check configuration` is selected. With `--tags logs`, the log-checking task is selected. Use this intentionally: putting `always` on the include means Ansible considers it on every run even when filtering by another tag; you must still control `when` or path parameters if necessary.

### Approach B: Applying One Shared Tag to All Included Tasks

If all child tasks should receive the same tag, use `apply` while also tagging the include itself:

```yaml
- name: Load and select all application configuration tasks
  ansible.builtin.include_tasks:
    file: tasks/app.yml
    apply:
      tags: app
  tags: app
```

Here, outer `tags: app` ensures the include is selected for `--tags app`; `apply.tags: app` adds the `app` label to child tasks. **Adding `apply` while forgetting the tag on the include** can filter out the entire branch before `apply` ever takes effect. Furthermore, if a child task carries `never`, adding `app` to it lets `--tags app` execute it. Account for this side effect when applying `apply` to task sets containing sensitive maintenance tasks.

### Approach C: Prefer Static Imports When Pre-Run Visibility Matters

If you do not need runtime path selection or iteration counts, `import_tasks` usually makes inspection easier:

```yaml
- name: Import fixed configuration steps
  ansible.builtin.import_tasks: tasks/app.yml
  tags: app
```

Child tasks and their tags appear in listing output. Even so, inheriting `app` can still allow a `never`-tagged child task to be selected via `--tags app`. Higher visibility does not replace reviewing tag filtering logic.

## 7. Why Aren't `--list-tasks` and `--list-tags` the Full Picture?

Two helpful playbook pre-inspection options:

```bash
ansible-playbook -i localhost, site.yml --list-tags
ansible-playbook -i localhost, site.yml --list-tasks
ansible-playbook -i localhost, site.yml --tags ops --list-tasks
```

- `--list-tags` displays tags Ansible recognizes at listing time.
- `--list-tasks` displays tasks Ansible can resolve during parsing and filters accordingly; it does not execute tasks.
- For dynamic includes, the lister typically sees only **the include task** (if it passes the filter), without expanding B1/B2 inside `tasks/operations.yml`.
- A tag existing solely on a dynamically included child task may **be absent from `--list-tags`**. Absence from the list does not prove the tag or task does not exist.

This is not a display bug. Dynamically loaded content can depend on `when`, prior task results, inventory variables, Jinja2-constructed filenames, or a loop. At listing time, Ansible does not yet possess the decisions and data of the execution phase.

For example, the pattern below has no fixed child task set for listing commands to expand:

```yaml
- name: Select work by machine type
  ansible.builtin.include_tasks: "tasks/{{ ansible_os_family | lower }}.yml"
  tags: always
```

The filename in the include will only be determined once relevant variables are available at load time. When using variables like `ansible_os_family` in practice, remember to configure fact gathering or supply the variable appropriately; do not assume `tags: always` creates that variable by itself.

**Important operational takeaway:** `--list-tasks` output is a parse-time view of the playbook, not a guarantee listing every task that will appear at runtime. It is especially insufficient on its own for assessing the impact of a playbook using many dynamic includes.

## 8. Safe Verification Workflow Before Changing Multiple Hosts

For playbooks managing real system configurations, combine multiple layers of verification:

1. **Structural check:** use `--syntax-check` to catch parseable syntax/definition errors; it does not guarantee every dynamic include branch is valid for all variable values.
2. **Listing:** run `--list-tags` and `--list-tasks` with the intended `--tags`/`--skip-tags` flags to inspect what is visible statically.
3. **Read dynamic includes:** directly inspect task/role files that an include can load, along with inner labels, `apply`, `when`, and path-building variables; do not infer everything from `--list-tasks` output.
4. **Preview changes:** run `--check --diff` when modules support it. Check mode simulates changes within module capabilities and does not guarantee perfect prediction for every module or runtime logic.
5. **Narrow scope:** test with a staging inventory and an appropriate `--limit`; verify results before expanding to more hosts.

Example commands in a verification workflow:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --tags config --list-tasks
ansible-playbook -i inventory.ini site.yml --tags config --check --diff --limit staging
```

Run `--check --diff` with an understanding of the modules and connection targets; these options do not replace testing in a safe environment or change-approval processes for critical infrastructure.

## 9. Common Reasoning Mistakes

| Misconception | Accurate Interpretation |
| --- | --- |
| "`always` runs under any circumstances." | `--skip-tags`, `when`, or an unselected parent include can still prevent the task from running. |
| "`never` guarantees only `--tags never` runs it." | Another tag on the same task (including inherited tags or tags added via `apply`) can also select it. |
| "`--tags never` finds every `never` task in every file." | It cannot enter a dynamic include if the include itself is filtered out. |
| "Adding `tags: deploy` to `include_tasks` gives child tasks `deploy`." | Dynamic includes do not inherit tags down to child tasks by default; use child task tags or `apply.tags`. |
| "`--list-tasks` doesn't show task B2, so B2 can never run." | Child tasks of dynamic includes are not expanded during listing. |
| "`--list-tags` is the complete list of tags across all files." | Tags residing solely inside dynamically included content may be absent. |
| "`--tags config` guarantees no other tasks run." | `always` tasks can still be selected; include and `--skip-tags` rules also apply. |

## 10. Self-Check Exercise

Consider the following playbook snippet:

```yaml
- name: Load maintenance
  ansible.builtin.include_tasks:
    file: tasks/maintenance.yml
    apply:
      tags: maintenance
  tags: maintenance
```

Suppose `tasks/maintenance.yml` has task `M` tagged `tags: never` and untagged task `N`.

1. With `--tags maintenance`, which tasks can be selected?
2. If you replace `include_tasks` with `import_tasks` and remove `apply`, will `--list-tasks` display M and N?
3. If you keep the dynamic include but remove the outer `tags: maintenance`, is `--tags maintenance` guaranteed to enter the include?

**Answers and explanations:**

1. Both M and N can be selected: `apply` added `maintenance` to them. Even though M carries `never`, it also received the requested `maintenance` tag. Any `when` condition, if present, is still evaluated.
2. Yes. Static imports are expanded during parsing, so child tasks appear in `--list-tasks`; the tag on the import also propagates to child tasks.
3. No. `apply` takes effect only after the include executes. If the include does not have `maintenance` (and has no `always` or other selection reason), filtering can skip it before reading the file.

## Key Takeaways

- **`always`**: selected by default even when filtering by other tags, yet can still be blocked by `--skip-tags`, conditionals, or a skipped parent include.
- **`never`**: skipped by default; `--tags never` **or another tag on the same task** can activate it.
- **Dynamic includes**: tags on the include do not automatically propagate to child tasks; tag inner tasks, use `apply`, or choose a static import if appropriate.
- **Listing limits**: `--list-tasks` and `--list-tags` do not expand `include_tasks`/`include_role` content; inspect the loaded files directly and test using an appropriate workflow.

### References

- [Ansible Community Documentation — Tags](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_tags.html): special tags, tag selection/skipping, and `--list-*` limits.
- [Ansible Community Documentation — Reusing Ansible artifacts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html): comparing static loading and dynamic loading.
- [Ansible Community Documentation — ansible.builtin.include_tasks](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_tasks_module.html): `apply` syntax and include behavior.
