# Chẩn đoán lỗi build, publish, đường dẫn và nội dung cũ

## 1. Phạm vi và cách tiếp cận troubleshooting

TechDocs có nhiều thành phần tham gia vào một lần hiển thị tài liệu: Software Catalog xác định entity và nguồn tài liệu; source reader hoặc CI checkout lấy repository; MkDocs/Zensical tạo static site; publisher ghi site vào filesystem hoặc cloud storage; `techdocs-backend` đọc file và TechDocs Reader hiển thị trong Backstage. Một lỗi ở bất kỳ mắt xích nào đều có thể biểu hiện giống nhau ở giao diện, chẳng hạn trang Docs trống, 404, thiếu hình ảnh hoặc vẫn hiển thị nội dung cũ.

Trong module **DEVOPS_BACKSTAGE**, TechDocs gắn tài liệu với Component và các entity trong Software Catalog. Khi developer báo tài liệu không cập nhật hoặc không mở được, cần xác định lỗi xảy ra ở giai đoạn nào trước khi thay đổi cấu hình. Bài này cung cấp quy trình điều tra từ Catalog/source, build, publish, storage tới backend/Reader và cache.

Các nhóm lỗi chính:

| Nhóm | Triệu chứng thường gặp | Thành phần cần kiểm tra đầu tiên |
| --- | --- | --- |
| Catalog/source | Không tìm thấy tài liệu nguồn, entity không có Docs | `catalog-info.yaml`, `backstage.io/techdocs-ref`, SCM reader |
| Build/generate | MkDocs fail, thiếu file, plugin bị bỏ qua, site rỗng | `mkdocs.yml`, `docs/`, generator image/engine |
| Publish | Upload bị từ chối, sai bucket/container hoặc sai entity path | TechDocs CLI, cloud credential, publisher config |
| Path/entity | Reader trả 404 dù pipeline báo thành công | Namespace/kind/name, chữ hoa/thường, bucket root path |
| Serve/read | Backend 403/404/5xx, chỉ một số instance lỗi | `techdocs-backend`, publisher và storage permissions |
| Nội dung cũ | Pipeline xanh nhưng portal vẫn hiển thị bản trước | Commit/branch, etag, entity path, concurrency, cache |

## 2. Xác định kiến trúc đang chạy trước khi điều tra

Đầu tiên xác định `techdocs.builder` và `techdocs.publisher.type` trong cấu hình runtime Backstage:

```yaml
techdocs:
  builder: 'external' # hoặc 'local'
  publisher:
    type: 'awsS3' # ví dụ: local, googleGcs, azureBlobStorage
```

| Cấu hình | Hành vi | Hướng điều tra |
| --- | --- | --- |
| `builder: local` | `techdocs-backend` prepare, generate, publish khi người dùng mở trang | Kiểm tra backend log, source reader, Docker/MkDocs và publisher |
| `builder: external` | Backend chỉ đọc site đã được CI/CD generate và publish | Kiểm tra pipeline, output, CLI publish, storage và quyền đọc backend |

Ví dụ Basic/local:

```yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
```

Ví dụ Recommended/external:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

Đừng dùng log CI để kết luận build đã chạy trong cấu hình local; ngược lại, đừng chờ backend tự generate nếu cấu hình là external. Nếu `builder` đã chuyển sang external nhưng pipeline chưa publish site, Reader không có dữ liệu để hiển thị.

Trong Basic/local setup, publisher `local` lưu file trên filesystem của backend. Nếu Backstage chạy nhiều pod, mỗi pod có thể có filesystem riêng; pod phục vụ request có thể không có site mà pod khác đã tạo. Production thường dùng external storage chung để tránh tình trạng này.

## 3. Thu thập thông tin trước khi sửa

Với mỗi lỗi, ghi nhận một bộ thông tin đủ để so sánh pipeline với Backstage:

| Thông tin | Ví dụ | Dùng để xác minh |
| --- | --- | --- |
| Entity reference | `component:default/payments-api` | Entity nào đang được mở |
| `techdocs-ref` | `dir:.` hoặc `url:https://github.com/acme/payments-api` | Source nào được lấy |
| Repository/branch/commit | `acme/payments-api`, `main`, SHA | Pipeline đã build đúng revision chưa |
| Source directory | `services/payments-api` | `mkdocs.yml` có nằm trong thư mục này không |
| Engine và version | MkDocs, Zensical, image tag | Local và CI có cùng môi trường không |
| CLI version | `techdocs-cli --version` | Cùng semantics/options khi generate/publish không |
| Builder/publisher | `external` / `awsS3` | Backend đang đọc theo mô hình nào |
| Storage identity/path | bucket, root path, entity triplet | CI ghi và backend đọc cùng nơi không |
| Pipeline run và timestamp | URL job, thời gian publish | Có job mới nhất cho commit đang xem không |
| Backend instance/log correlation | pod, request ID, HTTP status | Request đọc site lỗi ở instance nào |

