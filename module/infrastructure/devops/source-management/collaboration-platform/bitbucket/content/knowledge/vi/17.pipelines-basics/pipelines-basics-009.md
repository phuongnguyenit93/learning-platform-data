# Thu thập artifact, kết quả kiểm thử và nhật ký trong Bitbucket Pipelines

Một pipeline báo **FAILED** cho biết có công việc không thành công, nhưng chưa đủ để trả lời **thất bại ở đâu, test nào bị lỗi, phiên bản nào được build và còn bằng chứng gì để điều tra**. Trong Bitbucket Cloud, người phát triển và reviewer cần đọc ba nhóm đầu ra: **artifact** (tệp do step tạo), **kết quả kiểm thử có cấu trúc** (ví dụ JUnit XML) và **nhật ký thực thi** (build/step logs). Ba nhóm này liên quan nhưng không thay thế lẫn nhau.

Bài thuộc chương **Pipelines cơ bản** của mô-đun **COLLABORATION_BITBUCKET**. Khi nhóm phối hợp qua workspace, Git repository, branch, pull request (PR), code review và merge checks, việc giữ lại bằng chứng đúng cách giúp xác minh commit mới nhất trước khi merge, truy vết bản build, phân tích lỗi trên runner và hỗ trợ các tích hợp webhook, báo cáo chất lượng, bảo mật và phát hành. Trọng tâm là **thu thập, xem, chia sẻ và bảo vệ dữ liệu đầu ra của pipeline**, không phải cấu hình hệ thống giám sát production đầy đủ.

> **Phạm vi:** Tài liệu áp dụng cho **Bitbucket Cloud Pipelines**. Các lệnh, tên repository và số liệu là ví dụ học tập. Tính năng **Tests** trên Bitbucket Cloud, một số loại artifact và khả năng giao diện có điều kiện theo gói hoặc phiên bản runner; luôn đối chiếu cấu hình của workspace. Không chạy ví dụ trên repository sản xuất khi chưa được phép.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **build artifacts**, **JUnit XML/test results**, **build logs**, **Code Insights reports** và **dependency caches**.
2. Cấu hình `artifacts` trong `bitbucket-pipelines.yml` bằng cú pháp ngắn hoặc `upload` với `shared`, `scoped`, `test-reports`.
3. Dùng `paths`, `capture-on`, `ignore-paths` và `download` để thu đúng tệp, kể cả khi step thất bại.
4. Tạo kết quả kiểm thử JUnit XML tại đường dẫn được Pipelines nhận diện, sau đó xem test pass/fail/skip và stack trace khi tính năng hỗ trợ.
5. Xem lịch sử pipeline, log theo step, trạng thái từng lệnh, artifact và kết quả của lần rerun.
6. Nêu đúng giới hạn lưu artifact **14 ngày**, kích thước **1 GB**, và cách lưu bản phát hành lâu dài ở kho chuyên dụng.
7. Chẩn đoán artifact mất, báo cáo XML không xuất hiện, pipeline xanh dù test lỗi, hoặc dữ liệu thuộc commit cũ.
8. Thu thập bằng chứng hữu ích để review PR mà không làm lộ secret, dữ liệu khách hàng hay thông tin nhạy cảm.

## 2. Ba loại bằng chứng: giống và khác nhau thế nào?

| Đầu ra | Bản chất | Ví dụ | Xem hoặc sử dụng |
| --- | --- | --- | --- |
| **Artifact** | Tệp/thư mục được lưu sau step theo khai báo `artifacts`. | `dist/*.whl`, `reports/coverage.html`, ảnh chụp khi test lỗi. | Tải ở **Artifacts**; một số loại được chuyển sang step sau. |
| **Test result** | Dữ liệu có cấu trúc về test suite và testcase, thường ở **JUnit/Surefire XML**. | Tên test, pass/fail/skip, assertion và stack trace. | Mục **Tests** trong kết quả step/repository khi tính năng đủ điều kiện; cũng có thể lưu XML làm artifact. |
| **Build/step log** | Dòng thông báo từ lệnh thực thi, stdout/stderr và thông tin chạy. | Lệnh `pytest`, lỗi cài dependency, traceback, thời gian chạy. | **Pipelines → lần chạy → step → Build/log view**. |
| **Code Insights report** | Dữ liệu chất lượng/coverage/finding do công cụ tích hợp gửi về commit. | Coverage 82%, bug/high, liên kết static analysis. | **Reports** trên PR/Code Insights nếu đã cấu hình publisher. |
| **Cache** | Dữ liệu lưu để tái sử dụng giữa các lần chạy, chủ yếu giúp tăng tốc cài đặt/build. | Dependency cache của pip/npm. | Không dùng làm bản giao sản phẩm hoặc bằng chứng test đạt. |

**Một trường hợp dễ nhầm:** File `test-results/junit.xml` là **một tệp**, có thể lưu thành artifact. Khi Pipelines đọc đúng cấu trúc XML, cùng tệp đó còn trở thành **dữ liệu hiển thị kiểm thử**. Trong khi đó build log là luồng thông báo khác, và Code Insights chỉ có report nếu công cụ đã **xuất bản** report tương ứng.

### Luồng tạo bằng chứng

