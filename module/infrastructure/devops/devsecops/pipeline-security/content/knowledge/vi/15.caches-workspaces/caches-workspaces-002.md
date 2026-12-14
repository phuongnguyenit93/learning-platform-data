# Khóa cache theo nội dung đầu vào và phạm vi tin cậy

Trong module `DEVSECOPS_PIPELINE_SECURITY`, cache giúp giảm thời gian tải dependency, biên dịch và chuẩn bị công cụ giữa các lần chạy pipeline. Tuy nhiên, cache là dữ liệu được một lần chạy ghi lại và lần chạy khác đọc vào. Nếu cache key không phản ánh đúng nội dung đầu vào hoặc không phân biệt các ranh giới tin cậy, một job có thể nhận dữ liệu cũ, không tương thích hoặc đã bị đầu độc từ một job khác.

Cache cần được thiết kế theo hai chiều độc lập. **Tính đúng đắn** yêu cầu key đại diện cho những đầu vào ảnh hưởng đến nội dung cache; **tính cô lập** yêu cầu chỉ các job cùng mức tin cậy và cùng mục đích mới có thể ghi/đọc cache đó. Một key chứa hash của lockfile nhưng dùng chung giữa pull request không tin cậy và job phát hành vẫn có thể tạo rủi ro. Ngược lại, key tách riêng theo branch nhưng bỏ qua phiên bản compiler hoặc build flags có thể trả về dữ liệu không tương thích.

Bài học trình bày cách chọn dữ liệu để tạo key, phân vùng cache theo repository và trust domain, sử dụng restore fallback có kiểm soát, giới hạn nội dung được cache, bảo vệ workspace và kiểm thử các đường ghi/đọc. Cache chỉ là tối ưu hiệu năng; nó không được trở thành bằng chứng về nguồn gốc, tính toàn vẹn hoặc sự phê duyệt của artifact phát hành.

## 1. Hiểu cache như một ranh giới dữ liệu

Cache là một kho lưu trữ trung gian. Job ghi cache tạo ra trạng thái có thể được job khác tái sử dụng; job đọc cache đưa dữ liệu đó vào quá trình build hoặc test. Do đó, quyền ghi và quyền đọc cache cần được xem như quyền truyền dữ liệu giữa các lần chạy.

Một cache entry thường có:

- **Key:** định danh được tính từ các thuộc tính đầu vào.
- **Path:** tập file/thư mục được đóng gói và lưu.
- **Restore policy:** key chính xác và các prefix/fallback được phép thử.
- **Scope:** repository, branch, project, pipeline, trust class hoặc namespace mà nền tảng dùng để giới hạn khả năng truy cập.
- **Lifetime:** thời hạn lưu, giới hạn dung lượng và chính sách eviction.
- **Writer/reader:** workflow, job hoặc principal được phép tạo và khôi phục entry.

```mermaid
flowchart TD
    A[Source + lockfile + toolchain + config] --> B[Chuẩn hóa đầu vào]
    B --> C[Tạo cache key]
    C --> D[Kiểm tra scope và trust domain]
    D --> E{Có entry phù hợp?}
    E -->|Có| F[Khôi phục cache]
    E -->|Không| G[Tạo dữ liệu mới]
    F --> H[Kiểm tra integrity và compatibility]
    G --> H
    H --> I[Build/test và security gate]
    I --> J{Job được phép ghi cache?}
    J -->|Có| K[Lưu dưới key và scope đã xác định]
    J -->|Không| L[Không lưu cache]
```

Không phải nền tảng nào cũng cung cấp cùng một mô hình quyền cache. Có hệ thống giới hạn theo branch, có hệ thống theo project/job, có hệ thống cho phép runner dùng cache dùng chung. Cần hiểu chính xác quy tắc đọc/ghi của nền tảng và kiểm tra chúng bằng test; tên key tự nó không tạo ra quyền truy cập.

## 2. Phân loại dữ liệu trước khi cache

Chọn path quan trọng không kém chọn key. Chỉ cache dữ liệu có thể tái tạo và không chứa credential hoặc trạng thái nhạy cảm.

| Loại dữ liệu | Có nên cache? | Điều kiện và lưu ý |
|---|---|---|
| Package download cache | Thường có | Pin lockfile/registry/toolchain; kiểm tra integrity của package |
| Compiler cache | Có thể | Key phải gồm compiler, target, flags, headers và cấu hình liên quan |
| Build intermediate | Có thể | Phân vùng theo source/config/toolchain; xác minh trước khi dùng |
| Test dependency cache | Thường có | Không chứa kết quả test như bằng chứng gate; chạy lại test cần thiết |
| Tool binary đã xác minh | Có thể | Pin version, checksum/signature và nguồn tải |
| Build output phát hành | Không dùng cache làm nguồn phát hành | Tạo artifact mới, gắn digest và provenance riêng |
| Secret, token, SSH key, kubeconfig | Không | Không lưu trong cache hoặc thư mục nằm trong path cache |
| Home directory toàn bộ | Không nên | Dễ chứa credential helper, config và dữ liệu ngoài dự kiến |
| Workspace đầy đủ | Không nên | Có thể chứa file không tin cậy, secret hoặc artifact cũ |
| Docker credential/config | Không | Có thể chứa token registry hoặc credential helper |
| SBOM/provenance/signature | Không dùng cache để thay thế bằng chứng mới | Tạo và xác minh theo đúng artifact digest của lần phát hành |

