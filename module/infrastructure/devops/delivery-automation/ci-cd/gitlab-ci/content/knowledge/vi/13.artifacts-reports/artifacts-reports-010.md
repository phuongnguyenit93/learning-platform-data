# Xử lý artifact hết hạn, thiếu hoặc không đúng lần dựng

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Artifact lưu đầu ra của job để người dùng tải xuống hoặc job khác sử dụng, ví dụ binary, gói cài đặt, thư mục build và báo cáo kiểm thử. Khi artifact hết hạn, không được upload hoặc job downstream tải nhầm artifact từ lần build khác, pipeline có thể thất bại hoặc phát hành sai phiên bản. Việc xử lý cần xác định đúng job tạo artifact, pipeline/ref/commit nguồn, đường dẫn đầu ra, thời hạn lưu và quan hệ tải artifact giữa các job.

Sau bài học, người học có thể cấu hình thời hạn artifact, phân biệt artifact hết hạn với artifact chưa từng được tạo, chẩn đoán lỗi upload/download, bảo đảm job downstream nhận đúng đầu ra của lần build hiện tại và chọn chính sách lưu trữ phù hợp với vòng đời phát hành.

## 1. Artifact được tạo và sử dụng như thế nào?

Khi job hoàn tất, GitLab Runner thu thập các đường dẫn được khai báo trong `artifacts:paths` và upload chúng lên GitLab. Artifact được gắn với job tạo ra nó và thuộc về pipeline tương ứng. Job khác có thể tải artifact đó theo thứ tự stage mặc định, `dependencies` hoặc `needs`.

```mermaid
flowchart TD
    A[Job build chạy script] --> B[Tạo file trong CI_PROJECT_DIR]
    B --> C[Runner thu thập artifacts:paths]
    C --> D{Có file khớp đường dẫn?}
    D -- Không --> E[Warning: no matching files]
    D -- Có --> F[Upload artifact lên GitLab]
    F --> G[GitLab lưu theo retention policy]
    G --> H[Job downstream tải artifact]
    G --> I[Người dùng tải artifact]
    G --> J[Artifact hết hạn hoặc bị xóa]
```

Ví dụ job build tạo thư mục `dist/`:

```yaml
build-app:
  stage: build
  script:
    - npm ci
    - npm run build
    - test -d dist
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week
```

`paths` xác định nội dung cần upload; `name` đặt tên gói artifact dễ nhận biết; `expire_in` quy định thời gian lưu tính từ lúc artifact được upload. Đường dẫn trong `artifacts:paths` được tính tương đối từ thư mục project (`CI_PROJECT_DIR`), không phụ thuộc thư mục hiện tại mà script đã `cd` đến.

## 2. Artifact hết hạn và chính sách lưu trữ

### `expire_in`

