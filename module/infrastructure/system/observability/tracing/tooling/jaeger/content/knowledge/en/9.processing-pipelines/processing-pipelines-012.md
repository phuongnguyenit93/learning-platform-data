# Evaluating Available Components and Building a Custom Distribution with OCB

Jaeger v2 is built on the OpenTelemetry Collector platform. The Jaeger binary is a pre-selected distribution containing receivers, processors, exporters, connectors, and extensions required for distributed tracing. When deploying, not every system needs every bundled component. Some environments need extra receivers from OpenTelemetry Collector Contrib, resource detection processors, or internal exporters; others want to strip unused components to shrink binary size and attack surface.

OpenTelemetry Collector Builder (`ocb`) lets you build a custom Collector binary from a YAML manifest. With Jaeger v2, OCB can be paired with Jaeger's public packages to build a distribution retaining essential Jaeger capabilities while adding or removing components as needed. This work must start by inventorying components and dependencies for the exact Jaeger version, followed by authoring the manifest, compiling, validating configurations, and verifying traces end-to-end.

## 1. Why Evaluate Components Before Building?

A Collector binary can only instantiate components whose factories were compiled and registered into the program. Finding a sample component configuration online or seeing it in another Collector build does not prove it exists in the running Jaeger binary.

Evaluating components helps answer:

- Which receivers, processors, exporters, connectors, and extensions are already included in the current Jaeger release?
- Which components are actually used by live pipelines?
- Are any components declared in configuration yet inactive or unused?
- Do we need additional components from Collector Contrib or another Go module?
- Which Jaeger-specific components must be retained so storage, query, sampling, and UI continue working?
- Are the Go module versions of added components compatible with the Collector core used by this Jaeger release?

Do not remove a component simply because you do not see it in a single config file. A deployment may use multiple config files, multiple pipelines, or enable components via environment settings. Before pruning, audit all deployment configurations within the scope of your target distribution and all Jaeger roles that must remain intact.

## 2. Component Groups in Jaeger v2

Jaeger v2 uses the standard OpenTelemetry Collector component groups:

| Group | Role | Examples in Jaeger Systems |
|---|---|---|
| Receiver | Ingests telemetry from applications or other systems | OTLP receiver; optional Contrib receivers if needed |
| Processor | Filters, transforms, samples, or batches telemetry | Batch, memory limiter, filter, tail sampling, adaptive sampling |
| Exporter | Sends telemetry to backends or other systems | Jaeger storage exporter, OTLP exporter |
| Connector | Links pipelines and converts/aggregates data across signals | Span metrics connector |
| Extension | Provides shared services outside telemetry paths | Jaeger storage, Jaeger query, health check, remote sampling |
| Provider | Reads configuration from files, environment, or HTTP | File provider, environment provider, and built-in providers |

Jaeger also supplies dedicated components to manage storage, write spans, and serve queries. When crafting a custom distribution, keep the exact Jaeger-specific packages required by your configuration. A binary with only an OTLP receiver and batch processor will not automatically operate as a full Jaeger instance without the storage extension, storage exporter, and query extension.

## 3. Inventorying Available Components in Your Current Jaeger Version

Use the reference manifest for your exact Jaeger release as your inventory baseline. Jaeger v2 documentation publishes component packages under the Jaeger module, covering both Jaeger-specific components and upstream OpenTelemetry components re-exported by Jaeger via public packages. The reference manifest shows which components ship in that release's default distribution.

Inventory workflow:

1. Record the image tag/version or binary version of your deployed Jaeger instance.
2. Open the custom distribution docs for that exact release and review its reference manifest.
3. List components by category: receivers, processors, exporters, connectors, extensions, and providers.
4. Cross-check each component against your environment's real pipelines and Jaeger configs.
5. Tag mandatory, optional, and unused components.
6. Record components to add along with their Go modules and compatible versions.

Startup logs can reveal unrecognized component IDs when a config references a missing component. However, error logs are not a complete inventory method: they only highlight components requested with missing factories or invalid configs. The release reference manifest provides a proper foundation for an inventory.

### Distinguishing Jaeger packages from upstream packages

Jaeger organizes component packages in its repository into two conceptual groups:

- **Jaeger-specific components:** storage extension, query extension, storage exporter, adaptive sampling processor, and other Jaeger-native components.
- **Re-exported upstream components:** receivers, processors, exporters, or extensions from OpenTelemetry Collector core/Contrib integrated by the Jaeger release.

When building outside the Jaeger repository, use the public import paths under `github.com/jaegertracing/jaeger/components/...`. These packages ensure your custom distribution consumes components and dependencies aligned with the Jaeger release rather than mixing mismatched Collector versions manually.

## 4. What Does OCB Do?

OCB reads a YAML manifest describing the target distribution. From that manifest, the builder generates Go code registering component factories, initializes a Go module for the distribution, and invokes the Go toolchain to compile the binary.

```text
builder.yaml
    |
    v
OpenTelemetry Collector Builder (ocb)
    |
    +-- Generate: generates component registration code
    |
    +-- Resolve modules: creates go.mod / go.sum
    |
    +-- Compile: builds binary via Go toolchain
    |
    v
output_path directory
    +-- distribution source code
    +-- go.mod / go.sum
    +-- custom Jaeger binary
```

OCB does not read runtime configurations to infer required components. The build manifest and runtime configuration file are two distinct inputs:

- The OCB manifest defines which components are compiled into the binary.
- The Jaeger runtime config file defines which components are instantiated and wired into active pipelines at runtime.

A component must appear in both places if runtime configuration uses it: listed in the manifest for build, then declared and enabled in the runtime config file.

## 5. Preparing the Build Environment

OCB requires a Go toolchain compatible with the chosen Collector/Jaeger version. Before building, determine:

- The specific Jaeger release serving as your base.
- The Go version supported by that release.
- The OCB version compatible with the OpenTelemetry Collector core used by Jaeger.
- The target OS and architecture, such as Linux amd64 or Linux arm64.
- Additional component packages and their module versions.

OCB can be installed from official release binaries or via the Go toolchain. Installing via `go install` requires picking a builder version confirmed compatible:

```bash
go install go.opentelemetry.io/collector/cmd/builder@v0.123.0
```

Version `v0.123.0` here is solely an example tied to a particular Collector version set. Consult the documentation for your chosen Jaeger release to determine matching OCB and Go versions; never assume `latest` works for an older Jaeger release or reproducible builds.

Verify the builder binary:

```bash
ocb --version
ocb --help
```

The installed binary may be named `builder` or `ocb` depending on packaging. Use the exact executable name in your PATH. Builds should run in CI or build environments with explicitly pinned Go, OCB, and dependency versions.

## 6. OCB Manifest Structure

The manifest has a `dist` section describing the output binary plus top-level component sections. Every component must declare its Go module (`gomod`) and may specify an exact import path (`import`). Jaeger recommends using the same Jaeger module for both Jaeger components and Jaeger-re-exported upstream components.

Example manifest header:

```yaml
dist:
  module: github.com/example/jaeger-custom
  name: jaeger
  description: Custom Jaeger v2 distribution
  output_path: ./build

telemetry:
  gomod: github.com/jaegertracing/jaeger v2.19.0
  import: github.com/jaegertracing/jaeger/components/telemetry
```

Fields under `dist`:

| Field | Meaning |
|---|---|
| `module` | Go module name for the generated distribution |
| `name` | Output binary filename |
| `description` | Distribution description |
| `output_path` | Directory holding generated source code and compiled binary |
| `version` | Custom distribution's own version string if tracked |

`telemetry` selects the Collector's internal telemetry provider. For custom Jaeger distributions, use the matching telemetry package from your Jaeger release to maintain consistent internal logging/metrics.

## 7. Keeping Core Jaeger Components

A custom distribution providing core Jaeger functionality must keep components required by runtime configuration. Example minimal manifest using Jaeger's public packages:

```yaml
dist:
  module: github.com/example/jaeger-custom
  name: jaeger
  description: Custom Jaeger v2 distribution
  output_path: ./build

telemetry:
  gomod: github.com/jaegertracing/jaeger v2.19.0
  import: github.com/jaegertracing/jaeger/components/telemetry

extensions:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/extension/jaegerstorage
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/extension/jaegerquery
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/ext/extension/healthcheckv2extension

receivers:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/ext/receiver/otlpreceiver

exporters:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/exporter/storageexporter

processors:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/ext/processor/batchprocessor
```