Cache package download thường ít rủi ro hơn cache toàn bộ thư mục build. Dù vậy, package cache vẫn là đầu vào của trình cài đặt; phải dựa vào lockfile và integrity check, đồng thời không để cache có thể thay đổi package ngoài phiên bản đã khóa.

### Phân biệt cache với artifact

Cache tối ưu hiệu năng và có thể bị xóa, hết hạn hoặc tái tạo bất cứ lúc nào. Artifact là đầu ra cần lưu giữ, truy vết, kiểm tra và chuyển giao giữa job hoặc môi trường. Không dùng cache để vận chuyển binary phát hành, kết quả ký, SBOM hoặc provenance như thể chúng là artifact bất biến. Artifact phát hành cần có digest, provenance, access policy và retention phù hợp.

## 3. Xác định đầu vào ảnh hưởng đến cache key

Key phải thay đổi khi một đầu vào có thể làm nội dung cache không còn tương thích. Trước khi thiết kế key, lập danh sách các yếu tố tạo ra dữ liệu trong path cache.

| Thành phần đầu vào | Ví dụ | Khi nào cần đưa vào key |
|---|---|---|
| Hệ điều hành | Linux, Windows, macOS | Khi binary, path hoặc định dạng cache phụ thuộc OS |
| Kiến trúc CPU | x64, arm64 | Khi compiler output hoặc package khác kiến trúc |
| Runtime | Node.js, Python, Java, .NET | Khi cache phụ thuộc ABI hoặc runtime version |
| Compiler/build tool | clang, gcc, Gradle, Maven, MSBuild | Khi định dạng hoặc output cache thay đổi theo tool version |
| Package manager | npm, pnpm, pip, Poetry, Maven | Khi cấu trúc cache hoặc cách resolve dependency thay đổi |
| Lockfile | `package-lock.json`, `poetry.lock`, `gradle.lockfile` | Khi dependency graph thay đổi |
| Build configuration | `gradle.properties`, `vite.config`, `.cargo/config` | Khi flags hoặc feature làm output thay đổi |
| Container base image | Image digest | Khi thư viện hệ thống hoặc toolchain trong image thay đổi |
| Target/feature | CPU target, platform, optional feature | Khi output được tạo cho target khác nhau |
| Cache schema | `npm-v3`, `compiler-cache-v2` | Khi cấu trúc cache hoặc cách serialize thay đổi |
| Trust domain | trusted, untrusted, release | Khi cần cô lập người ghi và người đọc |
| Source revision | Commit SHA hoặc source hash | Khi cache chứa output phụ thuộc source cụ thể |

Không phải key nào cũng cần mọi trường. Ví dụ package download cache có thể tái sử dụng giữa nhiều branch nếu lockfile, registry và toolchain tương thích; cache output biên dịch có thể cần source hash, compiler flags và target. Thêm mọi biến vào key làm giảm cache hit; bỏ biến quan trọng gây stale hoặc không tương thích. Mỗi key cần có giải thích về tính đúng đắn và phạm vi chia sẻ.

### Key theo nội dung, không chỉ theo tên branch

Tên branch không mô tả đầy đủ dependency hoặc build configuration. Hai branch có thể dùng cùng lockfile nhưng khác compiler flags; một branch có thể thay đổi lockfile mà tên branch không đổi. Dùng hash của các file đầu vào làm thành phần chính của key.

Với package download cache, hash lockfile là tín hiệu mạnh. Với build cache, thêm hash của source/config hoặc các input ảnh hưởng đến output. Không dùng thời gian hiện tại hoặc run ID làm thành phần mặc định vì chúng làm mọi lần chạy tạo key mới và triệt tiêu lợi ích tái sử dụng. Chỉ thêm revision/run ID khi cần cô lập có chủ đích hoặc dữ liệu thực sự phụ thuộc vào lần chạy.

## 4. Tạo key có tính xác định và có phiên bản

Một cache key tốt có thể được tính lại từ cùng bộ đầu vào và tạo ra cùng giá trị. Cấu trúc nên dễ đọc, có namespace và có phiên bản schema.

Ví dụ dạng tổng quát:

```text
<project>-<trust-scope>-<cache-type>-<schema>-<os>-<arch>-<toolchain>-<input-digest>
```

Ví dụ:

```text
payments-untrusted-npm-v3-linux-x64-node22-<lockfile-hash>
payments-trusted-gradle-v2-linux-x64-jdk21-<build-input-hash>
```

Các phần tử có mục đích riêng:

- `project`: ngăn dùng nhầm cache giữa dự án.
- `trust-scope`: phân biệt dữ liệu do job không tin cậy tạo với dữ liệu của luồng đã bảo vệ.
- `cache-type`: tránh trộn package cache, compiler cache và build intermediate.
- `schema`: cho phép vô hiệu hóa cache cũ khi đổi cấu trúc.
- `os`/`arch`/`toolchain`: tránh khôi phục dữ liệu không tương thích.
- `input-digest`: ràng buộc cache với lockfile hoặc tập input liên quan.