```mermaid
flowchart TD
    A["Developer push commit"] --> B["Bitbucket Pipelines chạy step"]
    B --> C["stdout/stderr → Build logs"]
    B --> D["Test runner → JUnit XML"]
    B --> E["Build tool → dist/artifact"]
    D --> F["Pipelines Tests\n(nếu được hỗ trợ và nhận diện)"]
    D --> G["Artifact upload\n(test-reports / scoped)"]
    E --> H["Artifact upload\n(shared)"]
    H --> I["Step sau tải và dùng lại"]
    G --> J["Điều tra khi lỗi / tải bằng chứng"]
    C --> J
    F --> K["Reviewer đối chiếu commit + PR"]
    I --> K
    J --> K
```

Mỗi step là một môi trường thực thi riêng. Tệp có trong step A **không tự xuất hiện** ở step B nếu chưa khai báo cơ chế truyền phù hợp. Đồng thời **pipeline thành công** không có nghĩa mọi loại báo cáo đều được tạo hoặc bảo quản.

## 3. Artifacts: thu thập dữ liệu do step sinh ra

Trong Bitbucket Pipelines, `artifacts` cho phép định nghĩa những tệp/thư mục mà hệ thống cần giữ lại khi step kết thúc. Tất cả đường dẫn artifact là **tương đối với `BITBUCKET_CLONE_DIR`** (thư mục clone của pipeline), không phải đường dẫn tuyệt đối bên trong container.

Ví dụ cấu hình ngắn:

```yaml
pipelines:
  default:
    - step:
        name: Build
        script:
          - mkdir -p dist
          - echo "Demo artifact" > dist/build-info.txt
        artifacts:
          - dist/**
```

Khi step tạo xong `dist/build-info.txt`, Bitbucket có thể giữ tệp đó và cho các step **tiếp theo** lấy về. Phần `artifacts: - dist/**` là kiểu khai báo đơn giản; với nhu cầu kiểm soát loại artifact và thời điểm thu thập, dùng cú pháp mở rộng ở phần 4.

### Giới hạn và hành vi quan trọng

- **Thời hạn lưu:** artifact của một step được giữ **14 ngày kể từ khi step tạo ra** rồi hết hạn.
- **Kích thước:** giới hạn artifact **1 GB**; Atlassian lưu ý lỗi khi artifact nén vượt giới hạn này.
- **Thư mục nguồn:** các tệp phải tồn tại trong phạm vi đường dẫn tương đối với `BITBUCKET_CLONE_DIR` khi step hoàn tất.
- **Glob:** có thể chọn nhiều tệp bằng `dist/**`, `reports/*.xml`, v.v.; pattern bắt đầu bằng `*` phải được đặt trong dấu nháy YAML.
- **Parallel steps:** không dựa vào artifact của một step cùng nhóm `parallel` để cung cấp dữ liệu cho step song song khác, vì thứ tự tạo/nhận không được bảo đảm.
- **Manual steps:** nếu step thủ công cần artifact từ bước trước, việc artifact hết hạn có thể khiến bước đó **không thể tiếp tục**.

**Artifact không phải kho phát hành lâu dài.** Với bản build cần lưu nhiều tuần/tháng, nên xuất sang registry, kho gói hoặc object storage có retention, quyền truy cập, checksum và lifecycle do tổ chức quản lý.

## 4. Ba loại artifact và cách dùng

| `type` | Chức năng | Có tự truyền cho step sau? | Ví dụ |
| --- | --- | --- | --- |
| `shared` (mặc định) | Truyền tệp giữa các step; có thể tải từ kết quả pipeline. | **Có**, theo tùy chọn `download` của step nhận. | Bản build, tệp manifest, gói phần mềm. |
| `scoped` | Lưu bằng chứng gắn với **một step**. | **Không**. | Ảnh chụp test lỗi, tệp log chẩn đoán, HTML report. |
| `test-reports` | Dành riêng cho **XML test reports** để Pipelines tiếp nhận dữ liệu Tests. | **Không**; được giữ trong phạm vi step. | `test-results/junit.xml`. |

Với cú pháp mở rộng:

```yaml
artifacts:
  upload:
    - name: build-files
      type: shared
      paths:
        - dist/**
      capture-on: success
    - name: failure-debug
      type: scoped
      paths:
        - "diagnostics/**"
      capture-on: failed
```

### Ý nghĩa từng thuộc tính

- `name`: tên artifact hiển thị trong giao diện và có thể được tham chiếu khi tải theo tên.
- `type`: `shared`, `scoped` hoặc `test-reports`.
- `paths`: các glob **tương đối với clone directory**.
- `ignore-paths`: bỏ những đường dẫn không nên lưu dù khớp `paths`.
- `depth`: giới hạn độ sâu tìm kiếm artifact nếu cần.
- `capture-on: success`: chỉ lưu khi step thành công.
- `capture-on: failed`: chỉ lưu khi step thất bại.
- `capture-on: always`: lưu ở cả hai trường hợp; đây là mặc định.

**Chọn `capture-on` theo mục đích.** Artifact build để dùng trong các step tiếp theo thường chỉ cần khi build thành công. File test/diagnostics rất hữu ích **chính lúc test fail**, nên cần `always` hoặc `failed` theo loại dữ liệu.

Một số phiên bản **self-hosted runner cũ** không hỗ trợ `type: test-reports`; khi gặp lỗi tương thích, kiểm tra tài liệu và phiên bản runner, không kết luận YAML sai chỉ từ một môi trường khác.

## 5. Ví dụ YAML: lưu JUnit XML, log khi lỗi và gói build

Giả sử repository Python minh họa có:

- `requirements-dev.txt` cài `pytest` và dependency cần thiết cho test;
- `pyproject.toml` hợp lệ để có thể chạy `python -m build`;
- unit tests có thể chạy trong container Linux;
- Pipelines đã được bật.