Không đưa token, access key, Authorization header hoặc secret vào ticket/log khi thu thập thông tin. Nếu cần chia sẻ cấu hình, che giá trị credential trước.

## 4. Quy trình phân loại nhanh

Thực hiện theo thứ tự sau:

1. Mở đúng Catalog entity và kiểm tra kind, namespace, name cùng annotation `backstage.io/techdocs-ref`.
2. Xác định Basic/local hay Recommended/external.
3. Nếu external, tìm pipeline gần nhất của đúng repository, branch và commit; xác nhận job generate và publish đều thành công.
4. Kiểm tra source directory có `mkdocs.yml`, docs directory và `index.md`.
5. Chạy preview/generate tại cùng commit để tách lỗi source khỏi lỗi CI.
6. Kiểm tra output có `index.html`, asset và `techdocs_metadata.json`.
7. Kiểm tra publish target: publisher type, storage name, root path và entity triplet.
8. Xác nhận object/site mới có trong storage và identity CI có quyền ghi.
9. Kiểm tra Backstage backend dùng đúng publisher/storage và identity có quyền đọc.
10. Chỉ khi site canonical trong storage đã đúng mới điều tra cache/Reader.

```mermaid
flowchart TD
    A[Docs không mở hoặc nội dung cũ] --> B{Đúng Catalog entity / techdocs-ref?}
    B -- Không --> C[Sửa entity source / annotation]
    B -- Có --> D{builder = local?}
    D -- Có --> E[Kiểm tra backend prepare + generator logs]
    D -- Không --> F[Kiểm tra CI checkout + generate + publish]
    E --> G{Site output hợp lệ?}
    F --> G
    G -- Không --> H[Sửa source / MkDocs / engine]
    G -- Có --> I{Đã publish đúng storage/entity path?}
    I -- Không --> J[Sửa publisher / credential / path]
    I -- Có --> K{Backend đọc được site canonical?}
    K -- Không --> L[Kiểm tra publisher config / IAM / network]
    K -- Có --> M{Reader còn hiển thị bản cũ?}
    M -- Có --> N[Kiểm tra metadata / cache / concurrency]
    M -- Không --> O[Hoàn tất]
```

## 5. Lỗi Catalog entity và `backstage.io/techdocs-ref`

TechDocs cần một Catalog entity có định danh và source reference hợp lệ. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Các điểm cần kiểm tra:

- `kind`, `metadata.name` và `metadata.namespace` phải khớp entity mà người dùng đang mở.
- Nếu không khai báo namespace, Catalog dùng `default`.
- `dir:.` trỏ tới thư mục chứa `catalog-info.yaml`; `mkdocs.yml` và docs source phải ở đúng vị trí tương ứng.
- `dir:./documentation` chỉ đúng khi thư mục con `documentation` thực sự chứa MkDocs config/source.
- Với `url:`, kiểm tra URL, SCM integration và quyền đọc repository private.
- Annotation phải có trên entity thực tế đã được ingest, không chỉ có trong branch chưa merge.

Nếu Catalog hiển thị entity cũ, hãy refresh location/provider hoặc kiểm tra ingestion theo quy trình của tổ chức. Sửa descriptor ở source of truth rồi để Catalog ingest lại; không cố sửa bản ghi đã xử lý trực tiếp.

## 6. Source bị thiếu khi TechDocs lấy repository

Một nguyên nhân ít dễ nhận ra là `.gitattributes` loại file tài liệu khỏi archive mà TechDocs source reader sử dụng. Kiểm tra các rule `export-ignore`:

```gitattributes
docs/** export-ignore
mkdocs.yml export-ignore
```

Nếu các file này bị loại khỏi Git archive, backend có thể chỉ nhìn thấy một phần repository hoặc không thấy `mkdocs.yml`/Markdown. Xóa hoặc điều chỉnh rule để các file cần cho TechDocs được đưa vào source archive.

Nếu CI checkout đầy đủ bằng Git nhưng backend local prepare source qua archive, hai môi trường có thể cho kết quả khác nhau. So sánh source tree thực tế mà mỗi môi trường nhận được, thay vì chỉ kiểm tra file trên máy developer.

## 7. Kiểm tra cấu trúc source và đường dẫn MkDocs