### Hash đầu vào

Ưu tiên hash nội dung file bằng công cụ của nền tảng hoặc script xác định. Không hash tên file hoặc timestamp thay cho nội dung. Nếu nhiều file ảnh hưởng tới cache, tập hợp chúng bằng pattern rõ ràng và bảo đảm không bỏ sót file cấu hình.

Ví dụ GitHub Actions cho npm download cache:

```yaml
steps:
  - uses: actions/checkout@<FULL_COMMIT_SHA>

  - name: Restore npm download cache
    uses: actions/cache/restore@<FULL_COMMIT_SHA>
    with:
      path: ~/.npm
      key: npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ github.event_name == 'pull_request' && 'untrusted' || 'trusted' }}-${{ hashFiles('package-lock.json') }}
      restore-keys: |
        npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ github.event_name == 'pull_request' && 'untrusted' || 'trusted' }}-

  - name: Install from the lockfile
    run: npm ci

  - name: Save npm download cache
    if: success()
    uses: actions/cache/save@<FULL_COMMIT_SHA>
    with:
      path: ~/.npm
      key: npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ github.event_name == 'pull_request' && 'untrusted' || 'trusted' }}-${{ hashFiles('package-lock.json') }}
```

`<FULL_COMMIT_SHA>` là placeholder cần thay bằng commit SHA đã xác minh của action. Ví dụ dùng namespace `untrusted` cho pull request và `trusted` cho các event còn lại để thể hiện ý định tách dữ liệu. Với workflow thực tế, cần kiểm tra event nào được phép ghi cache trusted; nếu chỉ push lên branch mặc định được phép, điều kiện save nên giới hạn chính xác `push` và full ref của branch đó. Không coi biểu thức tạo key là cơ chế authorization.

`npm ci` sử dụng lockfile và kiểm tra integrity theo metadata package; cache chỉ tăng tốc tải package. Không lấy thư mục `node_modules` từ cache không tin cậy làm bằng chứng rằng dependency đúng. Nếu cần cache `node_modules`, phải ràng buộc key với lockfile, OS, kiến trúc và runtime, đồng thời cân nhắc script cài đặt và nội dung được tạo trong quá trình cài.

### Không để hash rỗng hoặc thiếu input

Một số hàm hash theo pattern trả về chuỗi rỗng nếu không có file khớp. Điều đó có thể khiến nhiều trạng thái khác nhau dùng chung key. Xác nhận file bắt buộc tồn tại trước khi restore/save; nếu dự án có nhiều lockfile, khai báo đầy đủ path. Dùng schema version hoặc giá trị sentinel có chủ đích cho trường hợp không có input, không âm thầm chấp nhận hash rỗng.

## 5. Tách cache theo phạm vi tin cậy

Cache poisoning xảy ra khi job có thể ghi nội dung mà job khác tin cậy sẽ khôi phục và sử dụng. Kẻ tấn công không nhất thiết phải đọc secret; chỉ cần làm cho build hoặc test sử dụng binary, package hay intermediate đã bị thay đổi.

Các trust domain thường gặp:

| Trust domain | Nguồn ghi | Người đọc phù hợp |
|---|---|---|
| Pull request/fork | Job xử lý source chưa review | Cùng PR/run hoặc job sandbox cùng mức tin cậy |
| Branch feature | Job build/test trên branch chưa được bảo vệ | Branch đó hoặc môi trường phát triển tương ứng |
| Main đã bảo vệ | Workflow từ source đã qua review và gate | Build/release job của luồng đã bảo vệ |
| Release | Workflow phát hành được phê duyệt | Job promote/deploy theo policy |
| Shared tooling | Pipeline quản trị toolchain đã được phê duyệt | Consumer được allowlist và xác minh nội dung |

Không để cache do pull request hoặc fork ghi trở thành nguồn tin cậy cho job publish/deploy. Một pull request nội bộ cũng có thể chứa mã chưa review; phân loại theo trạng thái kiểm soát của source và job, không chỉ theo domain email hoặc vị trí người gửi.

### Namespace không thay thế quyền truy cập

Đưa chữ `trusted` vào key chỉ giúp phân biệt tên. Nếu nền tảng cho phép job không tin cậy ghi vào cache scope đó, namespace không bảo vệ được dữ liệu. Phải dùng quyền cache của nền tảng, tách project/runner/credential, hoặc thiết kế pipeline sao cho job không tin cậy không có đường ghi vào namespace được job phát hành đọc.

Trước khi chia sẻ cache, xác minh:

- Job nào có thể tạo entry với key/prefix này?
- Job nào có thể restore entry và trong event/ref nào?
- Nền tảng có branch/project fallback hay quyền đọc từ default branch không?
- Pull request từ fork có thể đọc cache nào và có thể ghi cache ở scope nào?
- Cache được chia sẻ qua runner, project, organization hoặc tenant nào?
- Cache có thể bị ghi đè, trùng key hoặc bị restore bằng prefix rộng không?

### Cô lập reader và writer