Tệp `bitbucket-pipelines.yml` đặt ở **gốc repository**:

```yaml
image: python:3.12

pipelines:
  default:
    - step:
        name: Run tests and collect evidence
        caches:
          - pip
        script:
          - mkdir -p test-results diagnostics
          - python --version > diagnostics/python-version.txt
          - python -m pip install -r requirements-dev.txt
          - python -m pytest -q --junitxml=test-results/junit.xml
        artifacts:
          upload:
            - name: unit-test-xml
              type: test-reports
              paths:
                - test-results/*.xml
              capture-on: always
            - name: failed-step-diagnostics
              type: scoped
              paths:
                - diagnostics/**
              capture-on: failed

    - step:
        name: Build package
        script:
          - python -m pip install build
          - python -m build
        artifacts:
          upload:
            - name: python-packages
              type: shared
              paths:
                - dist/**
              capture-on: success

    - step:
        name: Inspect shared artifact
        artifacts:
          download:
            - python-packages
        script:
          - ls -lh dist/
          - sha256sum dist/*
```

### Giải thích theo từng step

**Step 1 — Run tests and collect evidence**

- Cài dependency kiểm thử rồi chạy `pytest` với `--junitxml=test-results/junit.xml`.
- XML được lưu dưới `test-results/`, là một trong các vị trí được Bitbucket nhận diện theo hướng dẫn test reporting.
- `type: test-reports` đánh dấu đúng loại tệp XML cho cơ chế tiếp nhận Tests, **không có chức năng cung cấp XML cho step kế tiếp**.
- `capture-on: always` giúp thu file XML kể cả khi pytest báo test fail. Nếu runner crash trước khi tạo file hoặc thiếu file, không có XML để lưu.
- `diagnostics/python-version.txt` là bằng chứng **không nhạy cảm**; khi step thất bại, nó được lưu thành `scoped` artifact. Không đưa toàn bộ biến môi trường vào tệp diagnostics.

**Step 2 — Build package**

- Chỉ được thực hiện trong luồng tuần tự khi step 1 thành công theo chính sách thực thi mặc định.
- Tạo gói trong `dist/` bằng `python -m build`, rồi lưu dưới artifact tên `python-packages`, loại `shared`.
- Cấu hình mẫu không tuyên bố gói này đã được publish, ký số hoặc kiểm thử bảo mật.

**Step 3 — Inspect shared artifact**

- Chỉ tải artifact được đặt tên `python-packages` từ những step trước.
- Liệt kê file và tính SHA-256 để giúp truy vết **đúng gói đã tạo**, không build lại không cần thiết.
- Nếu `dist/` không tồn tại, cần xem lại Step 2 và trạng thái upload, không tự tạo `dist/` rỗng rồi báo thành công.

**Giới hạn của mẫu:** Nếu dự án không dùng Python, hãy thay đúng lệnh build/test. Với package thực, cần pin dependency và image theo chính sách; bước kiểm tra checksum không thay thế ký số hoặc xác minh provenance. Một step thất bại có thể ngăn các step tuần tự tiếp theo nhưng **không ngăn việc upload artifact đã tạo theo `capture-on`**, nếu runner hoàn thành được quá trình thu thập.

## 6. Chuyển artifact giữa các step và chọn tải có chủ đích

Theo mặc định, **shared artifacts đã có** được tải vào các step tiếp theo. Bạn có thể giảm thời gian và dung lượng truyền bằng cách không tải hoặc chỉ chọn artifact cần thiết:

```yaml
pipelines:
  default:
    - step:
        name: Make manifest
        script:
          - mkdir -p dist
          - echo "example" > dist/manifest.txt
        artifacts:
          upload:
            - name: manifest
              type: shared
              paths:
                - dist/manifest.txt

    - step:
        name: Read manifest
        artifacts:
          download:
            - manifest
        script:
          - cat dist/manifest.txt

    - step:
        name: Independent lint
        artifacts:
          download: false
        script:
          - echo "No artifact download in this step"
```

Các lựa chọn thường dùng:

| Cấu hình step nhận | Ý nghĩa |
| --- | --- |
| Bỏ qua `artifacts.download` | Mặc định tải các shared artifacts khả dụng từ step trước. |
| `artifacts: { download: true }` | Chủ động cho phép tải các artifact khả dụng. |
| `artifacts: { download: false }` | Không tải artifact từ trước. |
| `artifacts.download: [manifest]` | Chỉ tải artifact có tên `manifest`. |

Đừng nhầm **cache** với **artifact**: cache có thể được khôi phục giữa các lần pipeline khác nhau để tăng tốc; shared artifact truyền sản phẩm **trong luồng chạy**. Nếu step nhận cần một file chạy được, chú ý quyền file sau tải xuống có thể trở về `644`; điều chỉnh quyền thực thi phù hợp và kiểm tra nguồn file trước khi chạy.

## 7. Tạo kết quả kiểm thử có cấu trúc

Nhật ký `pytest`, Jest hoặc Maven có thể cho biết một test lỗi, nhưng muốn Bitbucket hiển thị **danh sách testcase và thông tin thất bại** theo cấu trúc, framework nên xuất **JUnit XML** hoặc **Maven Surefire XML** được hỗ trợ.

Ví dụ với pytest:

```bash
# Áp dụng khi dự án đã cài pytest và đang ở root repo.
mkdir -p test-results
python -m pytest -q --junitxml=test-results/junit.xml
```

