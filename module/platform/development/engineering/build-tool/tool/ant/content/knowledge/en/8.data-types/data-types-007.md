# `XMLCatalog` and Local XML Resource Resolution in Apache Ant

When an XML document references a DTD, external entity, stylesheet, or another XML resource via a URI, the parser must locate and read that resource. If the URI points to an external server, every build may require network access. This makes the build dependent on Internet connectivity, server availability, and remote resource contents. In CI environments or when offline builds are needed, such dependencies easily cause unpredictable failures.

Apache Ant provides the `XMLCatalog` data type to declare how XML identifiers and URIs are resolved. Rather than letting the parser fetch resources from external addresses, a catalog can map a public ID or system ID to a copy stored inside the project. Tasks that support XMLCatalog, such as `xmlvalidate` and `xslt`, can use this configuration when processing documents.

`XMLCatalog` is a data type/resolver embedded inside supporting tasks. It is not a target and does not automatically alter how every parser in every Ant task loads XML resources.

## 1. Problems when XML references remote resources

An XML document may declare an external DTD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE inventory PUBLIC
    "-//ACME//DTD Inventory 1.0//EN"
    "https://schemas.example.invalid/dtd/inventory.dtd">
<inventory>
    <item id="A-100">Notebook</item>
</inventory>
```

In the declaration above:

- The Public ID is `-//ACME//DTD Inventory 1.0//EN`; this is a logical identifier that a catalog can use to locate the matching DTD copy.
- The System ID is the URI `https://schemas.example.invalid/dtd/inventory.dtd`; the parser may use this URI to access the resource if no resolver provides a substitute.
- The XML document relies on the DTD content to validate structure and conformance rules.

If the build machine lacks network access, the server goes down temporarily, or the resource changes, the XML validation step may fail or yield different results across runs. If the DTD is stored alongside the source code, XMLCatalog can map the public ID to a local file so the build uses the version managed in the repository.

## 2. Role of `XMLCatalog`

XMLCatalog acts like a lookup table. When the parser requests an XML resource, the resolver checks the provided identifier information, looks up a matching entry in the catalog, and returns the mapped resource.

```mermaid
flowchart TD
    A["Ant task processes XML document"] --> B["Parser requests DTD or entity"]
    B --> C["XMLCatalog looks up identifier"]
    C --> D{"Matching entry found?"}
    D -->|Yes| E["Read mapped local resource"]
    D -->|No| F["Resolver/task proceeds per fallback policy"]
    E --> G["Continue parsing or validating"]
    F --> G
```

XMLCatalog helps to:

- Keep shared DTDs and entities inside the repository or a managed resource directory.
- Avoid re-downloading mapped resources on every build.
- Ensure local and CI environments use the exact same copy of XML resources.
- Decouple a resource's public identifier from its actual storage location.
- Centralize resolver configuration so multiple tasks can share it.

A catalog is a mapping mechanism. Whether a URI not found in the catalog is rejected or continues to be handled by the resolver/parser using the original URI depends on the task and parser configuration. Therefore, do not treat declaring an XMLCatalog as proof that all network access has been disabled.

## 3. Declaring direct mappings with `dtd` and `entity`

The simplest approach is declaring mappings directly in the buildfile. XMLCatalog supports elements such as `dtd` and `entity`, where `publicId` identifies the resource to map and `location` points to the local resource copy.

```xml
<xmlcatalog id="local.xml.catalog">
    <dtd
        publicId="-//ACME//DTD Inventory 1.0//EN"
        location="${basedir}/config/dtd/inventory.dtd"/>

    <entity
        publicId="-//ACME//ENTITIES Inventory Units 1.0//EN"
        location="${basedir}/config/entities/units.ent"/>
</xmlcatalog>
```

In this example:

- `id="local.xml.catalog"` assigns a reference name to the XMLCatalog configuration.
- `<dtd>` maps the DTD's public ID to `config/dtd/inventory.dtd`.
- `<entity>` maps the external entity's public ID to `config/entities/units.ent`.
- `${basedir}` anchors paths to the Ant project's root directory, avoiding dependence on the current working directory where the user opened the terminal.