Với cache có ảnh hưởng đến artifact phát hành, writer nên là pipeline tin cậy được bảo vệ. Job đọc cache cần xác minh nội dung trước khi dùng. Nếu không thể đảm bảo ranh giới writer, hãy tắt cache cho luồng nhạy cảm hoặc dùng kho riêng có access policy rõ ràng.

## 6. Restore key và cache fallback

Restore key/prefix giúp khôi phục cache gần đúng khi key chính xác chưa tồn tại. Điều này tăng cache hit nhưng cũng làm tăng khả năng nhận dữ liệu cũ hoặc khác cấu hình.

Ví dụ:

```yaml
with:
  key: build-v4-linux-x64-clang18-${{ hashFiles('src/**', 'include/**', 'CMakeLists.txt', 'cmake/**') }}
  restore-keys: |
    build-v4-linux-x64-clang18-
```

Fallback trên chỉ nên dùng nếu build system có thể xác minh và cập nhật lại dữ liệu từ cache cũ. Nếu thay đổi ABI, compiler flags, target hoặc cache schema, cần nâng version prefix để không khôi phục dữ liệu không tương thích.

### Thứ tự khôi phục

Thiết kế restore theo thứ tự từ chính xác đến ít chính xác:

1. Key đầy đủ với tất cả input digest.
2. Key giữ nguyên OS, kiến trúc, toolchain và trust scope nhưng bỏ một phần input có thể tái tạo.
3. Không khôi phục nếu không có cache phù hợp; tạo dữ liệu mới.

Không dùng prefix chung như `build-` nếu nó có thể khớp cache của toolchain, OS hoặc trust domain khác. Không dùng fallback qua trust boundary để tăng hit rate.

### Cache cũ không phải kết quả đã được xác minh

Restore thành công chỉ có nghĩa là nền tảng tìm thấy entry phù hợp với key/prefix. Nó không chứng minh file bên trong còn đúng, không bị sửa hoặc được tạo bởi builder tin cậy. Sau khi restore, build tool cần kiểm tra checksum/manifest hoặc tự xác thực nội dung; test và security gate vẫn phải chạy theo policy.

## 7. Ngăn cache poisoning

Cache poisoning có thể xảy ra qua nhiều con đường:

- Job PR ghi binary hoặc package đã sửa vào cache mà job release khôi phục.
- Người dùng có quyền ghi branch tạo cache key trùng với key của luồng tin cậy.
- Restore prefix quá rộng khôi phục cache từ phiên bản toolchain khác.
- Job dùng chung runner đọc nhầm thư mục cache còn sót từ job trước.
- Dependency install script sửa package cache hoặc tạo file được dùng trong lần chạy sau.
- Cache chứa compiler output bị thay đổi và được build tiếp mà không kiểm tra.
- Cache được đồng bộ từ bucket dùng chung với credential ghi quá rộng.

Các biện pháp giảm thiểu:

1. Phân vùng cache theo trust domain và project.
2. Hạn chế writer; chỉ pipeline tin cậy được phép ghi cache dùng cho release.
3. Không dùng cache của PR/fork làm nguồn cho job có secret hoặc quyền publish.
4. Pin dependency/toolchain và đưa các yếu tố tương thích vào key.
5. Kiểm tra integrity/manifest sau restore; loại bỏ cache không hợp lệ.
6. Tách runner và storage giữa job không tin cậy với job phát hành.
7. Không cho cache bypass test, scan, provenance hoặc policy gate.
8. Có khả năng purge cache theo key, project và trust scope khi xảy ra sự cố.

Nếu build system hỗ trợ remote execution/cache có chữ ký hoặc content-addressed storage, cấu hình builder identity và quyền ghi riêng. Content-addressed key giúp phát hiện nội dung khác digest, nhưng không tự xác định người ghi có đáng tin hay không.

## 8. Kiểm soát quyền đọc và ghi cache trên nền tảng CI

Các nền tảng có cách thực thi cache khác nhau. Không áp dụng giả định của một nền tảng cho nền tảng khác.

### GitHub Actions

GitHub Actions cache có key, version và phạm vi theo branch/ref; cache của default branch có thể được truy cập từ các branch theo quy tắc nền tảng, trong khi cache tạo từ pull request có scope gắn với merge ref và không được coi như cache dùng chung cho mọi luồng. Chi tiết quyền đọc cache của pull request từ fork và cách tìm fallback cần được kiểm tra theo tài liệu hiện hành của GitHub và repository policy.

Các lưu ý:

- Pin action cache bằng full commit SHA.
- Dùng key có OS/arch, cache schema, trust namespace và hash đầu vào.
- Tránh restore prefix rộng hoặc dùng cache không tin cậy cho release.
- Tách `restore` và `save` nếu cần kiểm soát chính xác job nào được ghi.
- Chỉ save cache trusted từ event/ref đã được allowlist; không dựa vào tên key.
- Không lưu secret hoặc artifact phát hành.

### GitLab CI