Một file XML giả lập được rút gọn:

```xml
<?xml version="1.0" encoding="utf-8"?>
<testsuite name="tests.orders" tests="3" failures="1" errors="0" skipped="1">
  <testcase classname="tests.orders" name="test_valid_order" time="0.02"/>
  <testcase classname="tests.orders" name="test_negative_quantity" time="0.01">
    <failure message="expected a validation error">AssertionError</failure>
  </testcase>
  <testcase classname="tests.orders" name="test_external_gateway">
    <skipped message="gateway unavailable in sandbox"/>
  </testcase>
</testsuite>
```

Từ mẫu trên, bạn có thể suy ra:

- **3** test cases được thống kê;
- **1** thất bại;
- **1** bị bỏ qua;
- **1** pass; 
- Lỗi có ngữ cảnh `test_negative_quantity`, không chỉ thông báo “step failed”.

Đây là XML **minh họa để đọc**, không phải kết quả của một lần chạy thật. Test runner có thể sinh một tệp hoặc nhiều tệp; quan trọng là định dạng và đường dẫn được hệ thống nhận diện.

### Những vị trí được Pipelines dò tìm tự động

Theo tài liệu Bitbucket Cloud Tests, hệ thống quét các thư mục phổ biến (giới hạn độ sâu thư mục theo hướng dẫn), bao gồm:

```text
./**/surefire-reports/**/*.xml
./**/failsafe-reports/**/*.xml
./**/test-results/**/*.xml
./**/test-reports/**/*.xml
./**/TestResults/**/*.xml
```

Khi XML nằm ở thư mục không thuộc vị trí được quét tự động, dùng **`type: test-reports`** với `paths` thích hợp. Ví dụ:

```yaml
artifacts:
  upload:
    - name: custom-junit-results
      type: test-reports
      paths:
        - custom-test-output/*.xml
      capture-on: always
```

**Lưu ý về chức năng Tests:** Theo tài liệu Atlassian, giao diện quản lý **Tests** hiện ở giai đoạn **open beta** dành cho khách hàng Bitbucket Pipelines gói **Standard/Premium** đủ điều kiện. Giao diện và tính năng hiển thị có thể khác theo workspace. Giao diện xem lỗi theo step có thể chỉ trình bày **100 test thất bại đầu tiên**, vì vậy không suy “chỉ có 100 lỗi” khi log/test framework ghi nhiều hơn.

### Vì sao cần file XML dù test đã in thông báo ra log?

Vì XML giúp hệ thống phân loại và theo dõi **tên test, suite, thời lượng, trạng thái, lỗi và lần thực thi** thay vì chỉ tìm chuỗi trong văn bản. Tuy nhiên, XML là đầu ra của **test runner**; nó không tự đánh giá test đã bao phủ đúng nghiệp vụ hay không.

## 8. Đọc kết quả Tests: pass, fail, skip và flaky

Tại trang **Pipelines**, mở lần chạy rồi chọn step kiểm thử. Nếu build có kết quả phù hợp, phần **Tests** trong log panel có thể hiển thị các test thất bại, nguyên nhân và stack trace; tab **Build** giữ log lệnh. Một số workspace có trang **Tests** của repository để xem lịch sử, đánh dấu flaky hoặc quarantine.

| Trạng thái | Diễn giải | Hành động reviewer |
| --- | --- | --- |
| **Passed** | Test đã thực thi và đạt assertion của nó. | Kiểm tra test có liên quan thay đổi và đủ phạm vi không. |
| **Failed** | Test có assertion hoặc điều kiện lỗi. | Đọc tên test, stack trace, đầu vào và commit đang chạy. |
| **Error** | Test runner hoặc testcase có lỗi ngoài kết quả assertion mong đợi. | Kiểm tra dependency, môi trường, cấu hình hoặc exception. |
| **Skipped** | Test không chạy tới assertion trong lần thực thi này. | Hỏi nguyên nhân: chủ đích, thiếu môi trường, quarantine hay lệnh lọc? |
| **Flaky** | Test cho kết quả thiếu ổn định giữa các lần chạy giống hoặc tương đương. | Thu thập lịch sử, điều tra race/time dependency; không tự xóa để làm xanh. |
| **Quarantined** | Test được đưa vào nhóm theo dõi/xử lý riêng theo chức năng hiện có. | Không xem test bị quarantine là bằng chứng chất lượng đã đạt. |

**Điểm trọng yếu:** Pipeline `Successful` không có nghĩa tất cả test đều được chạy. Một step có thể xanh nếu lệnh test không được gọi, lệnh che exit status (`|| true`) hoặc bộ test bỏ qua trường hợp khó. Reviewers cần đối chiếu **danh sách lệnh, XML và yêu cầu của PR**.

## 9. Xem và thu thập build/step logs

### Cách mở đúng log

1. Mở đúng **workspace → repository → Pipelines**.
2. Trong **pipeline history**, lọc theo branch, kiểu pipeline, trạng thái hoặc trigger nếu cần.
3. Chọn lần chạy tương ứng **commit SHA** đang xem trên PR.
4. Trong **pipeline result view**, chọn **step** cần điều tra; phần **Build / logs** xuất hiện ở panel.
5. Mở rộng từng nhóm lệnh để xem stdout/stderr và thông báo lỗi.
6. Nếu có service container, mục **Services** hoặc tab tương ứng có thể có log riêng.
7. Đối chiếu tab **Tests** và **Artifacts** của cùng lần chạy để lấy dữ liệu cấu trúc hoặc file.