`artifacts:expire_in` cho phép đặt thời hạn lưu riêng cho artifact của job. Ví dụ:

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 3 days
```

Các giá trị thường dùng gồm `30 minutes`, `2 hours`, `3 days`, `1 week` hoặc `1 month`. Chọn thời hạn theo mục đích:

| Loại artifact | Thời hạn tham khảo | Lý do |
| --- | --- | --- |
| Log và báo cáo kiểm thử tạm thời | Vài ngày | Dùng để điều tra lỗi gần thời điểm chạy |
| Artifact build của branch phát triển | Vài ngày đến một tuần | Phục vụ kiểm thử và review ngắn hạn |
| Gói dùng cho kiểm thử chấp nhận | Theo thời gian của đợt kiểm thử | Cần đủ thời gian để QA và stakeholder xác nhận |
| Gói phát hành chính thức | Theo chính sách phát hành và lưu trữ | Có thể cần giữ lâu để tái triển khai hoặc audit |

Nếu job không khai báo `expire_in`, GitLab áp dụng thời hạn mặc định được cấu hình ở cấp instance. Giá trị mặc định có thể khác giữa các GitLab instance. Quản trị viên cũng có thể cấu hình giới hạn kích thước artifact và chính sách lưu trữ.

### Giữ artifact của pipeline thành công gần nhất

GitLab có tùy chọn giữ artifact của pipeline thành công mới nhất trên mỗi ref. Khi tùy chọn này được bật, artifact thuộc pipeline thành công mới nhất của branch/tag có thể được giữ lại bất kể `expire_in`. Sau khi có pipeline thành công mới hơn trên cùng ref, artifact của pipeline thành công trước đó có thể trở lại chịu thời hạn hết hạn đã khai báo.

Điều này hữu ích khi muốn giữ artifact mới nhất để tải hoặc triển khai, nhưng cần hiểu tác động đến dung lượng lưu trữ. Nếu nhiều branch tồn tại lâu và mỗi branch đều có pipeline thành công gần nhất, GitLab có thể giữ artifact của nhiều ref. Việc đặt `expire_in` ngắn không nhất thiết làm artifact mới nhất biến mất ngay.

Tùy chọn giữ artifact mới nhất được quản lý trong cài đặt CI/CD của project hoặc theo chính sách GitLab đang dùng. Hãy kiểm tra cấu hình thực tế trước khi kết luận artifact chưa hết hạn do `expire_in` bị bỏ qua.

### Giữ artifact thủ công

Giao diện GitLab có thể cung cấp thao tác **Keep** cho artifact chưa hết hạn hoặc artifact có thể được giữ thủ công theo quyền và phiên bản. Thao tác này hữu ích khi cần giữ một đầu ra để review hoặc điều tra. Không nên dựa vào việc giữ thủ công như một chính sách lưu trữ lâu dài cho mọi lần build; hãy dùng registry hoặc hệ thống lưu trữ phát hành phù hợp nếu cần lưu lâu dài.

### Artifact hết hạn có thể được khôi phục không?

Khi artifact đã bị xóa theo retention policy, GitLab không thể tải lại từ job đó. Nếu cần đầu ra, phải tạo lại từ đúng commit/ref và cấu hình tương ứng, hoặc lấy từ registry/kho lưu trữ khác nếu trước đó đã phát hành bản sao. Việc chạy lại pipeline trên branch hiện tại có thể tạo ra đầu ra mới, nhưng không tự bảo đảm giống hệt artifact cũ nếu dependency, image hoặc môi trường build đã thay đổi.

Với binary hoặc gói phát hành cần tái lập, hãy lưu kèm commit SHA, version, checksum, build metadata và thông tin dependency. Nếu cần giữ lâu, publish gói vào package registry hoặc container registry thay vì chỉ dựa vào artifact ngắn hạn.

## 3. Artifact bị thiếu: kiểm tra từ job tạo ra

Artifact bị thiếu thường bắt nguồn từ việc job không tạo ra file, đường dẫn khai báo sai hoặc Runner không thể upload. Hãy bắt đầu từ job producer — job được kỳ vọng tạo artifact.

### Đường dẫn không tồn tại hoặc không khớp

Một số nguyên nhân thường gặp:

- Script ghi output vào `build/` nhưng `artifacts:paths` lại khai báo `dist/`.
- Script chạy ở thư mục khác và tạo file ngoài `CI_PROJECT_DIR`.
- Sai chữ hoa/thường trong tên file, đặc biệt trên Linux filesystem phân biệt chữ hoa/thường.
- Tệp chỉ được tạo khi một điều kiện hoặc test thành công, nhưng job kết thúc trước bước đó.
- Dùng đường dẫn tuyệt đối trong `artifacts:paths` thay vì đường dẫn tương đối từ project directory.
- File được tạo trong container/service riêng hoặc một thư mục không nằm trong workspace mà Runner thu thập.

Thêm bước kiểm tra ngay trước khi job kết thúc:

```yaml
build-app:
  script:
    - npm ci
    - npm run build
    - echo "Project directory: $CI_PROJECT_DIR"
    - pwd
    - find "$CI_PROJECT_DIR/dist" -maxdepth 2 -type f
    - test -f "$CI_PROJECT_DIR/dist/app.js"
  artifacts:
    paths:
      - dist/