This manifest illustrates structure and public Jaeger packages for a specific release. Version `v2.19.0` is not a default recommendation; replace all Jaeger versions with your selected release and consult that exact release's reference manifest. If runtime configuration also needs OTLP/HTTP, remote sampling, adaptive sampling, span metrics, or specific backends, include the corresponding components per that version's reference manifest and documentation.

All Jaeger-specific packages should come from a single Jaeger release. Avoid mixing `jaegerstorage` from one release with `jaegerquery` or `storageexporter` from another.

## 8. Adding Components from OpenTelemetry Collector Contrib

If the default Jaeger distribution lacks a required component, you can add upstream packages from Collector Contrib or third-party modules. Example adding the resource detection processor:

```yaml
processors:
  - gomod: github.com/jaegertracing/jaeger v2.19.0
    import: github.com/jaegertracing/jaeger/components/ext/processor/batchprocessor
  - gomod: github.com/open-telemetry/opentelemetry-collector-contrib/processor/resourcedetectionprocessor v0.123.0
    import: github.com/open-telemetry/opentelemetry-collector-contrib/processor/resourcedetectionprocessor
```

Added components must be compatible with the OpenTelemetry Collector core version used by the Jaeger release. Do not pick a Contrib version simply because it is the newest. Inspect `go.mod` in the Jaeger release to identify the exact core and Contrib versions; major/minor mismatches can cause API errors, dependency conflicts, or build failures.

When adding third-party components:

1. Identify the exact Go module and import path.
2. Verify the component release matches Collector core compatibility.
3. Check license, provenance, and dependency chain of the module.
4. Add the component under the right group in the manifest.
5. Run OCB and inspect module resolution output carefully.
6. Confirm the component is present in the binary by running a runtime config that uses it.

If a module provides multiple identically named components, you may need to specify a distinct `name` to avoid ID collisions. `import` can point to a specific subpackage inside a Go module.

## 9. Versioning and Strict Versioning When Building Jaeger

OCB checks version alignment across the builder, Collector core, and component modules. With Jaeger, public component packages share the main Jaeger module version while internal OpenTelemetry dependencies carry their own versions. Comparing the Jaeger module version directly against upstream Collector module versions can therefore emit warnings that do not reflect an actual incompatibility.

Jaeger's custom distribution docs recommend passing `--skip-strict-versioning` to OCB for this case:

```bash
ocb --config builder.yaml --skip-strict-versioning
```

This flag skips the builder's strict version check; it does not make incompatible dependencies compatible. You must still pull Jaeger packages from a single release and choose Contrib components matching the OpenTelemetry version used by that release. After building, run configuration validation, smoke tests, and end-to-end trace tests.

For reproducible builds, pin:

- Jaeger release and checksum/image digest.
- OCB release.
- Go toolchain version.
- Module versions of third-party components.
- OCB manifest and runtime config files.
- Build flags and target platform.

Never use `latest` in build pipelines requiring reproducibility. When upgrading Jaeger, review the reference manifest and dependency graph before bumping OCB or Contrib components.

## 10. Building the Custom Binary

Once `builder.yaml` is complete, run OCB from the project directory:

```bash
ocb --config builder.yaml --skip-strict-versioning
```

OCB generates source code, resolves Go modules, and compiles. On success, `output_path` holds the generated distribution source code and the binary named by `dist.name`.

Verify the output:

```bash
ls -la ./build
./build/jaeger --help
```

Binary name and path depend on `dist.name` and `dist.output_path`. On Windows, the binary may carry a `.exe` suffix; verification commands should match the build OS. If OCB fails, classify the error before making changes:

- Module or version not found: check module path, tag, and repository access.
- Go incompatibility: verify the Go version required by the Jaeger/Collector release.
- Collector API incompatibility: check Contrib or third-party component versions.
- Wrong import path: verify public packages and `import` paths.
- Component name collision: assign unique instance names via `name` if needed.

## 11. Runtime Configuration Must Match the Built Binary