Những trạng thái có thể xuất hiện ở cấp pipeline: **Pending**, **In progress**, **Successful**, **Failed**, **Stopped**, **Paused**, **Error** hoặc **System error**. “Error do YAML” khác với test chạy rồi báo FAILED; không nên xử lý hai trường hợp bằng một hướng.

### Build logs có gì mà artifacts không có?

| Thông tin | Thường nằm ở Build logs | Cần artifact riêng không? |
| --- | --- | --- |
| Lệnh `pip install` và lỗi download dependency | Có | Không bắt buộc. |
| Kết quả `pytest -q` in ra console | Có nếu test runner ghi stdout/stderr. | Nếu muốn testcase chi tiết/tải XML: nên xuất test report. |
| Ảnh màn hình E2E khi test fail | Không tự hiện chỉ từ một đường dẫn file. | Có, nên lưu scoped artifact nếu cần. |
| Gói build `dist/app.whl` | Chỉ thấy thông báo build, không giữ binary. | Có, nên lưu shared artifact hoặc kho package. |
| Log kỹ thuật do tool ghi vào `diagnostics/*.log` | Không nhất thiết hiển thị trong stdout. | Có, nếu muốn tải file để điều tra. |
| Secret/credential | **Không được xuất ra log**. | **Không được cố lưu làm artifact**. |

Nếu cần file log chẩn đoán, chỉ thu phần không nhạy cảm và **ghi ra tệp trong clone dir**, ví dụ:

```bash
mkdir -p diagnostics
python --version > diagnostics/runtime.txt
printf 'commit=%s\n' "$BITBUCKET_COMMIT" >> diagnostics/runtime.txt
```

Không dùng `env > diagnostics/env.txt`, `set -x` toàn pipeline hoặc `printenv` để “giữ đủ bằng chứng”: những cách này có thể rò rỉ token và thông tin nhạy cảm. Nếu redirect stderr/stdout vào tệp để lưu, phải bảo đảm vẫn giữ **exit code** của lệnh kiểm thử; pipeline không nên chuyển thành xanh giả vì đã dùng sai `tee` hoặc `|| true`.

## 10. Rerun và phiên bản kết quả: chọn đúng commit

Một pipeline gắn với commit cụ thể. Nếu developer push commit mới, cần xem **build của HEAD mới**; một pipeline xanh ở commit trước không chứng minh mã mới đã qua kiểm thử.

Atlassian phân biệt:

- **Rerun failed steps:** chạy lại những step lỗi trong pipeline hiện có và bổ sung kết quả vào log của pipeline đó; khi có nhiều run, dùng bộ chọn **Runs** để đối chiếu.
- **Rerun entire pipeline:** tạo một lần chạy pipeline mới và log tương ứng.
- **Manual step sử dụng artifact:** phụ thuộc artifact còn hạn; sau **14 ngày** artifact hết hạn có thể không chạy tiếp được.

Một lần rerun **không tự chứng minh lỗi flaky đã được xử lý**. Nếu lần đầu fail, lần sau pass, cần kiểm tra khác biệt về môi trường, dependency, dữ liệu đầu vào, thời gian hoặc race condition. Báo cáo review nên ghi rõ **pipeline/build number**, **step**, **run**, **commit SHA** và kết quả.

Ví dụ lời ghi nhận:

> Commit `a1b2c3d`, build #184: unit test step lần đầu FAIL ở `test_negative_quantity`, rerun lần 2 PASS. Chưa có bản sửa mã; cần điều tra test flaky trước khi xác nhận chất lượng.

## 11. Tình huống xuyên suốt: test lỗi nhưng artifact vẫn hữu ích

**Bối cảnh minh họa:** PR `#42` của nhóm `acme-dev/orders-api` có HEAD `a1b2c3d`. Pipeline chạy kiểm thử và đóng gói. Kết quả quan sát:

| Dữ liệu | Kết quả giả định | Ý nghĩa |
| --- | --- | --- |
| Pipeline `#184` | **Failed** | Có ít nhất một step không đạt, không đủ điều kiện cho luồng kiểm soát chất lượng theo chính sách. |
| Step `Run tests` | `pytest` exit code 1 | Test runner phát hiện lỗi. |
| JUnit report | 120 tests; 117 passed, 2 failed, 1 skipped | Cần đọc chính xác hai test thất bại. |
| Artifact `unit-test-xml` | `test-results/junit.xml` | Có thể dùng làm kết quả test cấu trúc nếu file đã được tạo và upload thành công. |
| Scoped artifact `failed-step-diagnostics` | `diagnostics/python-version.txt` | Giúp đối chiếu runtime của step lỗi. |
| Step `Build package` | **Chưa chạy** trong luồng tuần tự | Không có artifact `python-packages` mới từ lần chạy này. |
| PR merge checks | Cần kiểm tra riêng | Không mặc định artifact hay test report tự chặn Merge nếu chính sách không cấu hình. |

### Cách điều tra có hệ thống

1. **Đối chiếu commit:** kiểm tra PR HEAD và pipeline đều tham chiếu `a1b2c3d`.
2. **Mở step lỗi:** xem lệnh nào thất bại; đừng đọc chỉ dòng cuối của toàn pipeline.
3. **Mở Tests:** xác định test name, assertion, stack trace và skipped reason.
4. **Mở Artifacts:** kiểm tra `unit-test-xml` và file diagnostics có thực sự được upload không.
5. **Kiểm tra phạm vi thay đổi:** hai test lỗi có liên quan đến diff của PR hay hệ thống nền?
6. **Yêu cầu hành động:** sửa mã hoặc test, bổ sung trường hợp cần thiết; push commit mới, chạy lại CI trên HEAD mới.
7. **Review lại:** kiểm tra logs, test results, artifact mới và tất cả merge checks trước khi Approve/Merge.