Public ID values must match the identifier declared by the XML document or DTD. If off by even one character, the resolver may fail to find the intended mapping.

For example, a DTD may declare an external entity as follows:

```dtd
<!ELEMENT inventory (item+)>
<!ELEMENT item (#PCDATA)>
<!ATTLIST item id CDATA #REQUIRED>
<!ENTITY units PUBLIC
    "-//ACME//ENTITIES Inventory Units 1.0//EN"
    "https://schemas.example.invalid/entities/units.ent">
```

The locally stored `units.ent` file may contain:

```xml
<!ENTITY unitName "pieces">
```

When the document uses the declared entity, the resolver can retrieve the content from the local file according to the public ID mapping.

## 4. Using XMLCatalog in the `xmlvalidate` task

`xmlvalidate` is an Ant task used to validate XML documents. You can declare an XMLCatalog directly inside the task or reference an XMLCatalog assigned an `id` at the project level.

```xml
<project name="inventory-xml" default="validate" basedir=".">

    <property name="config.dir" location="config"/>
    <property name="src.dir" location="src"/>

    <xmlcatalog id="local.xml.catalog">
        <dtd
            publicId="-//ACME//DTD Inventory 1.0//EN"
            location="${config.dir}/dtd/inventory.dtd"/>
    </xmlcatalog>

    <target name="validate"
            description="Validate inventory document with local DTD">
        <xmlvalidate file="${src.dir}/inventory.xml">
            <xmlcatalog refid="local.xml.catalog"/>
        </xmlvalidate>
    </target>

</project>
```

When run:

```bash
ant validate
```

Ant invokes `xmlvalidate`; the task passes the referenced XMLCatalog to the XML resolution mechanism. When the parser requests the DTD with the matching public ID, the catalog returns `config/dtd/inventory.dtd` from the project. As a result, validation can use the locally stored DTD copy rather than relying on the server hosting the DTD.

Here, `id` and `refid` solely serve to reuse the XMLCatalog object. `id` names the configuration; `refid` retrieves that configuration inside the task. It is neither a `${...}` property nor a target name.

## 5. Using an external OASIS catalog outside the buildfile

When multiple documents or multiple projects share the same set of resolution rules, writing each mapping inside the buildfile can cause duplication. You can store mappings in an OASIS-format XML Catalog and add the catalog file to `catalogpath`.

Example directory structure:

```text
project/
├── build.xml
├── config/
│   ├── catalog/
│   │   └── xml-catalog.xml
│   ├── dtd/
│   │   └── inventory.dtd
│   └── xsd/
│       └── inventory.xsd
└── src/
    └── inventory.xml
```

The contents of `config/catalog/xml-catalog.xml` can look like this:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog">
    <public
        publicId="-//ACME//DTD Inventory 1.0//EN"
        uri="../dtd/inventory.dtd"/>
    <system
        systemId="https://schemas.example.invalid/dtd/inventory.dtd"
        uri="../dtd/inventory.dtd"/>
    <uri
        name="https://schemas.example.invalid/xsd/inventory.xsd"
        uri="../xsd/inventory.xsd"/>
</catalog>
```

Entry types in an OASIS catalog have different meanings:

| Entry | Input identifier | Target URI |
|---|---|---|
| `public` | Public ID | `uri` pointing to local resource |
| `system` | System ID | `uri` pointing to local resource |
| `uri` | Requested URI | Replacement `uri` for the resolver to use |

Relative paths in the catalog file are interpreted according to XML Catalog rules, relative to the catalog file's location. This allows moving the catalog together with the resource directory as long as the relative structure is preserved.

The buildfile loads the catalog as follows:

```xml
<project name="inventory-xml" default="validate" basedir=".">
    <property name="config.dir" location="config"/>
    <property name="src.dir" location="src"/>

    <xmlcatalog id="shared.catalog">
        <catalogpath>
            <pathelement location="${config.dir}/catalog/xml-catalog.xml"/>
        </catalogpath>
    </xmlcatalog>

    <target name="validate"
            description="Validate XML with OASIS catalog">
        <xmlvalidate file="${src.dir}/inventory.xml">
            <xmlcatalog refid="shared.catalog"/>
        </xmlvalidate>
    </target>