Once the binary is built, the Jaeger runtime config file may reference only components compiled into the custom distribution. If the manifest omitted the `zipkin` receiver yet the runtime config still declares `receivers.zipkin`, the process will fail to instantiate the receiver. Conversely, components compiled into the binary but never declared/enabled under `service` will not participate in pipelines.

Verify each category:

| Runtime Config | Requirement in Custom Binary |
|---|---|
| `receivers.otlp` | Manifest includes OTLP receiver |
| `processors.batch` | Manifest includes batch processor |
| `exporters.jaeger_storage_exporter` | Manifest includes Jaeger storage exporter |
| `extensions.jaeger_storage` | Manifest includes Jaeger storage extension and required backends |
| `extensions.jaeger_query` | Manifest includes Jaeger query extension |
| `extensions.remote_sampling` | Manifest includes remote sampling extension if clients fetch strategies |
| `processors.adaptive_sampling` | Manifest includes adaptive sampling processor and configured sampling store |
| `connectors.spanmetrics` | Manifest includes span metrics connector if metrics pipeline uses it |

Not every distribution needs all components in this table. Keep only components needed by your environment's configurations and features. Nevertheless, the storage extension, storage exporter, and query extension are core requirements when running Jaeger with trace storage and query UI/API.

## 12. Packaging the Custom Binary into a Container

In production, custom binaries are typically packaged into dedicated container images alongside runtime configs and needed assets. Use a multi-stage Docker build to separate the Go build stage from the final runtime image:

```dockerfile
FROM golang:<compatible-version> AS build
WORKDIR /src
COPY builder.yaml .
RUN go install go.opentelemetry.io/collector/cmd/builder@<ocb-version>
RUN ocb --config builder.yaml --skip-strict-versioning

FROM gcr.io/distroless/base-debian12:nonroot
COPY --from=build /src/build/jaeger /usr/local/bin/jaeger
COPY config.yaml /etc/jaeger/config.yaml
USER nonroot:nonroot
ENTRYPOINT ["/usr/local/bin/jaeger"]
CMD ["--config", "/etc/jaeger/config.yaml"]
```

This is an illustrative skeleton, not a complete production Dockerfile. Replace `<compatible-version>` and `<ocb-version>` with exact versions, ensure OCB is invoked from PATH properly, confirm `output_path` matches the copy path, include CA certificates in the runtime image if TLS is needed, and ensure the nonroot user has read permissions for configs/certificates. If backends require extra config files or plugins, copy/mount those assets properly. Never bake credentials directly into images.

Custom images should use immutable tags and recorded digests. In Kubernetes deployments, reference tested image digests, ConfigMaps for non-secret configs, and Secrets/secret managers for credentials, certificates, or keys.

## 13. Reducing Attack Surface and Binary Size

Compiling only required components into a custom distribution reduces binary size and dependency count. It also shrinks the set of components that could be unintentionally enabled. However, shrinking the binary does not replace runtime security controls.

When removing components:

- Confirm no config files or deployment environments still reference the component.
- Confirm no auxiliary pipelines or optional extensions rely on the component.
- Retain providers and telemetry components needed to load configs and emit logs/metrics.
- Review remaining licenses and dependencies after pruning.
- Generate an SBOM and scan the image/binary according to organizational policy.
- Document why components were added/removed so future upgrades can re-evaluate them.

An overly minimal custom distribution can strip away diagnostic capability or vital operational features. For example, dropping the health check extension can deprive Kubernetes probes of a proper endpoint; dropping the remote sampling extension prevents SDKs from fetching remote strategies from Jaeger. Prune based on operational requirements rather than raw component counts.

## 14. Testing the Custom Distribution Before Deployment

A successful build proves only that the Go compiler produced a binary. Validate runtime configuration and the data path too:

1. Run `--help` to confirm the binary launches and parses flags.
2. Launch with a minimal Jaeger runtime config containing receiver, pipeline, storage, and query.
3. Verify logs show no missing components or invalid configuration keys.
4. Send a test trace over OTLP.
5. Inspect receiver accepted and storage exporter sent/failed metrics if exposed.
6. Search for the trace in Jaeger Query/UI and inspect spans.
7. Test custom added components—such as resource detection, Kafka receiver, or connectors—with realistic test payloads.
8. Test shutdown, restart, and storage persistence against durability goals.
9. Compare the built binary/image against the saved manifest and dependency lock.