GitLab CI cho phép cấu hình `cache:key`, `files`, `prefix`, `paths` và policy như `pull`, `push` hoặc `pull-push` tùy phiên bản. Dùng key theo file lock và prefix thể hiện project/trust domain; giới hạn job có `policy: push` để tránh nhiều job ghi đè cùng cache. Kiểm tra runner executor, shared cache backend và quyền truy cập giữa branch/project.

### Jenkins và runner tự quản lý

Jenkins hoặc runner tự quản lý có thể dùng workspace, thư mục cache local hoặc remote object store. Cache local trên node thường tồn tại qua nhiều job và có thể bị job khác đọc nếu chạy cùng OS account. Dùng agent ephemeral, user riêng, volume riêng và bucket policy theo project/trust class. Không chia sẻ `$HOME`, Maven local repository hoặc Docker layer cache giữa job có mức tin cậy khác nhau nếu chưa có kiểm soát.

### Container/build cache

BuildKit, compiler remote cache hoặc registry cache có thể được dùng chung giữa builder. Tách cache read/write credential, xác minh image/base digest, phân vùng theo platform và trust class. Không để pull request có thể ghi cache mà production builder tin cậy sẽ dùng trực tiếp.

## 9. Ví dụ phân vùng cache cho job không tin cậy và job tin cậy

Một pipeline có thể chạy test trên pull request và tạo build phát hành trên push vào branch đã bảo vệ. Hai job có thể dùng cùng loại package cache nhưng phải có namespace và quyền ghi riêng.

```yaml
name: build-with-isolated-cache

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Restore dependency cache
        uses: actions/cache/restore@<FULL_COMMIT_SHA>
        with:
          path: ~/.npm
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-untrusted-${{ hashFiles('package-lock.json') }}
          restore-keys: |
            npm-v3-${{ runner.os }}-${{ runner.arch }}-untrusted-
      - run: npm ci
      - run: npm test
      - name: Save untrusted dependency cache
        if: success()
        uses: actions/cache/save@<FULL_COMMIT_SHA>
        with:
          path: ~/.npm
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-untrusted-${{ hashFiles('package-lock.json') }}

  release-build:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Restore trusted dependency cache
        uses: actions/cache/restore@<FULL_COMMIT_SHA>
        with:
          path: ~/.npm
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-trusted-${{ hashFiles('package-lock.json') }}
          restore-keys: |
            npm-v3-${{ runner.os }}-${{ runner.arch }}-trusted-
      - run: npm ci
      - run: npm run build
      - name: Save trusted dependency cache
        if: success()
        uses: actions/cache/save@<FULL_COMMIT_SHA>
        with:
          path: ~/.npm
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-trusted-${{ hashFiles('package-lock.json') }}
```

Các SHA là placeholder cần thay bằng commit đã xác minh. Ví dụ minh họa namespace riêng; cần kiểm tra thêm phạm vi cache do GitHub thực thi cho branch, default branch và pull request. Job release không khôi phục key `untrusted`, và job PR không được cấp quyền ghi vào namespace `trusted`. Nếu policy yêu cầu chỉ branch mặc định mới được ghi trusted cache, giữ điều kiện save gắn với event/ref chính xác. Job release vẫn chạy `npm ci`, test/gate cần thiết và xác minh dependency; cache không thay thế các bước đó.

Một lựa chọn an toàn hơn cho dự án nhỏ là tắt cache ở job không tin cậy và chỉ dùng cache trusted cho pipeline đã bảo vệ. Chi phí tải dependency tăng lên nhưng giảm số writer và đơn giản hóa ranh giới dữ liệu.

## 10. Khóa cache cho compiler và build output

Cache compiler/build thường nhạy cảm với nhiều đầu vào hơn package download cache. Ví dụ C/C++ build cache cần xét compiler version, target architecture, sysroot, flags, include paths, build configuration và các header. Cache Java/Gradle có thể phụ thuộc JDK, Gradle version, plugin, dependency lock và build script. Cache frontend có thể phụ thuộc Node, package manager, lockfile, bundler config, environment target và feature flags.

Ví dụ key khái niệm cho CMake/ccache:

```text
payments-trusted-ccache-v5-linux-x64-clang18-release-<source-and-config-digest>
```

Digest nên bao gồm tập file/config thực sự ảnh hưởng đến compilation. Nếu key chỉ hash `CMakeLists.txt` nhưng bỏ compiler flags hoặc toolchain file, cache có thể được tái sử dụng sai. Nếu cache output chứa object file, không dùng nó như artifact phát hành; link/build cuối cùng vẫn cần thực hiện theo quy trình đã kiểm soát.

### Chọn mức hash phù hợp

- Package download cache: hash lockfile và cấu hình registry/manager cần thiết.
- Compiler cache: hash compiler/toolchain, target, flags và các input compilation.
- Build intermediate: hash source/config và dependency digest.
- Test fixture cache: hash dữ liệu fixture và schema; chạy lại test để xác minh hành vi.
- Container layer cache: ràng buộc Dockerfile, base image digest, build args không nhạy cảm và platform.

Không đưa secret vào key hoặc build args chỉ để làm cache khác nhau. Secret có thể thay đổi nhưng không nên làm key chứa giá trị nhạy cảm. Nếu output phụ thuộc credential hoặc quyền truy cập, hãy thiết kế lại để credential không ảnh hưởng nội dung cache hoặc không cache output đó.