```

Nếu `find` hoặc `test` thất bại, sửa bước build hoặc đường dẫn trước khi điều tra phần upload. Không dùng `artifacts:paths` để trỏ tới file mà job không tạo ra.

### Cảnh báo `no matching files`

Nếu log Runner báo không tìm thấy file khớp `artifacts:paths`, hãy xem đó là dấu hiệu đường dẫn hoặc nội dung đầu ra không đúng. Runner có thể vẫn kết thúc job với trạng thái thành công trong một số trường hợp dù cảnh báo upload artifact xuất hiện; do đó, cần kiểm tra log upload và xác minh artifact thực sự có trên trang job, không chỉ nhìn trạng thái `success`.

Kiểm tra lần lượt:

1. Job có chạy đến lệnh tạo output không?
2. Output có nằm dưới `CI_PROJECT_DIR` không?
3. Tên thư mục/file có đúng chữ hoa/thường không?
4. Glob pattern có khớp với cấu trúc thực tế không?
5. `artifacts:paths` có bị ghi đè bởi cấu hình YAML dùng chung hoặc `extends` không?

### Job thất bại nhưng không có artifact

Mặc định, artifact thường chỉ được upload khi job thành công (`when: on_success`). Nếu muốn lưu log hoặc báo cáo khi test thất bại, dùng `when: always` hoặc `when: on_failure` tùy mục đích:

```yaml
test-app:
  script:
    - npm test -- --reporter junit
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
      - reports/debug-summary.txt
    expire_in: 3 days
```

`when: always` giúp thu thập artifact dù job thành công hay thất bại, nhưng không bảo đảm upload khi job bị timeout hoặc runner bị dừng đột ngột trước bước thu thập. Đảm bảo báo cáo được tạo trước khi job kết thúc. Không lưu secrets hoặc dump toàn bộ môi trường vào báo cáo debug.

## 4. Artifact upload thất bại dù file tồn tại

Nếu file có trong workspace nhưng upload không thành công, kiểm tra các nguyên nhân hạ tầng và chính sách:

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Upload bị từ chối do kích thước | File hoặc tổng artifact vượt giới hạn cấu hình | Kiểm tra kích thước file, project limit và instance limit |
| Upload timeout hoặc lỗi mạng | Runner không kết nối ổn định tới GitLab hoặc object storage | Kiểm tra log Runner, proxy, DNS, TLS và dịch vụ lưu trữ |
| Lỗi quyền hoặc xác thực | Runner/job không thể upload theo cấu hình hiện tại | Kiểm tra Runner registration, token và cấu hình artifact storage |
| Disk đầy trước khi upload | Workspace hoặc vùng tạm của Runner hết dung lượng | Kiểm tra dung lượng host/node và dọn dữ liệu theo chính sách |
| Artifact có dung lượng bằng 0 hoặc thiếu file | Script tạo output rỗng hoặc file bị xóa trước bước upload | Kiểm tra `after_script`, cleanup và thứ tự lệnh |

`after_script` chạy trước khi Runner thu thập artifact. Nếu `after_script` xóa thư mục output, artifact có thể bị thiếu dù `script` đã tạo file thành công. Hãy kiểm tra cả `script` và `after_script` khi file biến mất ở cuối job.

## 5. Artifact không đúng lần build

Một trong những lỗi nguy hiểm nhất là job downstream tải được artifact nhưng artifact thuộc pipeline, branch hoặc commit khác với điều mà người thiết kế mong đợi. Lỗi này có thể không làm pipeline thất bại; nó có thể dẫn đến kiểm thử hoặc phát hành nhầm binary.

### Dùng đúng job trong cùng pipeline

Với pipeline dùng `stages` thông thường, job có thể tải artifact từ các stage trước. Có thể giới hạn nguồn bằng `dependencies`. Khi dùng DAG với `needs`, job chỉ tải artifact từ những job được khai báo trong `needs` và cho phép tải.

Ví dụ:

```yaml
stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  script:
    - ./build.sh
  artifacts:
    paths:
      - dist/

test-app:
  stage: test
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./test.sh dist/

deploy-app:
  stage: deploy
  needs:
    - job: build-app
      artifacts: true
    - job: test-app
      artifacts: false
  script:
    - ./deploy.sh dist/
