# PropertySet and Selecting Groups of Properties

In Apache Ant, `PropertySet` is a data type used to select a group of existing properties in a build. Instead of passing or displaying each property individually, you can select by name, prefix, regular expression, or built-in property group, and then use the resulting set in tasks that support `propertyset`.

PropertySet is useful when a build file has many configurations, yet each step needs only a subset of them. For example, a parent build can pass the `app.*` property group to a child build, or the `<echoproperties>` task can print only properties related to build configuration to assist diagnostics.

## 1. What is PropertySet?

Ant properties store configuration values such as application name, output directory, version, build flags, or tool paths. As the number of properties grows, selecting the right values to use becomes important.

`<propertyset>` describes a set of properties selected from existing properties. It is not a task that executes work, nor does it create new properties on its own. PropertySet provides a way to group and filter property names so the receiving task decides how to use that set.

For example, suppose the build has the properties:

```xml
<property name="app.name" value="inventory"/>
<property name="app.version" value="2.4.0"/>
<property name="build.dir" value="build"/>
<property name="build.profile" value="release"/>
<property name="database.url" value="jdbc:example://localhost/app"/>
```

You can create a PropertySet that selects only the `app.*` group:

```xml
<propertyset id="application.properties">
    <propertyref prefix="app."/>
</propertyset>
```

The `application.properties` set selects `app.name` and `app.version`. The properties `build.dir`, `build.profile`, and `database.url` do not belong to this set.

## 2. Declaring PropertySet and PropertyRef

A PropertySet is declared using the `<propertyset>` element. The `<propertyref>` elements inside describe property-selection conditions.

Basic structure:

```xml
<propertyset id="my.properties">
    <propertyref name="app.version"/>
    <propertyref prefix="build."/>
</propertyset>
```

In this example, the set selects the property with the exact name `app.version` and all properties whose names start with `build.`.

`<propertyref>` elements within the same PropertySet are combined to form the resulting set. A property matching multiple conditions still remains a single property in the set and does not produce duplicates.

### 2.1. Selecting a single property with `name`

The `name` attribute selects a property with an exact name:

```xml
<propertyset id="release.version">
    <propertyref name="app.version"/>
</propertyset>
```

The set above selects only the `app.version` property if that property already exists. If the name does not exist, no property is selected by this condition.

Selecting by name is appropriate when a task only needs a few specific properties and you want the list explicitly controlled.

### 2.2. Selecting by prefix with `prefix`

The `prefix` attribute selects properties whose names begin with the specified prefix:

```xml
<propertyset id="database.properties">
    <propertyref prefix="database."/>
</propertyset>
```

If the build has `database.url`, `database.user`, and `database.timeout`, all three properties are selected. The `app.name` property does not match the `database.` prefix.

Prefixes should include a trailing dot when property names are organized in namespaces such as `database.url`, `database.user`. Using `database.` avoids accidentally selecting names that merely start with `database` yet belong to another group, such as `databaseBackup.dir`.

### 2.3. Selecting by regular expression with `regex`

The `regex` attribute selects property names matching a regular expression:

```xml
<propertyset id="version.properties">
    <propertyref regex="^app\..*version$"/>
</propertyset>
```

The expression above selects names starting with `app.`, followed by any sequence of characters, and ending with `version`, such as `app.version` or `app.client.version`.

`regex` is suitable when selection rules are more complex than a simple prefix. The regular expression must follow the syntax Ant uses for matching property names. In XML, attribute quotes must still be preserved properly; the `\` character in the example is part of the regular expression.

Do not use overly broad regexes if the set will be passed to a child build or written to logs. An expression like `.*` could select almost every property and expose unrelated configurations.

### 2.4. Selecting built-in groups with `builtin`

`propertyref` also supports the `builtin` attribute to select one of Ant's built-in property groups. Common groups include:

| `builtin` value | Property group selected |
|---|---|
| `all` | All existing properties |
| `system` | Java system properties |
| `commandline` | Properties passed via the command line |
| `env` | Properties imported from environment variables |

Example:

```xml
<propertyset id="system.properties">
    <propertyref builtin="system"/>