## 11. Workspace và cache trên runner dùng chung

Cache backend và workspace local là hai cơ chế khác nhau. Workspace thường chứa source checkout, file build, log và output. Cache có thể được tải từ kho từ xa; workspace có thể còn tồn tại trên runner nếu nền tảng tái sử dụng máy.

Với runner tự quản lý:

- Dùng workspace riêng cho mỗi job/run và không cho job không tin cậy đọc thư mục của job trước.
- Xóa workspace, temporary directory và file sinh ra sau khi job kết thúc.
- Không dùng chung OS account hoặc home directory giữa các trust domain.
- Tách Docker daemon/layer cache, package cache và compiler cache theo quyền.
- Hạn chế symlink và path traversal khi khôi phục archive/cache.
- Hủy runner ephemeral sau job nhạy cảm; cleanup script không đủ nếu host có thể bị chiếm.
- Kiểm soát disk snapshot, backup, swap và volume persistence.

Không lưu credential trong workspace rồi trông chờ cleanup cache. Các file `.npmrc`, `.pypirc`, kubeconfig, SSH key, cloud config, `.docker/config.json`, signing key và token helper phải nằm ngoài cache path và được xóa theo vòng đời secret riêng.

### Kiểm soát path khi restore

Cache hoặc archive có thể chứa tên file bất thường, symlink hoặc đường dẫn traversal. Dùng công cụ giải nén được cập nhật, giới hạn path trong thư mục đích và không chạy script chỉ vì nó xuất hiện trong cache. Nếu cache được restore vào workspace có source không tin cậy, không thực thi binary/script từ cache với quyền cao.

## 12. Kiểm tra integrity và compatibility sau restore

Cache hit không đồng nghĩa cache hợp lệ. Job nên xác minh dữ liệu đã khôi phục theo loại cache.

| Cache | Kiểm tra sau restore |
|---|---|
| Package download | Lockfile, checksum/integrity, registry và package signature nếu có |
| Compiler cache | Toolchain version, target, build flags, cache format và checksum khi hỗ trợ |
| Build intermediate | Manifest input digest, source/config revision và file ownership |
| Container layer cache | Base image digest, build definition và builder identity |
| Tool binary | Version, checksum/chữ ký và nguồn tải đã allowlist |
| Shared remote cache | Writer identity, access log, object digest và namespace |

Nếu cache validation thất bại, xóa entry hoặc bỏ qua cache và tạo lại dữ liệu. Không sửa file cache theo cách làm cho kiểm tra qua mặt; không hạ mức security gate để giữ cache hit. Có thể ghi nhận cache miss/validation failure mà không đưa nội dung nhạy cảm vào log.

### Cache key không phải chữ ký

Hash lockfile trong key xác định nội dung lockfile mà job mong đợi. Nó không chứng minh file package trong cache tương ứng với lockfile đó. Integrity metadata của package manager, chữ ký artifact hoặc manifest được xác minh mới cung cấp bằng chứng phù hợp. Cần phân biệt digest dùng để chọn cache với digest dùng để xác minh dữ liệu đã khôi phục.

## 13. Không để cache bypass security gate

Một số pipeline dùng cache cho kết quả scan, test hoặc build để giảm thời gian. Cần phân biệt dữ liệu có thể tái sử dụng với quyết định bảo mật cần được xác nhận cho đúng source revision.

- Không dùng kết quả scan cũ nếu source, dependency, rule set hoặc scanner version đã thay đổi.
- Không dùng test result từ commit khác để đánh dấu commit hiện tại đạt gate.
- Không dùng cache artifact để deploy mà không xác minh digest/provenance.
- Không tin file trạng thái `passed`, marker hoặc JSON trong cache nếu job không tin cậy có thể ghi.
- Gắn mọi kết quả có thể tái sử dụng với source SHA, input digest, scanner/policy version và thời điểm.
- Khi không thể chứng minh tương thích, chạy lại scan/test hoặc từ chối gate.

Cache có thể giúp tái sử dụng dữ liệu tính toán, nhưng quyết định release cần được tạo hoặc xác minh lại theo chính sách hiện hành. Không để cache hit tự chuyển trạng thái job thành thành công.

## 14. Invalidation, eviction và xử lý cache bị đầu độc

Cache cũ cần được vô hiệu hóa khi input, schema, toolchain hoặc trust policy thay đổi. Dùng version prefix để chuyển sang namespace mới là cách đơn giản; xóa entry cũ theo API quản trị khi cần giải phóng dung lượng hoặc xử lý sự cố.

Các trường hợp cần invalidate:

- Lockfile hoặc package registry config thay đổi.
- Compiler, runtime, OS image hoặc kiến trúc thay đổi.
- Build flags, feature, target hoặc toolchain file thay đổi.
- Cache format/schema hoặc cách serialize thay đổi.
- Thành phần tạo cache bị compromise hoặc có lỗ hổng cho phép sửa output.
- Runner dùng chung bị nghi ngờ bị xâm nhập.
- Trust domain hoặc quyền writer/reader thay đổi.
- Cache chứa nhầm secret, artifact hoặc dữ liệu ngoài phạm vi.