Một source tree tối thiểu cần có:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    └── index.md
```

Các lỗi thường gặp:

| Lỗi | Triệu chứng | Cách sửa |
| --- | --- | --- |
| `mkdocs.yml` không nằm trong source directory | Generator báo không tìm thấy config | Sửa `--source-dir` hoặc vị trí file |
| Thiếu `docs/index.md` | Trang chủ không tồn tại hoặc Reader báo 404 | Tạo `docs/index.md` và khai báo trong `nav` |
| `docs_dir` trỏ sai | MkDocs không tìm thấy Markdown/asset | Kiểm tra `docs_dir` trong `mkdocs.yml` |
| `nav` trỏ file không tồn tại | Build báo page/file missing | Sửa đường dẫn hoặc thêm file tương ứng |
| Sai chữ hoa/thường trong tên file | Local Windows chạy được, CI Linux thất bại | Đồng nhất chính xác casing trong Git và `nav` |
| Relative image/link sai | Trang build được nhưng hình ảnh/link hỏng | Kiểm tra path tương đối từ file Markdown |
| Symlink vượt khỏi source tree | TechDocs từ chối build | Chuyển target vào repository tree hoặc thay symlink bằng asset hợp lệ |

Đường dẫn file trên CI Linux thường phân biệt chữ hoa/thường, trong khi môi trường developer Windows/macOS có thể không thể hiện lỗi này. Ví dụ `Architecture.md` và `architecture.md` không nên được coi là cùng một file.

TechDocs từ chối symlink trỏ ra ngoài source tree; quy tắc này áp dụng cả ngoài `docs_dir` vì MkDocs extension có thể đọc file từ nơi khác trong repository. Hãy kiểm tra symlink trước khi điều tra generator.

## 8. MkDocs báo lỗi `nav` hoặc thiếu trang

MkDocs `nav` cần trỏ tới các file có thật trong docs directory. Ví dụ:

```yaml
site_name: Payments API
nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - Vận hành: operations.md
plugins:
  - techdocs-core
```

Nếu `docs/architecture.md` bị đổi tên nhưng `nav` chưa cập nhật, generator sẽ báo lỗi hoặc cảnh báo tùy cấu hình. Hãy sửa source và chạy lại build. Không chỉnh file HTML trong `site/` để che lỗi navigation.

Không dựa vào hành vi legacy tự copy `README.md` thành `index.md`. Các phiên bản mới không nên được giả định sẽ tạo `index.md` thay cho repository; hãy thêm `docs/index.md` rõ ràng. Có tùy chọn `legacyCopyReadmeMdToIndexMd` cho tương thích cũ, nhưng tài liệu Backstage đánh dấu không khuyến nghị và có thể làm hỏng hành vi `edit_uri`.

## 9. Plugin hoặc Markdown extension bị bỏ qua

TechDocs kiểm tra plugin MkDocs trong `mkdocs.yml`. Theo cấu hình mặc định, một tập plugin được cho phép; plugin khác có thể bị loại khỏi cấu hình và ghi warning trước khi build. Vì thế, build có thể thành công nhưng tính năng của plugin không xuất hiện.

Ví dụ plugin cần thêm:

```yaml
plugins:
  - techdocs-core
  - redirects
  - my-custom-plugin