Lời phản hồi reviewer có thể là:

> Trên commit `a1b2c3d`, build #184 thất bại ở step Unit tests. XML ghi nhận 2 failed tests và 1 skipped test. Nhờ xử lý hai lỗi trong báo cáo, giải thích test bị skip, rồi cập nhật PR với kết quả chạy lại trên commit mới. Mình sẽ đối chiếu report và log mới trước khi review tiếp.

Điểm mạnh của phản hồi trên là có **bằng chứng, vị trí cần kiểm tra và điều kiện để tiếp tục**, thay vì nhận xét chung “CI đỏ”.

## 12. Phân biệt Pipelines Tests với Code Insights và merge checks

Trong Bitbucket Cloud, dữ liệu test và chất lượng có các tầng riêng:

| Tầng | Được tạo bằng cách nào? | Có thay thế cho các tầng khác không? |
| --- | --- | --- |
| **JUnit XML** | Framework test xuất file. | Không tự chứng minh test có được Bitbucket phân tích hoặc chạy đủ. |
| **Pipelines Tests** | Hệ thống nhận diện XML phù hợp và hiển thị testcase khi tính năng hỗ trợ. | Không đồng nghĩa có Code Insights report. |
| **Code Insights** | Tích hợp/pipe/REST API gửi report, metric, annotation gắn với commit. | Không tự làm task PR hoặc reviewer approval. |
| **Build status** | Pipeline/CI báo kết quả step hoặc build. | Không giải thích hết chất lượng hay coverage. |
| **Merge checks** | Quy định của repository/branch đối với approvals, tasks, builds và điều kiện khác. | Có thể chỉ cảnh báo hoặc cưỡng chế tùy gói, cấu hình, quyền. |

**Không có JUnit XML không đồng nghĩa test pass.** **Có Code Insights report PASSED không đồng nghĩa PR được Approve.** **Build Successful không đồng nghĩa artifact đã được giữ đủ lâu.** Mỗi kết luận phải gắn với loại bằng chứng và đúng commit.

Để thu thập code coverage và xuất lên Code Insights, cần công cụ đo coverage và bước publish report riêng. Thêm `artifacts: - coverage/**` chỉ lưu **tệp**, không tự tạo annotation hay quality gate trên PR.

## 13. Bảo mật khi lưu artifacts, XML và log

Artifact và log có thể chứa dữ liệu nhạy cảm nhiều hơn nhóm dự tính. Với repository private, người được cấp quyền đọc phù hợp có thể xem các kết quả tương ứng; với các tài nguyên liên kết bên ngoài, quyền truy cập có thể khác. Trước khi xuất bản, kiểm tra:

- **Credential:** không ghi `.env`, token, private key, SSH config chứa bí mật hoặc toàn bộ biến môi trường vào artifact.
- **Test fixtures:** không dùng dữ liệu khách hàng thật trong XML, screenshot, crash dump, request/response hoặc tên test.
- **Build logs:** tránh bật shell trace `set -x` trên lệnh có credential; không in Authorization header hoặc URL chứa token.
- **Secured variables:** Bitbucket có masking cho một số giá trị trong **giao diện log**, nhưng không được coi đó là cơ chế làm sạch **tệp artifact**, tài liệu xuất bản hay mọi cách biến đổi dữ liệu bí mật.
- **Đường dẫn artifact:** dùng `paths` hẹp, `ignore-paths` để loại trừ file không cần thiết; đừng capture toàn bộ repository hoặc `**/*` nếu không có lý do.
- **Quyền chia sẻ:** scoped artifact cho bằng chứng nội bộ; kho lưu ngoài dùng quyền least privilege và retention phù hợp.
- **Runner tự quản lý:** vẫn phải quản trị log, ổ đĩa, process phụ và quyền truy cập host; không nghĩ runner tự động xóa mọi dấu vết.
- **Tài liệu sự cố:** khi cần đính kèm log vào Jira hoặc PR, che bí mật và dữ liệu nhận dạng; nếu lộ secret, **thu hồi/xoay vòng** theo quy trình.

### Lưu bản phát hành lâu hơn 14 ngày

Không dùng tính năng **Pipeline Artifacts** làm kho artifact phát hành lâu dài. Thay vào đó, sau khi kiểm thử và xác minh, chuyển gói vào **package registry, container registry hoặc object storage** được quản lý, cùng:

1. Repository UUID hoặc workspace/repo đã xác minh;
2. Commit SHA và build/pipeline ID;
3. Tên artifact, phiên bản và checksum;
4. Kết quả scan/kiểm thử liên quan;
5. Người hoặc quy trình có quyền publish;
6. Chính sách lưu giữ và xóa thích hợp.

Việc upload ra ngoài là **tác vụ CI/CD riêng**, cần credential ít quyền và quy tắc phê duyệt; bài này không cung cấp script deploy vào production.