</project>
```

`catalogpath` is a path containing the catalog files that XMLCatalog should consult. It is not the path to the directory containing DTDs; the catalog file itself describes the relationship between identifiers and target resources.

When using an OASIS catalog, ensure a compatible Ant version and XML Catalog Resolver library are available in the Ant runtime environment. Having a catalog file in the repository is not enough if the resolver cannot read that format.

## 6. Sharing XMLCatalog across multiple tasks

When multiple tasks need the same set of mappings, declare the XMLCatalog once with `id` and reference it with `refid`. For example, a build can validate XML first and then use XSLT to transform the document using the same catalog:

```xml
<xmlcatalog id="project.xml.catalog">
    <dtd
        publicId="-//ACME//DTD Inventory 1.0//EN"
        location="${basedir}/config/dtd/inventory.dtd"/>
    <entity
        publicId="-//ACME//ENTITIES Inventory Units 1.0//EN"
        location="${basedir}/config/entities/units.ent"/>
</xmlcatalog>

<target name="validate">
    <xmlvalidate file="src/inventory.xml">
        <xmlcatalog refid="project.xml.catalog"/>
    </xmlvalidate>
</target>

<target name="transform" depends="validate">
    <xslt in="src/inventory.xml"
          out="build/inventory.html"
          style="src/xsl/inventory.xsl">
        <xmlcatalog refid="project.xml.catalog"/>
    </xslt>
</target>
```

This example illustrates sharing the same resolver configuration across tasks that support nested XMLCatalog. The `xslt` task may also need to resolve resources referenced from stylesheets, such as imports/includes or URIs requested by the XSLT processor. Which specific URI types are passed through the resolver depends on the task and the XML/XSLT processor in use.

Not every Ant task supports nested `xmlcatalog`. Before adding this element to another task, check that task's documentation. If a task does not accept XMLCatalog, declaring a reference at the project level will not automatically make that task use the catalog.

## 7. Scope and how paths are resolved

There are three kinds of paths/identifiers to distinguish:

1. **Public ID:** a public identifier in XML/DTD declarations, typically a string identifying a standard or a DTD.
2. **System ID/URI:** an address that the parser can use to locate the resource, typically a URL or path.
3. **Location in the mapping:** the resource location returned by XMLCatalog, typically a file in the repository or a controlled URL.

For example, the public ID can remain stable across environments, while the local location varies by checkout directory. Using a property like `${basedir}` helps the buildfile compute locations based on the project rather than hardcoding a personal machine path.

For direct `dtd`/`entity` mappings, specify `location` explicitly. For OASIS catalogs, keep relative URIs next to the catalog file and maintain a stable directory layout. If a mapping does not match, check in sequence: the public ID, the system ID, the target file path, and whether the task actually accepts XMLCatalog.

XMLCatalog belongs to the configuration of the running Ant task/project. It does not install DTDs into a system-wide parser, nor does it automatically apply to a standalone Java program launched outside supporting tasks.

## 8. A catalog does not equal disabling network access

This is an important operational point. XMLCatalog provides an alternative way to locate resources. If the catalog has no matching entry, a resolver may pass control back to the parser or task. The parser may then attempt to use the original system ID/URI, depending on configuration.

Therefore:

- Do not assume that merely having an XMLCatalog blocks all HTTP/HTTPS requests.
- If offline builds are required, inspect the XML resources that inputs actually reference and verify that the build runs while disconnected from the network.
- If external access must be disallowed, configure the parser/task according to the corresponding security policy and test fallback behavior; the catalog is only one part of the solution.
- Do not use a loosely configured parser to process untrusted XML. External entities and DTDs can create risks of local file disclosure, network access, or excessive resource consumption.
- Map only to controlled resources with clear provenance and intentional updates.

Allowing DTD processing is a functional requirement for some XML systems. Balance that requirement against input-handling policies; do not enable external entity processing by default for untrusted documents.

## 9. Common errors and how to handle them

| Symptom | Possible cause | Verification and resolution |
|---|---|---|
| Parser still tries to access an external URL | Public ID mismatch, missing mapping, or task does not use catalog | Compare the public ID in XML with `publicId`; confirm nested `xmlcatalog` is inside a supporting task |
| Local DTD/entity reported not found | Wrong `location`, file does not exist, or relative path resolved from an unexpected directory | Use `${basedir}` for direct mappings; verify the target file in the checkout |
| OASIS catalog is not loaded | `catalogpath` points to the wrong file or resolver library is unavailable in the Ant runtime | Check the catalog file, namespace/format, and the Ant environment's XML Catalog Resolver library |
| One task uses the catalog while another still fetches remotely | Catalog was attached to only one task; the other task lacks nested XMLCatalog | Add the configuration to each supporting task or check that task's resolver capabilities |
| Mapping exists but is not selected | XML identifier uses a system ID while only a public ID mapping is declared, or vice versa | Inspect the exact identifier type; use an OASIS `system` entry when mapping a system ID |
| Local build succeeds while CI fails | Local resource was not committed or path depends on developer machine | Place required resources in a shared location and use project-relative paths |
| Offline build still fails | Some URI is unmapped by the catalog or the parser falls back externally | List referenced resources; complete the catalog and external-access blocking policy |

When debugging, start from the XML document being processed. Look for `DOCTYPE`, external entity declarations, `schemaLocation`, stylesheet `import`/`include`, and related URIs. Next, determine which task is parsing the document and whether that task actually accepts XMLCatalog.

## 10. Rules for organizing catalogs in a project

- Store DTDs, entities, and OASIS catalogs in a resource directory managed alongside source code if the project needs them to build.
- Name XMLCatalogs by scope, such as `inventory.catalog` or `project.xml.catalog`.
- Consolidate shared mappings into one reference; avoid declaring the same public ID with different locations across multiple tasks.
- Use stable public IDs so XML documents do not depend on checkout paths on individual machines.
- Use `${basedir}` or declared directory properties so direct mappings work across environments.
- Maintain the relative directory structure if using an OASIS catalog with relative URIs.
- Attach catalogs only to tasks that need XML resolution; do not assume catalogs are global configuration.
- Document the source versions of DTDs/XSDs and their update procedure to prevent silent changes.
- Test the build in a network-isolated environment if independence from external services is a requirement.

## 11. Self-check exercises

**Exercise 1.** An XML document declares public ID `-//ACME//DTD Inventory 1.0//EN`. To make the parser use `config/dtd/inventory.dtd`, what element needs to be declared?