Quy trình ứng phó:

1. Dừng job ghi cache vào namespace bị ảnh hưởng.
2. Xác định key, prefix, project, branch, runner và khoảng thời gian có thể bị ảnh hưởng.
3. Purge cache liên quan hoặc nâng cache schema version để ngăn restore.
4. Kiểm tra log writer/reader, source revision và nội dung đầu ra của các run liên quan.
5. Thu hồi credential nếu runner hoặc job ghi cache có thể đã đọc secret.
6. Build lại artifact từ source và dependency đã xác minh, không tái sử dụng cache đáng ngờ.
7. Thêm kiểm thử ngăn writer không tin cậy ghi vào scope trusted và xác minh lại policy.

Eviction tự động theo tuổi hoặc dung lượng không phải incident response. Khi nghi ngờ poisoning, cần chặn truy cập và điều tra nguồn ghi, không chỉ chờ cache hết hạn.

## 15. Kiểm thử cache key và ranh giới tin cậy

Test cache nên chứng minh hai điều: cùng đầu vào hợp lệ có thể tái sử dụng cache khi được phép; thay đổi input hoặc trust scope tạo key/đường truy cập khác và không làm lộ dữ liệu.

| Tình huống | Kết quả mong đợi |
|---|---|
| Lockfile không đổi, OS/toolchain/trust scope giống nhau | Key ổn định và có thể hit cache |
| Lockfile thay đổi | Input digest đổi, không khôi phục entry chính xác cũ |
| Compiler hoặc runtime thay đổi | Key đổi hoặc validation từ chối cache cũ |
| Build flags/target thay đổi | Key khác cho output không tương thích |
| Pull request ghi cache | Chỉ ghi vào scope được phép cho job không tin cậy |
| Job release restore cache | Không nhận cache do PR/fork ghi |
| Prefix fallback rộng | Không khớp cache của project, OS, toolchain hoặc trust domain khác |
| Cache chứa file credential | Scanner/policy phát hiện; cache bị chặn và credential được xử lý |
| Cache manifest/digest sai | Bỏ qua cache, ghi nhận validation failure và build lại |
| Runner được tái sử dụng | Workspace/cache local không rò dữ liệu từ job trước |
| Cache poisoning giả lập | Gate không chấp nhận dữ liệu thay đổi hoặc artifact sai digest |
| Cache backend không truy cập được | Build có thể tiếp tục không cache theo policy; không bypass kiểm tra |

### Test tính ổn định của key

Thay đổi từng input một và quan sát key:

1. Giữ nguyên mọi file/config và chạy lại; key phải giống nhau.
2. Thay lockfile; key dependency cache phải thay đổi.
3. Thay compiler/toolchain hoặc target; build cache phải thay đổi.
4. Thay trust scope; key phải tách biệt.
5. Thay source file không ảnh hưởng package cache; package cache có thể giữ key, nhưng build output cache phải đổi nếu source ảnh hưởng output.
6. Xóa lockfile bắt buộc; pipeline phải fail validation hoặc dùng nhánh xử lý rõ ràng, không tạo key rỗng dùng chung.

### Test quyền writer/reader

Tạo một cache marker giả trong job sandbox với nội dung nhận diện được. Thử khôi phục từ job cùng trust domain và từ job release khác trust domain. Xác nhận nền tảng từ chối truy cập không được phép; nếu cache backend cho phép đọc rộng, không đưa dữ liệu bí mật vào cache và không dùng entry không tin cậy cho tác vụ đặc quyền.

## 16. Quan sát và kiểm toán cache

Log/cache inventory nên giúp giải thích vì sao một entry được dùng, ai tạo nó và dữ liệu đó được dùng ở đâu. Ghi nhận:

- Cache key hoặc hash định danh không chứa dữ liệu nhạy cảm.
- Cache type, path policy, schema version và trust namespace.
- Repository/project, workflow run ID, job ID, branch/ref và source SHA.
- Writer identity, reader identity, thời điểm tạo/restore/save và kết quả.
- Input digest, toolchain version và validation result.
- Cache hit/miss, fallback prefix đã khớp và lý do bỏ qua cache.
- Purge/invalidation event, người thực hiện và lý do.

Không ghi nội dung file cache, token, secret hoặc credential path có thể tiết lộ thông tin nhạy cảm. Nếu key chứa tên branch/commit nội bộ, cân nhắc log hash hoặc identifier theo policy dữ liệu.

Theo dõi bất thường như một job PR ghi vào namespace trusted, cache key được tạo với prefix lạ, số lượng cache tăng đột biến, cache hit giữa các trust domain, runner đọc cache ngoài project hoặc build output thay đổi khi chỉ có cache thay đổi.

## 17. Chỉ số hiệu quả và chất lượng

Đo hiệu quả cache cùng với chất lượng bảo mật:

- Cache hit rate theo loại cache, trust domain và project.
- Thời gian build tiết kiệm được sau khi tính cả validation overhead.
- Tỷ lệ key có đủ hash lockfile/config và toolchain version.
- Tỷ lệ cache entry được tạo bởi writer đã allowlist.
- Số lần restore fallback và tỷ lệ fallback bị validation từ chối.
- Số cache namespace dùng chung giữa job không tin cậy và job phát hành.
- Số lần phát hiện credential, artifact hoặc dữ liệu ngoài phạm vi trong cache.
- Thời gian purge cache sau khi phát hiện poisoning hoặc compromise.
- Tỷ lệ runner ephemeral và tỷ lệ workspace được dọn sau job.

Không tối ưu hit rate bằng cách bỏ trust scope hoặc dùng prefix rộng. Cache hit cao nhưng tạo dữ liệu không tương thích hoặc vượt ranh giới tin cậy sẽ làm tăng chi phí điều tra và rủi ro phát hành.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Key chỉ chứa tên branch | Không phản ánh lockfile, toolchain hoặc flags | Hash nội dung input và thêm môi trường tương thích |
| Key bỏ OS/arch | Khôi phục binary không tương thích | Thêm OS, kiến trúc và target |
| Dùng `latest` hoặc toolchain không pin | Cache có thể trộn output từ phiên bản khác | Pin toolchain và thêm version vào key |
| Dùng chung cache PR và release | Cache poisoning qua job không tin cậy | Tách trust namespace và writer policy |
| Tin chữ `trusted` trong key | Job không tin cậy vẫn có thể ghi nếu backend cho phép | Cưỡng chế quyền ở backend/project/runner |
| Restore prefix quá rộng | Nhận dữ liệu cũ hoặc khác toolchain | Fallback từ chính xác tới hẹp, kiểm tra sau restore |
| Cache toàn workspace hoặc home | Secret và file nhạy cảm bị lưu | Cache đúng thư mục có thể tái tạo |
| Dùng cache thay artifact | Mất provenance, digest và retention phù hợp | Tạo artifact riêng và xác minh trước deploy |
| Dùng cache để bỏ qua test/scan | Gate có thể áp dụng cho source khác | Gắn kết quả với SHA/policy version hoặc chạy lại |
| Runner dùng chung không cleanup | Job sau có thể đọc dữ liệu job trước | Workspace riêng, user riêng và runner ephemeral |
| Không purge cache bị đầu độc | Entry độc hại tiếp tục được restore | Dừng writer, purge scope và build lại |

## 19. Checklist thiết kế cache

- [ ] Đã phân loại cache là package download, compiler, build intermediate hay dữ liệu khác.
- [ ] Path cache chỉ chứa dữ liệu có thể tái tạo và không chứa secret/credential.
- [ ] Key có project/cache type/schema version rõ ràng.
- [ ] Key phản ánh lockfile, config, toolchain, OS/arch và input ảnh hưởng đến dữ liệu.
- [ ] Hash input được tính từ nội dung và không rỗng ngoài dự kiến.
- [ ] Trust scope tách biệt job không tin cậy, branch đã bảo vệ và release.
- [ ] Backend thực thi quyền writer/reader; namespace không chỉ là chuỗi trong key.
- [ ] Restore fallback hẹp, không đi qua trust boundary và được kiểm tra compatibility.
- [ ] Cache hit không bỏ qua test, scan, provenance hoặc approval.
- [ ] Artifact phát hành được lưu riêng với digest/provenance và access policy.
- [ ] Runner/workspace được cô lập và cleanup; không dùng chung home/volume ngoài policy.
- [ ] Có test allow/deny cho key, writer, reader, poisoning và cache miss.
- [ ] Có inventory, audit log, purge procedure và owner chịu trách nhiệm.

## 20. Câu hỏi tự đánh giá

1. Những file và cấu hình nào thực sự quyết định nội dung cache đang dùng?
2. Nếu lockfile giữ nguyên nhưng compiler hoặc build flags thay đổi, key có đổi không?
3. Job từ pull request/fork có thể ghi entry mà job release sẽ restore không?
4. Backend cache giới hạn quyền theo branch, project, runner hoặc trust domain như thế nào?
5. Restore prefix có thể khớp cache của OS, toolchain hoặc mức tin cậy khác không?
6. Cache có thể chứa token, config registry, SSH key, kubeconfig hoặc file trong home không?
7. Nếu cache hit nhưng integrity check thất bại, pipeline có fail closed hoặc build lại không?
8. Kết quả test/scan hoặc binary phát hành có bị tái sử dụng từ cache mà không xác minh source SHA/digest không?
9. Runner dùng chung có thể để lại workspace hoặc cache local cho job sau không?
10. Khi nghi ngờ poisoning, tổ chức có thể xác định writer, reader, purge entry và revoke credential liên quan không?

Khóa cache theo nội dung đầu vào giúp dữ liệu được tái sử dụng đúng với dependency, toolchain và cấu hình đã tạo ra nó. Phân vùng cache theo phạm vi tin cậy giúp ngăn dữ liệu do job chưa được kiểm soát đi vào luồng phát hành. Khi kết hợp hai nguyên tắc với quyền writer/reader rõ ràng, kiểm tra integrity sau restore và workspace có vòng đời ngắn, cache sẽ tăng tốc pipeline mà không trở thành một đường vượt qua ranh giới tin cậy.