</propertyset>
```

If the build previously imported environment variables using:

```xml
<property environment="env"/>
```

then the environment group can be selected using:

```xml
<propertyset id="environment.properties">
    <propertyref builtin="env"/>
</propertyset>
```

Built-in groups avoid writing many selection conditions. However, `all`, `system`, or `env` may contain many unnecessary values. Choose the smallest scope that satisfies the task's goal.

## 3. Combining multiple selection conditions

A PropertySet can contain multiple `propertyref` elements. This allows selecting several individual properties while simultaneously selecting groups by prefix or regex.

Example:

```xml
<propertyset id="build.configuration">
    <propertyref name="app.version"/>
    <propertyref prefix="build."/>
    <propertyref regex="^feature\..*"/>
</propertyset>
```

The set above includes:

- The property with exact name `app.version`.
- All properties whose names start with `build.`.
- All properties whose names start with `feature.`.

Conditions are combined by union: a property is selected if it matches at least one `propertyref`. This is a way to build an allowlist across multiple configuration groups.

### 3.1. Negating with `negate`

The `negate="true"` attribute inverts the selection result: the PropertySet contains the properties not selected by the declared conditions.

Example:

```xml
<propertyset id="properties-except-debug" negate="true">
    <propertyref prefix="debug."/>
</propertyset>
```

This set selects properties that do not belong to the `debug.` group. `negate` is useful when excluding one group from a larger set.

Be careful when using negation to pass properties to child builds or print logs. When the project adds a new property, that property may automatically fall into the negated set even before being reviewed. For sensitive data or communication between builds, an explicit allowlist is usually safer and easier to control.

### 3.2. Combining nested PropertySets

A PropertySet can reference or nest another set to reuse selection rules:

```xml
<propertyset id="application.properties">
    <propertyref prefix="app."/>
</propertyset>

<propertyset id="release.properties">
    <propertyset refid="application.properties"/>
    <propertyref prefix="release."/>
</propertyset>
```

`release.properties` combines the properties in `application.properties` with those having the `release.` prefix. When the application group's selection rules change, the referenced set can be reused in other places.

The `refid` attribute references a data type previously declared with `id`. Ensure the ID exists and belongs to the right type before referencing it. Do not declare nested sets with circular references because such a structure cannot produce a useful selection.

## 4. Using PropertySet with Ant tasks

PropertySet only takes effect in places where a task supports this data type. Two common examples are `<echoproperties>` to display a group of properties and the `<ant>` task to pass a group of properties to a child build.

### 4.1. Displaying a group of properties with `echoproperties`

The `<echoproperties>` task can accept a nested `<propertyset>`. Example:

```xml
<project name="propertyset-demo" default="show-app-properties">

    <property name="app.name" value="inventory"/>
    <property name="app.version" value="2.4.0"/>
    <property name="build.dir" value="build"/>
    <property name="build.profile" value="release"/>

    <propertyset id="application.properties">
        <propertyref prefix="app."/>
    </propertyset>

    <target name="show-app-properties">
        <echoproperties>
            <propertyset refid="application.properties"/>
        </echoproperties>
    </target>

</project>
```

When run:

```bash
ant show-app-properties
```

Ant displays only the properties belonging to the `app.` group via the declared PropertySet. The `build.dir` and `build.profile` properties are not selected by this set.

`echoproperties` is useful when diagnosing configuration, though output may still contain internal information. Avoid including passwords, tokens, or sensitive connection details in the printed group.

### 4.2. Passing properties to a child build with the `ant` task

When one build file invokes another using the `<ant>` task, a nested `<propertyset>` allows choosing which properties are transferred to the child project.

Parent build example:

```xml
<project name="parent-build" default="run-child" basedir=".">

    <property name="app.name" value="inventory"/>
    <property name="app.version" value="2.4.0"/>
    <property name="build.dir" value="build"/>
    <property name="internal.debug" value="true"/>

    <propertyset id="child.application.properties">
        <propertyref prefix="app."/>
    </propertyset>

    <target name="run-child">
        <ant antfile="child-build.xml" target="show-config"
             inheritAll="false">
            <propertyset refid="child.application.properties"/>
        </ant>
    </target>