```

Nếu `my-custom-plugin` không được phép hoặc không được cài trong generator image, kiểm tra:

1. Plugin có được cài trong Docker image hoặc môi trường `--no-docker` không?
2. Plugin có nằm trong allowlist TechDocs không?
3. Version plugin có tương thích với MkDocs và `techdocs-core` không?
4. Plugin có cần top-level key/Markdown extension bổ sung không?
5. CI và local có dùng cùng image/package set không?

Có thể mở rộng `dangerouslyAllowAdditionalPlugins` hoặc `dangerouslyAllowAdditionalExtensions` trong cấu hình generator, hoặc dùng option tương ứng của CLI. Chỉ allowlist plugin đã được audit vì plugin MkDocs chạy trong quá trình build, có thể thực thi code hoặc gọi network. Không bật rộng allowlist chỉ để làm mất warning.

## 10. Lỗi Docker, generator image và engine

Khi `techdocs.generator.runIn: docker` hoặc CLI dùng Docker mặc định, generator phụ thuộc Docker daemon, image và network tới registry.

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không kết nối Docker daemon | Runner/backend không có Docker socket hoặc daemon | Kiểm tra Docker service và quyền truy cập |
| Pull image bị từ chối | Registry private hoặc thiếu credential | Kiểm tra login, `pullOptions.authconfig` và image path |
| Image không có plugin cần thiết | Dùng image mặc định nhưng source yêu cầu plugin riêng | Dùng custom image đã pin dependency và entrypoint đúng |
| `--no-docker` build khác local | Python/MkDocs/plugin versions khác nhau | Pin version và cài cùng dependency set |
| Chọn nhầm engine | Annotation hoặc `--engine` khác nhau giữa CI/backend | Đồng bộ `backstage.io/techdocs-engine`, `--engine` và generator module |
| Docker image cũ khi preview | `techdocs-cli serve` dùng image local đã cache | Pull image phù hợp hoặc dùng image version đã pin |

Engine được chọn theo thứ tự: `--engine`, annotation `backstage.io/techdocs-engine`, rồi mặc định MkDocs. Engine phải được cài/đăng ký trong môi trường build và backend. Một site được generate bằng engine khác với engine mà backend dự kiến có thể gây sai khác output hoặc metadata.

Nếu `techdocs-cli serve` không phát hiện thay đổi tài liệu, tài liệu CLI hiện hành lưu ý lệnh `serve` không tự pull Docker image mới mà dùng image đang có ở máy. Với MkDocs image mặc định, có thể cập nhật image local bằng:

```bash
docker pull spotify/techdocs
```

Nếu dùng Zensical hoặc custom image, pull đúng image tương ứng thay vì mặc định dùng `spotify/techdocs`.

## 11. Preview và tái hiện lỗi build tại local

Để tái hiện lỗi MkDocs, checkout đúng repository/commit rồi chạy:

```bash
npx @techdocs/cli serve
```

Lệnh này mở preview Backstage cùng documentation engine. Thông thường preview app chạy ở port `3000`, engine server ở port `8000`. Nếu chỉ muốn dùng preview server của engine:

```bash
npx @techdocs/cli serve:raw
```

Các tùy chọn hữu ích:

```bash
# Xóa build cache của engine khi preview
npx @techdocs/cli serve --parameter-clean

# Coi warning MkDocs là lỗi để phát hiện sớm
npx @techdocs/cli serve --parameter-strict