**Answer:**

```xml
<xmlcatalog>
    <dtd
        publicId="-//ACME//DTD Inventory 1.0//EN"
        location="${basedir}/config/dtd/inventory.dtd"/>
</xmlcatalog>
```

**Exercise 2.** Why should you assign an `id` to an XMLCatalog and use `refid` across multiple tasks?

**Answer:** So tasks can share a single mapping definition, avoiding discrepancies between validate and transform configurations. `id` names the XMLCatalog object; `refid` references that object again in a supported nested element.

**Exercise 3.** Does `catalogpath` point to the directory containing DTD files or to catalog files?

**Answer:** `catalogpath` is a path containing OASIS catalog files. The catalog file itself maps public IDs/system IDs/URIs to DTD, XSD, or other resource files.

**Exercise 4.** If XMLCatalog does not find a mapping, is the parser guaranteed to refuse accessing the original URL?

**Answer:** No. The resolver/task may allow the parser to continue processing the original system ID/URI. You must configure and test the fallback policy if you want to guarantee no network access occurs.

**Exercise 5.** Does XMLCatalog automatically apply to every Ant task?

**Answer:** No. Only tasks that support XMLCatalog accept and use this nested element. You must check each task's documentation.

## Conclusion

XMLCatalog allows Ant to resolve XML identifiers through locally managed resources. Direct `dtd` and `entity` mappings fit small configurations; OASIS catalogs combined with `catalogpath` fit when multiple documents or projects need to share a mapping set. Attaching a catalog to supporting tasks with `id`/`refid` enables configuration reuse. To make builds genuinely stable and secure, control both the mapped resources and the behavior when no mapping is found.