</project>
```

Child build `child-build.xml`:

```xml
<project name="child-build" default="show-config">
    <target name="show-config">
        <echo message="Application: ${app.name}"/>
        <echo message="Version: ${app.version}"/>
    </target>
</project>
```

The parent build selects `app.name` and `app.version` and passes them to the child build. `build.dir` and `internal.debug` are not selected by the PropertySet. The `inheritAll="false"` attribute restricts automatic inheritance of all regular properties from the parent project; properties explicitly passed via nested `propertyset` are still provided to the child project. User properties follow the Ant task's own inheritance rules.

This example demonstrates the benefit of PropertySet: the child build receives the exact group of configuration it needs without depending on every internal property of the parent build.

### 4.3. Not every task accepts PropertySet

PropertySet is a data type, not syntax that can be placed arbitrarily inside any Ant element. A task must advertise support for nested `propertyset` for that structure to be valid.

For example, the `<exec>` task typically accepts `<env>` elements to set variables for the child process; you cannot assume a `<propertyset>` can be placed directly inside `<exec>`. Read the specific task's documentation before adding nested elements.

## 5. Renaming properties with a mapper

In some scenarios, a child build needs the same values under a different naming namespace. PropertySet supports a nested mapper to map selected property names.

For example, changing the `legacy.` prefix to `app.`:

```xml
<propertyset id="mapped.application.properties">
    <propertyref prefix="legacy."/>
    <mapper type="glob" from="legacy.*" to="app.*"/>
</propertyset>
```

If there is a property `legacy.name=inventory`, the mapper produces the target name `app.name` for the mapped property. The value is preserved, while the property name is transformed according to the mapper rule.

Mappers are useful when integrating legacy build files with a new naming convention or when a child build expects a different namespace. Choose a mapper suited to the actual naming pattern and avoid unintentionally mapping multiple properties to the same target name.

## 6. Evaluation timing of PropertySet

PropertySet has a `dynamic` attribute to control when the set is evaluated. By default `dynamic="true"`, meaning selection conditions are evaluated when the set is used. If `dynamic="false"` is set, the set is evaluated when it is created.

Example:

```xml
<propertyset id="dynamic.properties" dynamic="true">
    <propertyref prefix="app."/>
</propertyset>

<propertyset id="snapshot.properties" dynamic="false">
    <propertyset prefix="app."/>