```

`test-app` và `deploy-app` nhận artifact từ `build-app` trong cùng pipeline. Job deploy cũng chờ test hoàn tất nhưng không tải artifact của job test. Cách này làm rõ cả dependency lẫn nguồn dữ liệu.

Nếu dùng `dependencies`, hãy chỉ định đúng job producer và bảo đảm producer nằm ở stage trước. Không kết hợp `dependencies` và `needs` trong cùng một job; với DAG, dùng `needs:artifacts` để chọn artifact.

### Đừng nhầm artifact với cache

Artifact là đầu ra gắn với job/pipeline, có thể dùng làm đầu vào cho job sau hoặc tải về. Cache là cơ chế tái sử dụng dữ liệu để tăng tốc, ví dụ dependency đã tải. Cache có thể được chia sẻ theo key, hết hạn hoặc bị thay thế; nó không phải bảo đảm rằng job đang dùng đúng binary được build trong pipeline hiện tại.

Không lấy binary phát hành từ cache. Hãy tải artifact của đúng job hoặc lấy gói đã publish theo version/digest xác định.

### Truy xuất artifact từ pipeline khác

Khi dùng `needs:project`, GitLab lấy artifact từ job thành công mới nhất trên ref được chỉ định trong project khác hoặc cùng project theo cấu hình. Cơ chế này không nhất thiết đợi pipeline đang chạy hiện tại hoàn tất; vì vậy, nếu có pipeline mới hơn hoặc nhiều pipeline cùng ref, job có thể lấy artifact của một lần chạy khác với lần mà người thiết kế dự kiến.

Với parent-child pipeline, `needs:pipeline:job` cho phép job con lấy artifact từ job cụ thể trong pipeline hierarchy theo pipeline ID. Cách này phù hợp hơn khi cần ràng buộc dữ liệu với đúng lần chạy cha. Hãy chọn cơ chế dựa trên việc cần “bản thành công mới nhất của ref” hay “đầu ra của chính pipeline này”.

Khi truy xuất cross-pipeline, lưu metadata của nguồn artifact như project, pipeline ID, job, ref và commit SHA. Không chỉ dựa vào tên file `app.zip` vì nhiều pipeline có thể tạo file cùng tên.

## 6. Xác minh artifact thuộc đúng commit

Đặt tên artifact có thông tin commit/ref giúp người vận hành nhận diện đầu ra:

```yaml
build-app:
  script:
    - ./build.sh
    - printf '%s\n' "$CI_COMMIT_SHA" > dist/BUILD_COMMIT.txt
  artifacts:
    name: "app-$CI_COMMIT_REF_SLUG-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 1 week
```

File `BUILD_COMMIT.txt` ghi commit nguồn bên trong artifact. Job downstream có thể xác minh trước khi test hoặc deploy:

```yaml
deploy-app:
  needs:
    - job: build-app
      artifacts: true
  script:
    - test -f dist/BUILD_COMMIT.txt
    - test "$(cat dist/BUILD_COMMIT.txt)" = "$CI_COMMIT_SHA"
    - ./deploy.sh dist/
```

Ví dụ dùng shell POSIX. Nếu job tải artifact từ pipeline khác, `CI_COMMIT_SHA` của job nhận có thể khác nguồn artifact; khi đó so sánh với commit SHA được truyền rõ từ pipeline nguồn hoặc metadata đã xác minh, không so với SHA của pipeline nhận một cách máy móc.

Đối với gói phát hành, nên tạo checksum:

```bash
sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
sha256sum -c dist/app.tar.gz.sha256
```

Checksum giúp phát hiện file bị thay đổi hoặc tải sai trong quá trình truyền. Nó không tự chứng minh nguồn phát hành đáng tin cậy nếu cả file và checksum đều đến từ cùng một nguồn không được xác minh. Với phát hành quan trọng, ký artifact hoặc image bằng khóa được quản lý an toàn và xác minh chữ ký trước khi triển khai.

## 7. Giảm nguy cơ artifact hết hạn trước khi job dùng

Artifact có thể hết hạn trước khi job downstream bắt đầu nếu thời gian chờ dài, pipeline bị trì hoãn hoặc job thủ công chờ phê duyệt quá lâu. Hãy tính thời gian từ lúc producer upload đến lúc consumer thực sự tải artifact.

Ví dụ một job deploy manual có thể chờ vài ngày. Nếu artifact chỉ được giữ một giờ, người vận hành có thể không tải được gói khi nhấn Play. Với luồng phát hành có approval, chọn retention dài hơn thời gian chờ dự kiến hoặc publish package/image vào registry có chính sách lưu trữ riêng.

```yaml
build-release:
  stage: build
  script:
    - ./build-release.sh
  artifacts:
    paths:
      - release/
    expire_in: 14 days

deploy-production:
  stage: deploy
  when: manual
  needs:
    - job: build-release
      artifacts: true
  environment:
    name: production
  script:
    - ./deploy.sh release/