# In log chi tiết hơn
npx @techdocs/cli serve --verbose
```

`--parameter-clean` hữu ích khi nghi ngờ cache preview của engine làm nội dung không cập nhật. `--parameter-strict` giúp biến warning thành build failure để sửa trước khi publish. Các option cũ có tiền tố `--mkdocs-` đã deprecated; ưu tiên option mới theo CLI reference của phiên bản đang cài.

Nếu lỗi chỉ xuất hiện trong CI, hãy dùng cùng commit, cùng engine, cùng CLI version và cùng plugin dependencies để tái hiện. Một build local bằng môi trường khác không đủ chứng minh pipeline sẽ chạy thành công.

## 12. Kiểm tra output sau Generate

Trước khi publish, xác nhận thư mục output đúng:

```text
site/
├── index.html
├── architecture/
│   └── index.html
├── assets/
└── techdocs_metadata.json
```

Đây là cấu trúc minh họa; output thực tế phụ thuộc navigation và engine. Kiểm tra:

- `site/index.html` tồn tại và có nội dung.
- Các trang đã khai báo trong `nav` được generate.
- Hình ảnh, CSS và asset cần thiết nằm trong output.
- `techdocs_metadata.json` được tạo bởi TechDocs CLI/container.
- Không có secret hoặc file build nội bộ không nên publish.
- Site preview đúng tại commit dự kiến.

TechDocs cần output format cùng metadata của CLI/container. Không tự tạo `techdocs_metadata.json`, không copy metadata cũ vào output mới và không sửa tay HTML trong `site/`.

## 13. Lỗi Publish: sai publisher, bucket hoặc container

Lệnh publish phải khớp với publisher của Backstage:

```bash
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site
```

Kiểm tra các giá trị:

| Tham số | Điều cần khớp |
| --- | --- |
| `--publisher-type` | `techdocs.publisher.type` ở backend, ví dụ `awsS3`, `googleGcs`, `azureBlobStorage` |
| `--storage-name` | S3/GCS bucket hoặc Azure container đúng môi trường |
| `--entity` | Entity reference đúng `namespace/kind/name` |
| `--directory` | Thư mục output vừa generate, thường `./site` |
| Bucket root path | Prefix tùy chỉnh trong CLI và backend phải giống nhau |

Nếu CI publish vào bucket `techdocs-staging` nhưng backend đọc `techdocs-production`, pipeline vẫn có thể xanh nhưng Reader không tìm thấy site mới. So sánh app config runtime với biến môi trường/secret/variable thực tế của pipeline, không chỉ so sánh file config trong repository.

## 14. Lỗi xác thực và quyền storage

CI publisher cần quyền ghi; `techdocs-backend` cần quyền đọc. Không nên dùng một credential admin cho cả hai.

| Lỗi | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| `AccessDenied` / HTTP 403 khi publish | CI identity thiếu quyền ghi object | IAM role, bucket policy, OIDC trust và prefix |
| Không thể đọc bucket/container | Backend identity thiếu quyền read | Role/managed identity và storage policy |
| S3 KMS encryption error | Bucket yêu cầu SSE-KMS nhưng publisher chưa cấu hình hoặc role thiếu KMS permission | `sse`, KMS key policy và quyền encrypt/decrypt |
| Bucket không tồn tại | Sai tên hoặc sai account/region | `bucketName`, account ID, region và account credentials |
| Azure authentication fail | Account name/key hoặc service principal sai | `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` và container |
| GCS permission denied | Service account không có quyền object phù hợp | Workload identity/service account và bucket IAM |
| Private Docker image pull fail | Generator image registry cần auth | `docker login` hoặc `techdocs.generator.pullOptions` |

Khi chạy qua proxy, kiểm tra `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`. TechDocs CLI hỗ trợ route publish qua proxy với `NODE_USE_ENV_PROXY=1` cùng các biến proxy phù hợp. Đảm bảo host storage không bị đưa nhầm vào `NO_PROXY` hoặc bị proxy chặn.

Không đưa access key hoặc secret vào command line có thể bị lưu trong shell history. Ưu tiên OIDC/workload identity, environment injection an toàn hoặc credential provider của cloud SDK.

## 15. Sai entity path và vấn đề chữ hoa/thường

TechDocs lưu site theo entity triplet:

```text
namespace/kind/name/<files>
```

Ví dụ:

```text
default/Component/payments-api/index.html
```

Các lỗi thường gặp:

- Dùng sai thứ tự `kind/namespace/name` thay vì `namespace/kind/name`.
- Quên namespace và không dùng `default` khi entity không khai báo namespace.
- Publish `default/component/payments-api` trong một môi trường legacy nhưng backend đang tìm path có casing cũ.
- Dùng `payments-api` trong Catalog nhưng publish site cho `payment-api`.
- Pipeline monorepo hardcode cùng entity reference cho nhiều thư mục source.
- CLI và backend dùng bucket root path khác nhau.

Giữ entity reference thống nhất với Catalog descriptor. Tài liệu CLI vẫn yêu cầu truyền `--entity` đúng triplet và lưu ý giá trị này phân biệt chữ hoa/thường. Từ TechDocs `v0.11.0`, URL truy cập Reader hỗ trợ case-insensitive triplet path theo Catalog; tuy nhiên, hệ thống cũ có thể đã lưu object theo path có casing cũ.

### Nâng cấp từ storage path legacy

Nếu nâng cấp từ TechDocs trước `v0.11.0` và site cũ nằm trong external storage theo triplet có phân biệt hoa/thường, có thể cần migration CLI để copy object sang path lowercase tương ứng:

```bash
techdocs-cli migrate \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --verbose
```

Chỉ dùng migration khi đang nâng cấp hệ thống có dữ liệu legacy; không chạy chỉ vì một entity mới trả 404. Sao lưu/kiểm kê storage trước và kiểm tra hướng dẫn của đúng phiên bản. Sau khi xác nhận site mới truy cập được, tùy chọn `--removeOriginal` sẽ xóa path gốc khi migrate; đây là thao tác phá hủy, chỉ chạy sau khi đã có backup và kế hoạch rollback.

Cấu hình `techdocs.legacyUseCaseSensitiveTripletPaths: true` có thể tạm giữ hành vi cũ khi chưa thể migration, nhưng đây không phải lựa chọn lâu dài được khuyến nghị.

## 16. Reader trả 404, 403 hoặc 5xx

Khi site đã được generate và publish, điều tra backend theo mã lỗi:

| Kết quả | Ý nghĩa có thể | Hướng điều tra |
| --- | --- | --- |
| `404 Not Found` | Site/object không tồn tại ở path backend đang đọc | Entity triplet, bucket root path, publisher type, pipeline publish |
| `403 Forbidden` | Backend identity không có quyền đọc object | IAM/storage ACL, account/region, KMS decrypt permission |
| `5xx` | Backend, SDK, storage network hoặc cache service lỗi | Backend logs, storage status, proxy, timeout và cache store |
| Chỉ một pod trả lỗi | Các pod dùng config/identity hoặc local filesystem khác nhau | So sánh config rollout, service account và shared storage |
| HTML tải nhưng asset 404 | Relative path/base path hoặc publish thiếu asset | Kiểm tra `site/`, MkDocs base URL và object path |

TechDocs Reader gọi `techdocs-backend`; không nên để frontend truy cập trực tiếp bucket private chỉ để né lỗi backend. Backend là lớp tập trung để đọc storage và áp dụng cách phục vụ nội dung của TechDocs.

## 17. Nội dung cũ dù pipeline báo thành công

Khi Reader vẫn hiển thị bản cũ, đừng bắt đầu bằng việc xóa cache. Trước tiên xác minh site canonical trong storage có thật sự là bản mới hay không.

### Bước 1: xác minh pipeline mới nhất

- Workflow có chạy khi file `docs/**`, `mkdocs.yml` hoặc descriptor thay đổi không?
- Job chạy trên branch/commit đã merge hay branch cũ?
- Có workflow run mới hơn hoàn tất sau run hiện tại không?
- Source directory và entity reference có đúng repository/component không?

### Bước 2: xác minh Generate

- Output có chứa nội dung mới không?
- `techdocs_metadata.json` được tạo trong chính lần generate này không?
- Pipeline có tái sử dụng `site/` hoặc metadata từ artifact cũ không?
- Có dùng `--etag` cố định/không đổi dù source thực tế thay đổi không?

### Bước 3: xác minh Publish

- Publish có dùng đúng bucket/container và entity triplet không?
- Object trong storage có timestamp/metadata mới không?
- `--skip-if-unchanged` có bỏ upload vì etag local và remote giống nhau không?
- Có workflow cũ chạy song song publish sau workflow mới và ghi đè site không?

### Bước 4: xác minh Backend và cache

- Backend có đọc đúng publisher/bucket/root path không?
- `techdocs-backend` có đọc được metadata mới từ storage không?
- Cache store có hoạt động và metadata canonical có được so sánh đúng không?
- Nếu có CDN/reverse proxy bên ngoài, cache policy có giữ HTML/assets cũ không?

### Bước 5: xác minh Reader

- Reader đang mở đúng entity reference không?
- Link Docs có trỏ tới entity cũ hoặc entity cùng tên ở namespace khác không?
- Mở trang khác hoặc một asset vừa thay đổi để phân biệt stale HTML với stale asset.

Nếu storage vẫn chứa bản cũ, lỗi nằm trước cache: sửa CI trigger, source, output, entity path hoặc publish. Xóa cache không thể tạo ra site mới nếu site chưa được publish.

## 18. `--skip-if-unchanged` và etag gây nhầm lẫn

TechDocs CLI generate tạo content hash/etag trong `techdocs_metadata.json`. Khi publish với `--skip-if-unchanged`, CLI so sánh etag local với remote và bỏ qua upload nếu giống nhau.

Ví dụ:

```bash
techdocs-cli generate --source-dir . --output-dir ./site

techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
```

Nếu nội dung tài liệu đã thay đổi nhưng pipeline dùng lại `site/` hoặc `techdocs_metadata.json` từ artifact cũ, etag có thể không phản ánh source mới. Hãy generate lại từ source checkout sạch và xác minh output trước khi publish. Nếu đang điều tra, có thể chạy publish không kèm `--skip-if-unchanged` sau khi đã xác nhận output đúng; không xóa site remote một cách tùy tiện.

Nếu truyền `--etag` thủ công, đảm bảo giá trị đó thay đổi mỗi khi source tài liệu thay đổi. Trong đa số pipeline, dùng content hash tự động giúp tránh lỗi quản lý etag thủ công.

## 19. Cache TechDocs và cache ngoài

TechDocs hỗ trợ cache asset khi dùng external publisher. Cấu hình `techdocs.cache` yêu cầu `backend.cache` có cache store hợp lệ. Ví dụ:

```yaml
backend:
  cache:
    store: redis
    connection: ${REDIS_URL}

techdocs:
  cache:
    ttl: 3600000
    readTimeout: 1000
```

`ttl` tính bằng milliseconds. TechDocs frontend tự invalidation bằng cách so sánh build time trong metadata cache với metadata canonical trong storage; vì vậy TTL dài không nhất thiết đồng nghĩa người dùng luôn thấy bản cũ. `readTimeout` là thời gian backend chờ cache store trước khi tiếp tục như thể cache miss; mặc định được tài liệu cấu hình nêu là 1000 ms.

Khi nghi ngờ cache:

1. Xác minh object/metadata canonical trong storage đã mới.
2. Kiểm tra backend cache store có kết nối được không.
3. Kiểm tra `techdocs.cache.ttl` và `readTimeout`.
4. So sánh metadata build time/etag mà Reader nhận với storage.
5. Kiểm tra CDN/reverse proxy/browser cache nếu tổ chức đặt thêm lớp ngoài TechDocs.

Không giảm TTL hoặc tắt cache ngay trên production chỉ dựa vào một lần mở trang cũ. Đo latency và xác định cache layer nào đang trả dữ liệu cũ trước khi thay đổi.

## 20. PlantUML, HTML và nội dung bị loại bỏ vì bảo mật

Một số nội dung có thể build thành công nhưng không render như kỳ vọng vì TechDocs giới hạn HTML/JavaScript để bảo vệ người đọc.

Ví dụ PlantUML `svg_object` tạo HTML `<object>` và không được TechDocs cho phép vì có thể mở đường cho nội dung độc hại. Hãy dùng `svg_inline` thay thế:

```yaml
markdown_extensions:
  - plantuml_markdown:
      server: http://plantuml.internal
      format: svg_inline
```

Đây là ví dụ minh họa; cấu hình server và extension phải khớp môi trường. Không cố bật HTML object hoặc JavaScript tùy ý để vượt qua cơ chế bảo vệ của TechDocs Reader.

TechDocs cũng kiểm soát MkDocs plugin và Markdown extension. Nếu một extension bị loại bỏ, kiểm tra warning trong generator log và allowlist trước khi kết luận Reader có lỗi.

## 21. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có khả năng cao | Kiểm tra đầu tiên |
| --- | --- | --- |
| Không thấy Docs tab hoặc site | Thiếu annotation/TechDocs frontend hoặc entity chưa có docs | Catalog entity và `backstage.io/techdocs-ref` |
| `Config file mkdocs.yml does not exist` | Sai source directory hoặc thiếu file | `--source-dir`, repository tree |
| Documentation not found khi prepare | `.gitattributes export-ignore` loại source hoặc URL reader không lấy đủ file | `.gitattributes`, SCM integration |
| MkDocs báo file trong nav không tồn tại | `nav` sai hoặc file bị đổi tên | `mkdocs.yml`, `docs/` |
| Plugin không hoạt động dù build xanh | Plugin bị TechDocs loại khỏi allowlist | Generator warnings và plugin config |
| Local preview không nhận thay đổi | Docker image local cũ hoặc preview cache | Pull image, `--parameter-clean` |
| CI generate pass nhưng publish fail | Credential/storage/publisher mismatch | IAM, bucket/container, publisher type |
| Publish pass nhưng Reader 404 | Sai entity triplet hoặc bucket root path | `--entity`, backend publisher config |
| Reader 403 | Backend thiếu quyền đọc hoặc KMS decrypt | Runtime identity và storage policy |
| Chỉ một pod đọc được docs | Local filesystem/config/identity không đồng nhất | Pod config và shared storage |
| Trang có HTML nhưng ảnh 404 | Asset path sai hoặc publish thiếu file | Output tree và relative links |
| Pipeline xanh nhưng nội dung cũ | Sai branch, skip etag, workflow race hoặc publish nhầm entity | Commit SHA, etag, object timestamp |
| Chỉ sau nâng cấp mới 404 | Legacy case-sensitive storage paths hoặc thay đổi MkDocs behavior | Version, triplet migration, nav/index.md |
| Build fail ở symlink | Symlink ra ngoài source tree | `find`/repository symlink target |
| PlantUML không hiện | Dùng `svg_object` hoặc extension không được phép | `format: svg_inline`, plugin allowlist |

## 22. Quy trình phục hồi an toàn

Khi đã xác định nguyên nhân, phục hồi theo phạm vi nhỏ nhất:

1. Sửa descriptor, Markdown hoặc MkDocs config trong source repository.
2. Chạy preview/build trên đúng commit để xác nhận lỗi đã hết.
3. Chạy pipeline generate và kiểm tra output/metadata.
4. Publish lại đúng entity và storage path.
5. Xác nhận object mới có trong storage.
6. Mở Docs qua Backstage và kiểm tra Reader.
7. Theo dõi backend log, pipeline log và cache behavior sau publish.

Nếu publish nhầm entity hoặc bucket, sửa mapping trước rồi publish đúng site. Nếu build mới bị lỗi nhưng site cũ vẫn hợp lệ, giữ site cũ cho tới khi bản mới được xác minh; không xóa toàn bộ prefix để “làm sạch” trừ khi có kế hoạch rollback/restore rõ ràng.

Khi nâng cấp TechDocs storage path legacy, backup bucket và chạy migration theo tài liệu CLI trước. `--removeOriginal` là thao tác xóa file nguồn sau migration; chỉ dùng sau khi xác nhận bản lowercase đã truy cập được và backup đầy đủ.

## 23. Bài thực hành

Tạo một môi trường thử nghiệm với Component `payments-api`, sau đó mô phỏng và xử lý các lỗi sau:

1. Bỏ `mkdocs.yml` khỏi source directory; chạy `npx @techdocs/cli serve` và đọc lỗi config missing.
2. Thêm một đường dẫn file không tồn tại vào `nav`; chạy `techdocs-cli generate` và sửa navigation.
3. Đặt một rule `export-ignore` cho `docs/**` trong branch thử nghiệm; xác nhận backend/source archive có thể thiếu tài liệu rồi loại bỏ rule.
4. Khai báo plugin MkDocs không nằm trong allowlist; quan sát warning và quyết định có cần cài/allowlist sau khi review không.
5. Publish với entity reference sai; xác nhận site nằm ở path khác và Reader không tìm thấy.
6. Dùng credential chỉ có quyền đọc để publish; xác nhận lỗi permission rồi cấp quyền write đúng prefix cho CI role.
7. Thay đổi Markdown, chạy generate mới và publish với `--skip-if-unchanged`; kiểm tra etag/output.
8. Tạo hai workflow chạy đồng thời cho cùng entity; kiểm tra concurrency để build cũ không ghi đè bản mới.
9. Nếu có cache external, kiểm tra metadata canonical, TTL và cache store trước khi thay đổi cache config.
10. Khôi phục source/config đúng và xác nhận Reader hiển thị nội dung mới qua `techdocs-backend`.

Bảng ghi nhận kết quả:

| Tình huống | Dấu hiệu quan sát | Nguyên nhân xác định | Cách sửa |
| --- | --- | --- | --- |
| Thiếu MkDocs config | ... | ... | ... |
| Nav trỏ file sai | ... | ... | ... |
| Source bị export-ignore | ... | ... | ... |
| Plugin bị loại | ... | ... | ... |
| Publish sai entity | ... | ... | ... |
| Storage permission fail | ... | ... | ... |
| Nội dung cũ sau publish | ... | ... | ... |
| Cache/Reader stale | ... | ... | ... |

## 24. Checklist production

Trước khi kết luận một sự cố TechDocs đã được xử lý, hãy xác nhận:

- [ ] Đã xác định `builder` là `local` hay `external` và hiểu đúng luồng tương ứng.
- [ ] Catalog entity tồn tại và `backstage.io/techdocs-ref` trỏ đúng source.
- [ ] Entity reference dùng đúng namespace/kind/name và đúng casing theo storage/version.
- [ ] Source archive/checkout chứa `mkdocs.yml`, docs, asset và file cần thiết; không bị `export-ignore` loại bỏ.
- [ ] `--source-dir`, `docs_dir`, `nav` và relative links đúng.
- [ ] Có `docs/index.md`; không phụ thuộc legacy README fallback.
- [ ] Symlink nằm trong source tree.
- [ ] Engine, Docker image, MkDocs, `techdocs-core` và plugin versions tương thích giữa CI/local.
- [ ] Plugin/extension bị loại đã được xác minh; chỉ mở allowlist sau khi audit.
- [ ] Generate tạo site hợp lệ và `techdocs_metadata.json` mới.
- [ ] Publish dùng đúng publisher type, bucket/container, root path, entity và output directory.
- [ ] CI identity có quyền ghi; backend identity có quyền đọc và quyền KMS cần thiết.
- [ ] Nếu dùng `--skip-if-unchanged`, etag được tạo từ output mới và không tái sử dụng artifact cũ.
- [ ] Không có workflow cũ ghi đè bản mới; concurrency được cấu hình theo entity.
- [ ] Backend đọc đúng storage và Reader gọi đúng entity.
- [ ] Cache được kiểm tra sau khi xác nhận dữ liệu canonical trong storage đã mới.
- [ ] Đã kiểm tra CDN/proxy nếu có lớp cache ngoài Backstage.
- [ ] Migration case-sensitive paths có backup và không chạy `--removeOriginal` trước khi xác minh.
- [ ] Log và ticket không chứa credential, token hoặc dữ liệu nhạy cảm.
- [ ] Có pipeline run, commit SHA, entity reference và storage path để truy vết lần publish.

Người học hoàn thành chủ đề **Vận hành TechDocs — Chẩn đoán lỗi build, publish, đường dẫn và nội dung cũ** khi có thể khoanh vùng lỗi theo từng giai đoạn, tái hiện build bằng TechDocs CLI, kiểm tra output, xác minh publisher/storage/entity path, đọc lỗi backend và phân biệt dữ liệu canonical với cache. Mục tiêu là giúp **DEVOPS_BACKSTAGE** vận hành TechDocs có thể chẩn đoán, phục hồi an toàn và tránh xóa cache hoặc dữ liệu khi chưa xác định nguyên nhân.

## Tài liệu tham khảo

- [Backstage — Troubleshooting TechDocs](https://backstage.io/docs/features/techdocs/troubleshooting/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/)
