# Selecting Execution Scope with `--tags` or `--skip-tags`

In an Ansible playbook reused across multiple environments, not every run needs to install packages, update configurations, deploy applications, and verify services. A **tag** is a label attached to a task or group of tasks so operators can choose which part of the work to run. The two **`ansible-playbook`** options **`--tags`** and **`--skip-tags`** let you include or exclude those parts without copying, deleting, or temporarily commenting out tasks.

This lesson belongs to the **Reusable Content** chapter of the Ansible infrastructure configuration management track. The goal is to organize the same playbook or role into parts that can be safely re-invoked across multiple hosts, integrating with inventories, variables, modules, pre-change checks, and consistent operational practices.

## 1. Tags Change *Which Tasks Run*, Not Task Order

Each task can carry one or more labels:

~~~yaml
- name: Install operational packages
  ansible.builtin.package:
    name: curl
    state: present
  tags:
    - packages
    - baseline
~~~

In this example, the task has both the **packages** and **baseline** tags. You can select the task with either label. When a task carries multiple tags, selection matches *at least one tag*; exclusion via **`--skip-tags`** takes effect if *any skipped tag matches*.

- **Without `--tags`**: runs regular tasks, except tasks with the special **`never`** tag (see Section 4) and tasks excluded by **`--skip-tags`**.
- **`--tags tag_name`**: selects only tasks matching the requested tag name; **`always`** tasks are an important exception.
- **`--tags tag_a,tag_b`**: selects the union of both tag groups, without requiring a task to have both.
- **`--skip-tags tag_name`**: removes tasks carrying that tag from the execution set.
- **Combining both**: selects via **`--tags`**, then excludes via **`--skip-tags`**; exclusion takes precedence even when a task also carries a selected tag.