</propertyset>
```

With a dynamic set, matching properties added after the declaration time can still be selected when the set is used. With a non-dynamic set, the selection result is fixed at the time the set is created.

Choose according to how properties are established in the build:

- Use the default `dynamic="true"` when properties may be declared after the PropertySet yet before the task uses it.
- Use `dynamic="false"` when you want to freeze the selected group of names right at declaration time.

`dynamic` controls when selection is evaluated; it does not make Ant properties mutable, nor does it allow overwriting values of already-set properties.

## 7. Distinguishing PropertySet from other property mechanisms

Ant has several mechanisms related to properties, yet each solves a different task:

| Mechanism | Purpose | Example |
|---|---|---|
| `<property>` | Declares or loads property values | `<property name="app.version" value="2.4.0"/>` |
| `<property environment="env"/>` | Imports environment variables as properties with a prefix | `${env.JAVA_HOME}` |
| `<propertyset>` | Selects a group of existing properties | `<propertyref prefix="app."/>` |
| `<propertyfile>` | Reads/writes properties-formatted data in a file according to task functionality | Updating a version configuration file |
| `<filterset>` | Declares token filters when copying or processing files with supporting tasks | Replacing `@VERSION@` in resources |

PropertySet does not replace `<property>`: it is not a value-declaration mechanism. Nor is it the same as `filterset`, because filterset replaces tokens in file contents while PropertySet selects properties to pass or use.

## 8. Selecting PropertySets safely and maintainably

When selecting properties, start from the needs of the receiving task:

- If the task only needs a few known values, use `name` for explicit selection.
- If properties are organized by namespace, use `prefix`.
- If naming rules have complex structure, use `regex` and keep the expression readable.
- If a built-in group is genuinely needed, consider `builtin` and inspect the scope of selected properties.
- If exclusion is needed, use `negate` with clear awareness of properties that may be added in the future.
- If renaming to another namespace is needed, use a mapper and verify target names.

For sensitive configuration, prefer an allowlist with specific names or prefixes. Do not pass all properties merely because the child build does not currently use them all; new properties added to the parent build in the future could be inadvertently passed along.

If PropertySet is used for logging, select only properties allowed to be displayed. A group prefixed with `database.` or `deploy.` might contain credentials depending on project naming conventions; a prefix name does not guarantee the values inside are non-sensitive.

## 9. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| PropertySet does not select the desired property | Name, prefix, or regex does not match the actual property name | Verify exact property names and matching rules |
| Empty set | Properties have not been declared or loaded when the set is evaluated | Check declaration order and the `dynamic` attribute |
| `refid` not recognized | ID has not been declared or misspelled reference name | Declare the PropertySet with `id` before using it and check spelling |
| Nested `propertyset` not supported | Receiving task does not support this data type or it is placed in the wrong location | Check task documentation and place nested elements only where supported |
| Regex selects too many properties | Expression pattern is too broad | Restrict the expression by namespace and required suffix |
| Child build receives unexpected properties | Using `builtin="all"`, `negate`, or an overly broad prefix | Switch to an allowlist, review `inheritAll` and property-passing scope |
| Property value does not change despite redeclaration | Ant properties follow the first-definition-wins rule | Check property sources and setup order; do not treat PropertySet as an override mechanism |
| Log accidentally contains secret information | PropertySet selected sensitive properties and was passed to `echoproperties` | Narrow the set, exclude secrets, and do not print the entire environment |

## 10. Combined example: selectively passing configuration to a child build

The following example illustrates organizing properties by namespace, selecting the needed group, and passing them to a child build:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="parent" default="invoke-child" basedir=".">

    <property name="app.name" value="inventory"/>
    <property name="app.version" value="2.4.0"/>
    <property name="build.profile" value="release"/>
    <property name="build.output" value="build/dist"/>
    <property name="internal.debug" value="false"/>

    <propertyset id="application.config">
        <propertyref prefix="app."/>
        <propertyref name="build.profile"/>
    </propertyset>

    <target name="invoke-child">
        <ant antfile="child-build.xml" target="show-config"
             inheritAll="false">
            <propertyset refid="application.config"/>
        </ant>
    </target>

</project>
```

Child build:

```xml
<project name="child" default="show-config">
    <target name="show-config">
        <echo message="Application: ${app.name}"/>
        <echo message="Version: ${app.version}"/>
        <echo message="Profile: ${build.profile}"/>
    </target>
</project>
```

The `application.config` PropertySet selects two properties under `app.` and the `build.profile` property. It does not select `build.output` or `internal.debug`. The `<ant>` task passes the exact selected set to the child build. The child build can use the transferred properties without needing to know what other internal properties the parent build declared.

To test, place both build files side by side in a directory, then run:

```bash
ant invoke-child
```

Ant runs the `invoke-child` target, invokes the child build, and prints the three configuration values. If you rename properties in the parent or child build, update the selection rules and corresponding references.

## 11. Checklist for using PropertySet

- [ ] Required properties are declared or loaded before PropertySet is used.
- [ ] The appropriate method (`name`, `prefix`, `regex`, or `builtin`) has been chosen.
- [ ] Selection conditions within the same set accurately reflect the required property group.
- [ ] `negate` and future properties that may be introduced have been considered.
- [ ] Nested PropertySets and `refid` reference valid IDs.
- [ ] Nested PropertySet is used only in tasks that support this data type.
- [ ] `dynamic` is configured appropriately for when properties are established.
- [ ] If using a mapper, target names have been checked to avoid unintended collisions.
- [ ] When invoking a child build, which properties to pass and property inheritance behavior are clearly defined.
- [ ] Secrets or sensitive configurations are not printed to logs or transferred unnecessarily.

PropertySet helps Ant build files manage configuration groups intentionally. By organizing properties by namespace, selecting them with `propertyref`, and using the set in appropriate tasks, you can reduce redundant configuration passing, reuse selection rules, and maintain clear boundaries between builds.