## 14. Các lỗi thu thập thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Artifact không có trong tab Artifacts. | `paths` sai, file không được tạo, upload thất bại, đã hết hạn. | Đối chiếu log bước tạo file, `BITBUCKET_CLONE_DIR`, glob, mốc 14 ngày. |
| Step sau không thấy `dist/`. | Artifact là `scoped`, `download: false` hoặc step trước không upload. | Đổi sang `shared` và kiểm tra `download`, trạng thái producer. |
| Tệp ở `/tmp` không được thu. | Artifact path nằm ngoài clone dir. | Ghi file cần lưu vào cây thư mục `BITBUCKET_CLONE_DIR`. |
| Không thể upload artifact lớn. | Artifact sau nén vượt giới hạn 1 GB. | Loại file thừa, chia nhỏ theo thiết kế, chuyển kho lưu ngoài. |
| Artifacts không có sau 14 ngày. | Hết hạn lưu mặc định. | Lưu lâu dài ở kho chuyên dụng, không trông đợi pipeline giữ mãi. |
| Step song song B không thấy file của A. | Hai step cùng nhóm parallel, artifact chưa sẵn đúng thời điểm. | Thêm step tuần tự sau nhóm parallel hoặc thiết kế luồng artifacts khác. |
| Pipeline test lỗi nhưng không có JUnit XML. | Test runner chưa xuất XML, sai path hoặc job dừng trước khi ghi. | Kiểm tra lệnh `--junitxml`, thư mục, upload, log và file thực tế. |
| XML có nhưng không có tab Tests. | Tính năng chưa khả dụng, XML sai cấu trúc, ngoài path scan, không có failed tests hoặc vượt khả năng hiển thị. | Kiểm tra gói, JUnit format, path, `type: test-reports` và trang Tests. |
| Chỉ thấy 100 failed tests trong UI. | Giới hạn hiển thị lỗi trong test panel. | Xem XML gốc và log/framework để biết số lượng thực. |
| Pipeline xanh nhưng nhiều test bị skip. | Test được bỏ qua/lọc, script nuốt mã lỗi hoặc dùng kết quả cũ. | Đọc số test và lý do skipped, lệnh script, commit SHA. |
| Log mới và test report khác commit. | Đang xem build cũ hoặc rerun khác. | Đối chiếu PR HEAD, commit, build number và Runs dropdown. |
| Không chạy tiếp manual deploy step. | Artifact đầu vào hết hạn hoặc điều kiện step chưa đạt. | Kiểm tra mốc 14 ngày và policy; tạo pipeline mới nếu phù hợp. |
| Lộ token trong debug artifact. | Ghi toàn bộ env/config vào tệp rồi upload. | Thu hồi secret, hạn chế truy cập, sửa `paths` và quy trình debug. |

### Chẩn đoán theo thứ tự tối thiểu

```text
1. Đúng repository, branch/tag và commit SHA chưa?
2. Step nào chạy và lệnh nào tạo file?
3. File có nằm trong BITBUCKET_CLONE_DIR không?
4. Glob paths/ignore-paths/capture-on có khớp không?
5. Loại artifact shared/scoped/test-reports đã đúng chưa?
6. File có tồn tại trước khi step kết thúc không?
7. Nếu dùng step sau: artifacts.download đã cho phép chưa?
8. Nếu là Tests: JUnit XML hợp lệ, path được quét, gói hỗ trợ?
9. Nếu cần tải: artifact còn trong 14 ngày, dưới giới hạn 1 GB?
10. Có thể kết luận gì từ build logs và evidence hiện có?
```

## 15. Bài thực hành và câu hỏi ôn tập

**Bối cảnh sandbox:** Repository thử nghiệm `acme-dev/orders-api-sandbox` có Pipelines và các lệnh test/build đơn giản. Bạn được phép chỉnh branch thử nghiệm và không cần triển khai thật. Nếu không có môi trường, làm phần cấu hình và dự đoán trên giấy.

### Phần A — Viết cấu hình

1. Tạo step chạy bộ test và xuất JUnit XML vào `test-results/junit.xml`.
2. Dùng `test-reports` với `capture-on: always` để thu XML ngay cả khi test fail.
3. Tạo một tệp chẩn đoán an toàn (ví dụ `diagnostics/runtime.txt`) và lưu `scoped` khi step lỗi.
4. Tạo step build sinh `dist/` và upload `shared` artifact tên `app-build`.
5. Tạo step thứ ba chỉ download `app-build`, kiểm tra file và tính checksum.
6. Cố ý làm một **test giả lập thất bại** trong sandbox, rồi xem pipeline có XML và scoped artifact hay không.
7. Đọc **Build logs** và **Tests** nếu được hỗ trợ, ghi lại tên testcase lỗi, commit SHA và thời gian.

### Phần B — Dự đoán kết quả

| Tình huống | Dự đoán và giải thích của bạn |
| --- | --- |
| `pytest` fail nhưng tạo `test-results/junit.xml`. | Artifact `capture-on: always` có thể vẫn được upload khi step kết thúc. |
| Không có file trong `test-results/`. | Không có XML để upload/ingest, dù YAML có khai báo. |
| Shared artifact `dist/` tồn tại, step tiếp theo đặt `download: false`. | Step sau không nhận `dist/` qua artifacts. |
| Scoped artifact chứa ảnh E2E lỗi. | Có thể dùng làm bằng chứng của step, không chuyển mặc định sang step kế tiếp. |
| Test report được lưu 20 ngày trước. | Pipeline artifact hết hạn theo giới hạn 14 ngày. |
| Build `Successful`, log không có lệnh test. | Không đủ bằng chứng mọi test đã chạy; cần kiểm tra script và reporting. |
| Reviewer xem pipeline của commit trước khi PR push mã mới. | Phải xem lại kết quả ở HEAD mới. |