```

Thời hạn 14 ngày chỉ là ví dụ. Hãy phối hợp với thời gian phê duyệt và chính sách lưu trữ của tổ chức. Nếu gói phải tồn tại lâu hơn, không nên phụ thuộc vào artifact tạm thời của pipeline.

## 8. Quy trình chẩn đoán artifact hết hạn, thiếu hoặc sai

Thực hiện theo thứ tự sau:

1. **Xác định job producer.** Tìm job được kỳ vọng tạo file và xác nhận job đã chạy đến bước build.
2. **Xác nhận đầu ra tại workspace.** Kiểm tra `pwd`, `CI_PROJECT_DIR`, file và kích thước trước khi kết thúc job.
3. **Kiểm tra upload.** Đọc log Runner để xác nhận artifact đã được thu thập và upload; tìm cảnh báo `no matching files`, lỗi kích thước hoặc lỗi storage.
4. **Kiểm tra retention.** Xem `expire_in`, thời điểm upload, cài đặt giữ pipeline thành công mới nhất và thao tác Keep.
5. **Xác định nguồn consumer.** Kiểm tra `needs`, `dependencies`, `needs:project` hoặc `needs:pipeline:job` để biết job tải từ đâu.
6. **Đối chiếu pipeline/ref/commit.** So sánh pipeline ID, job ID, ref, commit SHA và metadata trong artifact.
7. **Kiểm tra dung lượng và quyền.** Nếu upload/download thất bại, xem giới hạn kích thước, object storage, quyền truy cập và log Runner.
8. **Tạo lại hoặc phát hành lại có kiểm soát.** Nếu artifact đã hết hạn, build lại từ commit xác định hoặc lấy bản đã publish; không dùng một artifact bất kỳ chỉ vì tên file giống nhau.

| Triệu chứng | Nguyên nhân có thể | Hành động đầu tiên |
| --- | --- | --- |
| Downstream báo không tải được artifact | Artifact hết hạn, producer không upload hoặc job không có quyền truy cập | Mở job producer và kiểm tra artifact/retention |
| Log có `no matching files` | `paths` sai hoặc output không được tạo | Kiểm tra workspace và đường dẫn tương đối từ `CI_PROJECT_DIR` |
| Artifact có nhưng thiếu một số file | Glob không khớp, file bị cleanup hoặc output được tạo ngoài workspace | Kiểm tra `paths`, `exclude`, `after_script` và thứ tự lệnh |
| Artifact tải được nhưng binary sai phiên bản | Consumer lấy từ pipeline/ref khác hoặc build không gắn metadata | Đối chiếu pipeline/ref/commit và metadata trong gói |
| Artifact biến mất sau vài ngày | `expire_in` hoặc retention policy đã xóa | Kiểm tra thời điểm hết hạn và tạo lại từ commit đã biết |
| Upload bị từ chối | Vượt giới hạn dung lượng hoặc lỗi storage/network | Kiểm tra kích thước, project/instance limit và object storage |
| Job manual không còn artifact khi được chạy | Artifact hết hạn trong thời gian chờ approval | Tăng retention hoặc publish gói vào registry |

## 9. Thiết kế chính sách artifact bền vững

- Chỉ upload những đường dẫn cần thiết; tránh thu thập toàn bộ workspace.
- Đặt `expire_in` theo thời gian consumer cần sử dụng và chính sách lưu trữ.
- Dùng artifact cho đầu ra của job; dùng cache cho dependency có thể tái tạo.
- Khai báo rõ `needs`/`dependencies` để consumer lấy đúng producer.
- Gắn commit SHA, version, checksum và metadata nguồn vào gói build.
- Với cross-pipeline, ràng buộc nguồn bằng project, pipeline, job và ref rõ ràng.
- Publish gói phát hành lâu dài vào package/container registry có retention và quyền truy cập phù hợp.
- Kiểm soát artifact chứa secrets, log nhạy cảm và báo cáo có credential.
- Theo dõi dung lượng artifact và giới hạn lưu trữ để tránh làm đầy object storage.

Artifact hết hạn, thiếu hoặc sai lần build thường có thể được xử lý nhanh khi truy vết đúng producer, đường dẫn, retention và nguồn pipeline. Khi đầu ra được gắn với commit rõ ràng, truyền qua dependency tường minh và lưu đúng nơi theo vòng đời, pipeline sẽ giảm nguy cơ kiểm thử hoặc phát hành nhầm phiên bản.