Tags do **not** replace **`when`** conditionals, host scope in **`hosts`**/**`--limit`**, access permissions, **check mode** evaluation, or task order in the playbook. A selected task still runs only on hosts belonging to the play and only when all applicable conditions allow it.

## 2. Practice with a Playbook That Runs on `localhost`

Create the following **`demo-tags.yml`** file. The tasks only print messages using **`ansible.builtin.debug`**, allowing you to observe tag filtering before applying it to real infrastructure.

~~~yaml
---
- name: Demonstrate tag filtering
  hosts: all
  gather_facts: false

  tasks:
    - name: A - Install packages
      ansible.builtin.debug:
        msg: "packages"
      tags: [packages, baseline]

    - name: B - Update configuration
      ansible.builtin.debug:
        msg: "config"
      tags: [config, baseline]

    - name: C - Deploy application
      ansible.builtin.debug:
        msg: "deploy"
      tags: [deploy]

    - name: D - Post-deployment checks
      ansible.builtin.debug:
        msg: "verify"
      tags: [verify]

    - name: E - Mandatory check
      ansible.builtin.debug:
        msg: "preflight"
      tags: [always]

    - name: F - Manual maintenance operation
      ansible.builtin.debug:
        msg: "manual"
      tags: [never, manual]

    - name: G - Untagged task
      ansible.builtin.debug:
        msg: "untagged"
~~~

Use the inline inventory **`localhost,`** with local connection:

~~~bash
ansible-playbook -i 'localhost,' -c local demo-tags.yml
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags config
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags baseline
ansible-playbook -i 'localhost,' -c local demo-tags.yml --skip-tags deploy
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags baseline --skip-tags config
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags manual
~~~

With the demo playbook above, the task selection results are:

| Invocation | Tasks Executed | Reason |
| --- | --- | --- |
| No tag filter | A, B, C, D, E, G | F carries **`never`**, so it is skipped by default. |
| **`--tags config`** | B, E | B matches **`config`**; E carries **`always`**. |
| **`--tags baseline`** | A, B, E | A and B have **`baseline`**; E carries **`always`**. |
| **`--skip-tags deploy`** | A, B, D, E, G | C is excluded; F remains skipped. |
| **`--tags baseline --skip-tags config`** | A, E | B has both **`baseline`** and **`config`**, but is excluded by **`--skip-tags config`**. |
| **`--tags manual`** | E, F | F is explicitly requested via **`manual`** despite having **`never`**. |

**Key point to understand:** an untagged task, such as G, runs during a normal run but is not automatically selected when filtering with **`--tags config`**. Conversely, **`--skip-tags config`** only excludes tasks carrying **`config`**; all other tasks remain eligible to run.

## 3. Command-Line Syntax and Combinations

When you need to execute several stages, pass multiple tags separated by commas:

~~~bash
ansible-playbook -i inventory.ini site.yml --tags "packages,config"
ansible-playbook -i inventory.ini site.yml --skip-tags "deploy,restart"
ansible-playbook -i inventory.ini site.yml --tags "baseline,verify" --skip-tags "restart"
~~~

Special tag selectors are also available for selection:

| Value | Practical Meaning |
| --- | --- |
| **`--tags all`** | Requests normal tasks for a full run; **`never`** rules still apply. |
| **`--tags tagged`** | Selects tasks that have tags, subject to **`always`** and **`never`** rules. |
| **`--tags untagged`** | Selects tasks with no tags; **`always`** tasks still have special precedence. |
| **`--tags never`** | Explicitly selects tasks carrying the **`never`** tag. |

In operations, use labels with business or phase meaning, such as **`packages`**, **`config`**, **`deploy`**, **`verify`**, **`database`**, and **`web`**. Tag names are case-sensitive; stick to lowercase with underscores for multi-word labels, and document supported tags in operational guides.

## 4. Two Special Tags: `always` and `never`

### `always`: Task Prioritized Even When Filtering Tags

A task with **`tags: always`** typically still runs when operators pass **`--tags web`**, **`--tags deploy`**, or any other tag group. To skip it, explicitly pass **`--skip-tags always`**:

~~~bash
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags config --skip-tags always
~~~

In this example, only task B remains. **`always`** behavior does not override **`when: false`**, unloaded dynamic includes, or plays that do not apply to a host. In plays with **`gather_facts: true`**, the fact-gathering step is also normally treated by Ansible with **`always`** semantics; thus, filtering by tags does not automatically skip fact gathering. If facts are unnecessary, explicitly set **`gather_facts: false`**.

Use **`always`** only for steps that truly belong in nearly every run, such as validating input preconditions. Overusing it causes selective runs to perform unexpected work.

### `never`: Task Must Be Explicitly Selected

A task with **`tags: never`** is skipped in normal runs; it fits operations that operators intentionally invoke, such as controlled service restarts or special maintenance steps:

~~~yaml
- name: Intentionally restart web service
  ansible.builtin.service:
    name: nginx
    state: restarted
  tags:
    - never
    - manual_restart
~~~

To select that task:

~~~bash
ansible-playbook -i inventory.ini site.yml --tags manual_restart
~~~

Selecting **`manual_restart`** only affects the task filter; it does **not** verify that restarting is safe across all hosts. You still need appropriate host limits, health checks, and execution permissions.

## 5. How Are Tags Inherited Across Plays, Blocks, and Roles?

Tags can be placed at the task level or broader levels. Placing a tag on a **play** or **block** causes tasks inside it to inherit the tag. Example:

~~~yaml
- name: Standardize web group
  hosts: web
  become: true
  tags: [web]

  tasks:
    - name: Install nginx
      ansible.builtin.package:
        name: nginx
        state: present
      tags: [packages]

    - name: Configure and start service
      block:
        - name: Enable nginx on boot
          ansible.builtin.service:
            name: nginx
            enabled: true

        - name: Ensure nginx is running
          ansible.builtin.service:
            name: nginx
            state: started
      tags: [service]
~~~

All tasks in the play inherit **`web`**. The package installation task has both **`web`** and **`packages`**; the two service tasks have both **`web`** and **`service`**. Therefore, **`--tags web`** selects every task in the play, while **`--tags service`** selects only the two tasks in the service block. One design note: attaching an overly broad tag across an entire play makes it harder to distinguish smaller phases with that tag.

For roles declared statically under **`roles:`**, tags placed on the role declaration are also passed to the role's tasks:

~~~yaml
- name: Apply baseline
  hosts: servers
  roles:
    - role: common
      tags: [baseline]
~~~

Static import directives such as **`ansible.builtin.import_tasks`** and **`ansible.builtin.import_role`** likewise propagate tags into imported tasks:

~~~yaml
- name: Statically load web tasks
  ansible.builtin.import_tasks: tasks/web.yml
  tags: [web]
~~~

With this structure, **`--tags web`** selects tasks inside **`tasks/web.yml`**. Tags help organize reusable content alongside roles and collections, though roles still need to be designed idempotently with clear dependency declarations.

## 6. Watch Out for Dynamic Includes: `include_tasks` and `include_role`

**`ansible.builtin.include_tasks`** and **`ansible.builtin.include_role`** load content **at runtime**. A tag placed on a dynamic include statement defaults to controlling *the include statement itself* rather than automatically propagating to the inner tasks. This is a common reason why **`--tags web`** appears to load a file yet tasks inside it do not run.

Misleading example:

~~~yaml
- name: Load web verification steps
  ansible.builtin.include_tasks: tasks/verify-web.yml
  tags: [verify]
~~~

If tasks in **`tasks/verify-web.yml`** do not carry the **`verify`** tag, they can be filtered out when running **`--tags verify`**. Fix this by tagging the inner tasks directly, or using the **`apply`** parameter to pass tags to the included content:

~~~yaml
- name: Load and tag web verification steps
  ansible.builtin.include_tasks:
    file: tasks/verify-web.yml
    apply:
      tags: [verify]
  tags: [verify]
~~~

Here, the tag on the include line ensures the loading task is selected, while **`apply.tags`** attaches **`verify`** to the loaded tasks. The same applies to dynamic roles:

~~~yaml
- name: Load web role on demand
  ansible.builtin.include_role:
    name: web
    apply:
      tags: [web]
  tags: [web]
~~~

Another option is tagging the include statement **`always`** while placing granular tags on inner tasks, though you should evaluate this carefully since the include will be processed on more runs. Prefer **`import`** when uniform static tag inheritance is desired; use **`include`** when dynamic conditional or looped loading is genuinely needed, and design tags for both the call and the inner content.

**Preview limitation:** **`--list-tasks`** and **`--list-tags`** cannot always display all tasks/tags inside dynamic includes because that content is determined only at runtime.

## 7. Applying Tags to Multi-Host Operations

Suppose a system uses inventory groups **`web`**, **`app`**, and **`db`**, and playbook **`site.yml`** tags tasks with **`packages`**, **`config`**, **`deploy`**, and **`verify`**. When only configuration updates on the web tier are needed, the workflow can look like this:

~~~bash
# Check playbook syntax
ansible-playbook -i inventory.ini site.yml --syntax-check

# Inspect hosts in scope, then listable tasks and tags
ansible-playbook -i inventory.ini site.yml --limit web --list-hosts
ansible-playbook -i inventory.ini site.yml --tags config --list-tasks
ansible-playbook -i inventory.ini site.yml --list-tags

# Preview changes on a single host, if modules support check/diff
ansible-playbook -i inventory.ini site.yml --limit web-canary --tags config --check --diff

# Execute after verification; expand scope per rollout plan
ansible-playbook -i inventory.ini site.yml --limit web --tags config
~~~

This is an example workflow; **`web-canary`** must exist in your actual inventory. Depending on the environment, SSH parameters, sudo options, Ansible Vault credentials, or playbook input variables may also be required.

Each parameter serves a distinct role:

| Component | Question Addressed |
| --- | --- |
| **`-i inventory.ini`** | Which host inventory and configuration are used? |
| **`--limit web`** | Which hosts is this run narrowed down to? |
| **`--tags config`** | Which task group in the playbook runs? |
| **`--skip-tags deploy`** | Which stage is excluded from the run? |
| **`--check`** | How are changes simulated for modules supporting check mode? |
| **`--diff`** | How are content differences shown for modules supporting diff? |
| **`--list-hosts`**, **`--list-tasks`**, **`--list-tags`** | What static scope can be inspected prior to running? |

**`--check`** does not guarantee full simulation: some modules do not support it, or later tasks depend on changes that have not actually occurred. **`--diff`** likewise displays output only when supported; watch out for sensitive data appearing in diff output. For secrets, use Vault, proper access controls, and **`no_log`** where needed; tags are not a secret-protection mechanism.

## 8. Common Design Mistakes

| Symptom | Typical Cause | Fix |
| --- | --- | --- |
| Running **`--tags config`** fails because a package is not installed | Tags only select tasks; they do not run prerequisite stages | Build the baseline first, enforce prerequisites, or design idempotent standalone tasks/roles. |
| **`--tags web`** skips tasks inside **`include_tasks`** | Tag was only placed on the dynamic include | Tag child tasks or use **`apply.tags`** alongside the tag on the include. |
| **`--tags baseline`** runs tasks meant only for web | Tag was inherited from a play, block, or role | Inspect parent-level tags; scope tags strictly where needed. |
| A selected task is still skipped | Task has an unmet **`when`**, host is limited out, or **`--skip-tags`** applies | Inspect conditions, inventory, inherited tags, and CLI filters. |
| **`--list-tasks`** misses tasks that appear at runtime | Content is loaded dynamically | Check **`include_tasks`/`include_role`** and evaluate dynamic content separately. |
| A task tagged **`never`** runs during a selective run | Operator selected another tag also present on the task | Audit all tags on the task, especially maintenance operations. |
| Running a single tag fails to restart a service as expected | The modifying or notifying task did not run; handlers only run when notified per Ansible rules | Review the **`notify`/`handlers`** flow and test the full workflow safely. |

Organize tags into meaningful stages that can be tested independently. Avoid treating tags as an absolute safety switch: selected parts still require valid inputs, explicit dependencies, and consistent idempotent behavior. If a group of tasks only works after a mandatory sequence of steps, represent that dependency in the playbook/role design or execution workflow.

## 9. Self-Check Exercises

Based on **`demo-tags.yml`** in Section 2, predict and then verify with **`--list-tasks`** or a local run:

1. Which command selects only deployment task C along with **`always`** task E?
2. Which command runs default tasks while skipping the **`config`** section?
3. Why does **`--tags baseline --skip-tags packages`** skip task A even though A has **`baseline`**?
4. If task D is moved into **`tasks/verify.yml`** and loaded via **`include_tasks`**, what must be done so **`--tags verify`** still runs D?
5. To run only untagged task G (aside from **`always`** behavior), which special tag value should you pass?

<details>
<summary>Suggested Answers</summary>

1. Use **`--tags deploy`**; C matches **`deploy`**, and E has **`always`**.
2. Use **`--skip-tags config`**; task B is excluded while other normal tasks remain eligible.
3. **`--skip-tags packages`** excludes A because A carries **`packages`**, regardless of also having **`baseline`**.
4. Tag task D with **`verify`**, or configure **`apply.tags: [verify]`** on the include along with **`tags: [verify]`** on the include statement itself.
5. Use **`--tags untagged`**; special **`always`** rules may still cause E to run.

</details>

## 10. Takeaways for Reusing Playbooks

- **`--tags`** selects stages; **`--skip-tags`** excludes stages. When both apply, skipped tags override selected tags.
- Tags can originate from a task or a parent scope; static **`import`** passes tags down to tasks, while dynamic **`include`** requires explicit handling for both the call and loaded tasks.
- **`always`** and **`never`** are two critical exceptions to verify when running partial playbooks.
- Combine tags with **inventory**, **`--limit`**, **`--list-tasks`**, **`--check`**, and **`--diff`** to narrow scope, preview, and verify changes before impacting multiple hosts.
- Author **idempotent** tasks/roles and manage dependencies explicitly; tags make a single playbook reusable but do not guarantee every subset can run in isolation.