### Phần C — Câu hỏi tự kiểm tra

1. Artifact, build log và JUnit test result khác nhau về mục đích nào?
2. Vì sao không nên dùng cache làm artifact phát hành?
3. Nếu muốn step B dùng gói tạo ở step A, chọn `shared` hay `scoped`?
4. `capture-on: failed` khác `capture-on: always` ra sao?
5. `type: test-reports` có tự mang XML sang step tiếp theo không?
6. JUnit XML có tự xuất hiện chỉ nhờ một lệnh `npm test` bất kỳ không?
7. Vì sao chỉ thấy 100 failed tests trên UI không đủ kết luận tổng số lỗi chỉ có 100?
8. Một manual step còn dùng được artifact sau 14 ngày không?
9. Vì sao quay lại xem commit SHA và run number quan trọng hơn một ảnh chụp màn hình “Pipeline green”?
10. Vì sao không nên lưu `.env` hay toàn bộ biến môi trường vào scoped artifact?
11. Rerun failed step và rerun toàn pipeline tạo lịch sử kết quả khác nhau thế nào?
12. Code Insights report có tự được tạo khi bạn upload `coverage.xml` làm artifact không?

**Gợi ý:** (1) Tệp kết quả, log text và trạng thái testcase là ba hình thức chứng cứ; (2) cache dùng tăng tốc, không phải đầu ra có kiểm toán; (3) `shared`; (4) chỉ upload khi lỗi so với cả thành công/thất bại; (5) không; (6) không, runner phải xuất JUnit/Surefire XML; (7) đây là giới hạn hiển thị; (8) không thể trông đợi artifact hết hạn; (9) bằng chứng phải thuộc code mới nhất; (10) nguy cơ rò rỉ credential; (11) failed-step rerun cập nhật lần chạy trong pipeline cũ, rerun toàn pipeline tạo pipeline/log mới; (12) không, cần publisher/tích hợp Code Insights.

## 16. Checklist trước khi yêu cầu review hoặc merge

- [ ] Pipeline đã chạy trên **đúng commit HEAD** của PR và đúng repository.
- [ ] Build/step logs cho biết lệnh test/build nào đã thực thi, exit status và lỗi nếu có.
- [ ] Test runner đã xuất XML ở path được hỗ trợ hoặc có `test-reports` upload riêng.
- [ ] Người review hiểu số test pass/fail/skipped; các test thất bại quan trọng đã được xử lý.
- [ ] Các tệp `dist/`, ảnh lỗi hoặc diagnostics thật sự tồn tại và khớp `artifacts.paths`.
- [ ] `shared` được dùng đúng khi step sau cần dữ liệu; `scoped` dành cho bằng chứng nội bộ step.
- [ ] `capture-on` được chọn để không mất chứng cứ khi step thất bại.
- [ ] Không có artifact vượt giới hạn **1 GB** hoặc bị hiểu nhầm sẽ lưu quá **14 ngày**.
- [ ] Kết quả của rerun được phân biệt rõ với lần chạy đầu và commit mới.
- [ ] Không lưu secret, `.env`, dữ liệu khách hàng hoặc log nhạy cảm vào artifacts/Tests.
- [ ] Cấu hình runner, cache và artifacts không khiến step báo success giả.
- [ ] Nếu cần lưu phát hành lâu dài, đã có kho artifact/registry với version, checksum và policy.
- [ ] Kết quả trong Pipelines được đối chiếu với **PR review, tasks, approvals và merge checks**.
- [ ] Nếu cần coverage/finding trong Code Insights, đã có bước publish riêng được xác nhận.

## 17. Tài liệu tham khảo chính thức

- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): loại artifact, `upload`, `download`, `capture-on`, đường dẫn, giới hạn và tải artifact.
- [Atlassian — Get started with tests in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/): XML JUnit/Surefire, đường dẫn quét, tính năng Tests, giao diện lỗi và giới hạn hiển thị.
- [Atlassian — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): lịch sử build, trạng thái, build logs, Tests và rerun.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): khai báo `script`, `artifacts`, cách dùng step và artifacts giữa các step.
- [Atlassian — Troubleshoot artifact issues](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipeline-issues-due-to-artifacts-related-issues/): lỗi đường dẫn, kích thước, `download: false`, parallel steps.
- [Atlassian — Generate support logs](https://support.atlassian.com/bitbucket-cloud/kb/generate-support-logs/): tạo file log kỹ thuật và lưu dưới dạng artifact.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured variables và cách bảo vệ credential.
- [Atlassian — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): report và annotation được tích hợp bổ sung vào PR theo commit.

## Tổng kết

Một pipeline dễ kiểm tra không chỉ cho biết **xanh hay đỏ**: nó cung cấp **Build logs** để hiểu những lệnh đã chạy, **JUnit XML/Tests** để thấy testcase nào pass/fail/skip, và **artifacts** để tải hoặc chuyển đúng tệp giữa các step. Hãy cấu hình `paths`, `type`, `capture-on` và `download` có chủ đích; nhớ giới hạn **14 ngày, 1 GB** và lưu dài hạn ở kho chuyên dụng khi cần. Cuối cùng, đối chiếu mọi bằng chứng với **commit SHA mới nhất, PR và merge checks**, đồng thời bảo vệ secret trong log và tệp được thu thập. Đó là nền tảng để nhóm review có căn cứ, điều tra lỗi nhanh và phát hành có khả năng truy vết.