If the build includes a component yet runtime reports it unrecognized, verify import/factory registration and IDs in the manifest. If runtime starts cleanly yet no traces appear, trace receiver → processor → exporter → storage → Query. If only an added component fails, isolate it in a test pipeline before promoting to production configs.

## 15. Diagnosing OCB and Custom Distribution Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| OCB cannot parse manifest | Invalid YAML syntax or wrong builder schema structure | Check indentation, component groups, and `gomod`/`import` fields |
| Jaeger package not found | Wrong module path or release tag; package not public in that release | Use the reference manifest and import paths of that exact Jaeger release |
| Strict versioning reports mismatch | Jaeger module version differs from resolved Collector dependency version | Follow Jaeger custom distribution docs and pass `--skip-strict-versioning`; still verify real compatibility |
| Build fails on Collector API | Contrib or third-party component uses different core API | Select component version matching Collector core in the Jaeger release |
| Binary lacks component at runtime | Component omitted from manifest or import fails to register factory | Add right package, rebuild, and check runtime config |
| Jaeger starts yet Query shows no traces | Missing storage exporter/extension, wrong backend, or Query reads different storage | Check manifest, runtime config, and read/write backends |
| Image works locally yet fails on Kubernetes | Missing config file, CA certs, file permissions, or env vars | Inspect image contents, mounts, securityContext, and Secrets |
| Non-reproducible builds | Unpinned `latest`, Go version, or dependencies | Pin Jaeger, OCB, Go, modules, and image digests |

## 16. Custom Distribution Build Workflow

A repeatable workflow:

1. Select the base Jaeger release and determine compatible Go/Collector/OCB versions.
2. Fetch the release's reference manifest and inventory current components.
3. Determine components to add or remove based on actual runtime pipelines.
4. Author `builder.yaml` with Jaeger-specific packages and compatible upstream packages.
5. Pin module versions; avoid mixing Jaeger releases or incompatible Collector APIs.
6. Run OCB with the appropriate flag for Jaeger custom distributions.
7. Verify the binary and launch it with a reviewed runtime configuration.
8. Send OTLP traces, search via Query/UI, and test added components.
9. Package the image, generate an SBOM, run security scans, and record the digest.
10. Deploy to staging, monitor metrics/logs, and promote per release process.

## 17. Manifest and Binary Review Checklist

- [ ] Jaeger release and OCB/Go versions are pinned.
- [ ] Reference manifest obtained from the exact matching release.
- [ ] Essential storage extension, storage exporter, and query extension are retained.
- [ ] Receivers, processors, exporters, connectors, and providers match runtime configs.
- [ ] Third-party components match the Collector core used by the Jaeger release.
- [ ] Import paths reference public packages, not unstable internal packages.
- [ ] Strict versioning handled per Jaeger guidance; dependencies still verified.
- [ ] OCB build succeeds and binary has the expected name and path.
- [ ] Runtime configs reference only components present in the binary.
- [ ] Smoke tests confirm OTLP ingest, storage writes, and Query reads.
- [ ] Added components tested independently.
- [ ] Image contains no credentials and includes needed CA/configs/permissions.
- [ ] SBOM, scan results, and image digest recorded.
- [ ] Procedures exist for upgrades, rollback, and rebuilding the binary from the manifest.

OCB turns customizing Jaeger v2 into a declarative, reproducible build process. Distribution quality rests on an accurate inventory, retaining necessary Jaeger-specific components, selecting compatible modules, and testing runtime behavior after compilation. Treat the OCB manifest as the catalog of components permitted in the binary, and the Jaeger configuration file as the wiring diagram turning those components into an active pipeline.

## References

- [Jaeger v2 - Custom Distribution](https://www.jaegertracing.io/docs/2.22/deployment/custom-distribution/)
- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.22/architecture/)
- [OpenTelemetry - Build a custom Collector with OCB](https://opentelemetry.io/docs/collector/extend/ocb/)
- [OpenTelemetry Collector Builder - Go package documentation](https://pkg.go.dev/go.opentelemetry.io/collector/cmd/builder)
