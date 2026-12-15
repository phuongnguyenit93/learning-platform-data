# Cấu hình clone depth, thời gian chạy và tài nguyên của step trong Bitbucket Pipelines

Một pipeline có thể chạy chậm vì **lấy về quá nhiều lịch sử Git**, thất bại vì **hết thời gian**, hoặc bị dừng vì **thiếu bộ nhớ**. Ngược lại, tăng tài nguyên và thời gian vô điều kiện cũng khiến chi phí CI/CD tăng, che giấu vấn đề hiệu năng và làm nhóm phải chờ lâu trước khi review pull request (PR). Bitbucket Cloud cho phép điều chỉnh ba nhóm thông số quan trọng trong `bitbucket-pipelines.yml`: **`clone.depth`**, **`max-time`** và **`size`**.

Bài thuộc chương **Pipeline nâng cao** của mô-đun **COLLABORATION_BITBUCKET**. Trong quá trình phối hợp qua workspace, repository Git, branch, pull request, code review và merge checks, việc tối ưu thời gian chạy giúp phản hồi kiểm thử đến sớm, nhưng vẫn phải bảo đảm đúng commit, đủ lịch sử Git, đủ tài nguyên cho các bước kiểm tra và an toàn khi phát hành. Các kỹ thuật ở đây cũng liên quan đến Bitbucket Pipelines trên runner tự quản lý, service container và báo cáo kết quả build.

> **Phạm vi:** Nội dung áp dụng cho **Bitbucket Cloud**, không mặc định tương đương Bitbucket Data Center. Các giá trị tài nguyên, gói dịch vụ và khả năng runner được nêu theo tài liệu Atlassian tại thời điểm biên soạn; hãy kiểm tra tài liệu hiện hành và cấu hình workspace trước khi dùng cho sản xuất. Ví dụ repository, branch, số đo và lệnh đều mang tính minh họa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao Bitbucket Pipelines thường dùng **shallow clone** và tác động của lịch sử Git bị giới hạn.
2. Cấu hình `clone.depth` bằng số nguyên dương hoặc `full`, ở **cấp toàn YAML** hoặc **cấp step**.
3. Biết khi nào nên dùng `clone.enabled: false`, khi nào cần Git LFS và trường hợp đặc biệt của **pull-request pipeline**.
4. Đặt `max-time` chung hoặc cho từng step và phân biệt **hết thời gian chạy** với **đợi runner trong queue**.
5. Chọn `size: 1x/2x/4x/...` dựa trên CPU, RAM, ổ đĩa, số build minutes và giới hạn của gói.
6. Tính phần RAM dành cho **build container** sau khi phân bổ cho các **service containers**.
7. Viết một `bitbucket-pipelines.yml` có step nhanh, step cần lịch sử đầy đủ và step build nặng.
8. Chẩn đoán lỗi thiếu commit, `git describe` sai, timeout, out-of-memory và chi phí build tăng.
9. Đánh giá tối ưu hóa dựa trên **thời gian thực đo**, độ tin cậy, phạm vi kiểm thử và quyền truy cập.

## 2. Hiểu ba núm điều chỉnh trong cùng một step

| Tùy chọn | Điều chỉnh điều gì? | Mặc định Bitbucket Cloud | Đổi tùy chọn không tự giải quyết điều gì? |
| --- | --- | --- | --- |
| `clone.depth` | Số commit lịch sử Git được clone ở bước chuẩn bị. | **50 commit** | Không bổ sung test, không cấp thêm RAM và không bảo đảm fetch được commit đã bị xóa khỏi remote. |
| `max-time` | Giới hạn thời gian thực thi tối đa của **một step**, đơn vị phút. | **120 phút/step** | Không làm lệnh chạy nhanh hơn; chỉ thay ngưỡng kết thúc. |
| `size` | Quy mô tài nguyên compute/RAM/dung lượng gắn với step theo môi trường. | **`1x`** | Không tự tăng giới hạn của service container đã cấu hình riêng. |

Điểm chung: cả `clone.depth` lẫn `max-time` và `size` đều có thể cấu hình ở **phạm vi chung** và/hoặc **step**, nhưng vị trí cú pháp trong YAML **khác nhau**:

```yaml
# Cấp toàn file: áp dụng làm mặc định cho các step phù hợp.
clone:
  depth: 20

options:
  max-time: 30
  size: 1x

pipelines:
  default:
    - step:
        name: A heavier step
        clone:
          depth: full
        max-time: 45
        size: 2x
        script:
          - git log -1 --oneline
```

`clone:` nằm ở **gốc YAML** hoặc **bên trong một step**. Trái lại, `max-time` và `size` ở cấp chung phải nằm trong **`options:`**, còn cấu hình riêng thì đặt **trực tiếp dưới `step:`**. Giá trị ở step sẽ ghi đè cấu hình mặc định tương ứng trong phạm vi được hỗ trợ.

Mỗi step chạy trong ngữ cảnh riêng; việc step đầu clone đầy đủ không bảo đảm step sau tự có toàn bộ thư mục `.git`. Nếu các step cần trao đổi tệp đầu ra, phải dùng **artifacts** hoặc phương pháp phù hợp, không dựa vào bộ nhớ/container của step trước.

## 3. Clone depth và shallow clone

**Git shallow clone** chỉ lấy một phần lịch sử commit. Với Bitbucket Pipelines Cloud, khi không cấu hình, độ sâu mặc định là **50 commit**. Đây là lựa chọn thường hợp lý cho step cài dependency, lint, build hoặc chạy unit tests chỉ cần cây mã ở commit hiện tại.

### `depth` có thể nhận những giá trị nào?

| Cấu hình | Ý nghĩa | Khi nên cân nhắc |
| --- | --- | --- |
| Không có `clone.depth` | Dùng mặc định 50 commit. | Build/test thông thường. |
| `depth: 1` | Lấy lịch sử rất nông gần ref đang chạy. | Job đơn giản chỉ quan tâm cây mã hiện tại; phải kiểm tra các lệnh Git trong script. |
| `depth: 20` | Lấy tối đa khoảng 20 commit lịch sử theo cơ chế clone. | Muốn giảm dữ liệu so với mặc định mà vẫn cần một phần lịch sử. |
| `depth: 100` | Cho phép lịch sử sâu hơn. | Một số kiểm tra cần so sánh với commit nền gần đây. |
| `depth: full` | Lấy toàn bộ lịch sử được cung cấp từ remote trong thao tác clone. | Tính phiên bản qua tag, kiểm tra lịch sử dài hoặc tooling yêu cầu full history. |

Giá trị `depth` là **số nguyên dương** hoặc chuỗi `full`; không dùng `0`, số âm, `all`, `infinite` hay một chuỗi như `"100 commits"`. Độ sâu là về **lịch sử Git**, không phải số tệp, dung lượng RAM hay độ sâu thư mục.

### Điều gì xảy ra với lịch sử?

```text
Lịch sử đầy đủ:   A--B--C--D--E--F--G--H  (HEAD)
Shallow depth=3:                    F--G--H  (HEAD)
```

Đây là sơ đồ đơn giản hóa; thực tế Git history có nhánh/merge và cách giới hạn lịch sử phức tạp hơn. Bản clone nông thường đủ để build code ở `H`, nhưng phép tính cần commit `A` hoặc tag cũ có thể không thành công.

### Kiểm tra trạng thái clone trong step

```bash
git rev-parse --is-shallow-repository
git rev-parse --short HEAD
git log --oneline -5
git rev-list --count HEAD
```

Nếu lệnh đầu trả `true`, repository hiện là shallow. `git rev-list --count HEAD` chỉ đếm **những commit mà clone đang nhìn thấy trong lịch sử reachable từ HEAD**, không phải con số tổng commit thực sự của repository trên server. Không dùng kết quả này để tuyên bố repository chỉ có 20 commit khi đã clone depth 20.

### Clone nông phù hợp nhất với gì?

- Chạy lint, formatter, unit tests độc lập với lịch sử cũ.
- Build/compile các nguồn đang checkout mà không lấy version từ `git describe`.
- Kiểm tra file hiện hành, dependency và static analysis không cần merge-base xa.
- Job cần tối ưu thời gian “Build Setup” ở repository có lịch sử Git lớn.

Ngược lại, các lệnh dựa trên tag, `git merge-base`, diff dài hạn, changelog tự động, semantic version hoặc đẩy lịch sử sang remote khác cần được kiểm tra trước khi giảm depth.

## 4. Cấu hình clone depth toàn pipeline và từng step

### 4.1. Giảm depth cho các step bình thường

```yaml
image: node:22

clone:
  depth: 20

pipelines:
  default:
    - step:
        name: Quick unit tests
        script:
          - npm ci
          - npm test
```

Mẫu giả định repository Node.js có `package-lock.json` và script `test`. Cấu hình `clone.depth: 20` ở gốc tạo mặc định clone nông sâu 20 cho những step phù hợp.

### 4.2. Cho một step cần lịch sử đầy đủ

```yaml
image: node:22

clone:
  depth: 20

pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - npm ci
          - npm test
    - step:
        name: Version metadata
        clone:
          depth: full
        script:
          - git rev-parse --is-shallow-repository
          - git describe --tags --always
```

Step `Unit tests` có thể tiếp tục dùng shallow clone; chỉ step `Version metadata` clone đầy đủ. `git describe --tags --always` là lệnh minh họa; nếu tag không tồn tại hoặc không có trong lịch sử đã fetch, kết quả có thể chỉ là commit hash. Muốn sản sinh phiên bản release chuẩn, nhóm còn phải định nghĩa quy tắc tag, bảo vệ nguồn phát hành và cách xác nhận commit.

**Đánh đổi:** `depth: full` có thể tăng thời gian tải về, lưu lượng mạng và không gian đĩa, nhất là monorepo có lịch sử lâu. Do đó không nên đổi **mọi step** sang full chỉ vì một step cần xem changelog.

### 4.3. Tắt Git clone ở step không dùng mã nguồn

```yaml
pipelines:
  custom:
    metadata-only:
      - step:
          name: Print non-sensitive pipeline metadata
          clone:
            enabled: false
          script:
            - echo "A metadata-only step"
            - printf 'commit=%s\n' "$BITBUCKET_COMMIT"
```

`clone.enabled: false` giúp bỏ thao tác clone lúc bắt đầu step. Dùng nó cho job không đọc file từ repository, ví dụ truy vấn metadata từ API hoặc gửi thông báo thông qua tích hợp được cấp quyền. Đừng tắt clone cho step cần `package.json`, `Dockerfile`, mã nguồn, Git history hay script nằm trong repo.

### 4.4. LFS có liên quan nhưng không giống depth

Bitbucket cho phép `clone.lfs: true` để lấy nội dung Git LFS trong bước clone. Mặc định `lfs` là `false`; clone nông không đồng nghĩa Git LFS có hoặc không có nội dung cần dùng.

```yaml
pipelines:
  default:
    - step:
        name: Build assets that need Git LFS
        clone:
          depth: 20
          lfs: true
        script:
          - echo "Only enable LFS when the build actually needs large assets"
```

Việc tải nhiều file lớn có thể làm thời gian chuẩn bị tăng mạnh. Nếu chỉ vài step cần file LFS, nên bật ở **các step đó** hoặc tải có chọn lọc theo hướng dẫn chính thức. Không đặt `skip-ssl-verify: true` để sửa lỗi chứng chỉ một cách tùy tiện: tùy chọn này chỉ dành cho trường hợp runner tự quản lý được hỗ trợ và việc bỏ xác minh TLS tạo rủi ro bảo mật.

## 5. Khi clone depth gây lỗi Git và ngoại lệ của PR pipeline

### Những thao tác có thể cần lịch sử sâu hơn

| Công việc | Rủi ro khi clone quá nông | Cách xử lý |
| --- | --- | --- |
| `git describe --tags` để lấy phiên bản | Tag hoặc commit nền không có trong lịch sử đang thấy. | Dùng `depth: full` cho step tính phiên bản, đối chiếu tag/commit thực. |
| `git merge-base` và `git diff A...B` | Không tìm được merge-base vì lịch sử cần thiết thiếu. | Dùng clone sâu hơn, fetch refs theo nhu cầu hoặc clone full ở step phân tích. |
| Sinh changelog từ tag phát hành cũ | Các commit giữa hai release không được tải. | Full history ở step tạo changelog, kiểm tra release refs. |
| Push sang Git remote ngoài | Remote có thể từ chối lịch sử shallow, báo `shallow update not allowed`. | Xác minh đúng hướng push; cân nhắc full clone và quyền ghi tối thiểu. |
| Rerun build của commit quá cũ | Commit không còn reachable hoặc clone nông không thấy. | Phân biệt thiếu depth với commit bị force-push/xóa; full clone không thể khôi phục commit đã biến mất. |

### Ngoại lệ quan trọng: `pull-requests` pipeline

Theo tài liệu hỗ trợ Atlassian, **clone depth cấu hình có thể không được áp dụng cho pull-request pipelines**. Ở giai đoạn Build Setup, Bitbucket tạo ngữ cảnh kiểm thử bằng cách **merge nhánh đích vào nhánh nguồn** để mô phỏng code sau merge. Thao tác đó cần lấy đủ thông tin từ hai nhánh, nên Git clone của PR pipeline có thể không dùng tham số depth mà bạn đã đặt.

Vì vậy:

- Đừng kết luận YAML bị bỏ qua trên mọi loại pipeline nếu chỉ kiểm tra PR pipeline.
- So sánh **Build Setup logs** giữa một **branch pipeline** và một **PR pipeline** trên repository thử nghiệm.
- Không ép lệnh `git fetch --depth=1` trong PR pipeline chỉ để cho “nhanh”, nếu nó làm mất refs cần merge hoặc kiểm tra xung đột.
- Đảm bảo PR được thử với **đúng nhánh đích**; độ sâu clone không thay thế quy trình review hay merge checks.

**Ghi nhớ:** Giới hạn depth làm giảm lịch sử được tải về, **không** thay đổi commit nào đang cần build hay tự thay đổi nhánh nguồn/đích của PR.

## 6. Cấu hình thời gian chạy bằng `max-time`

`max-time` xác định **giới hạn thời gian của một step tính theo phút**. Bitbucket Cloud có giá trị mặc định **120 phút/step** và theo tham chiếu cấu hình cho phép số nguyên từ **1 đến 720**. Đó là giới hạn **mỗi step**, không phải mặc định 120 phút cho toàn bộ pipeline.

### Thiết lập cho toàn pipeline

```yaml
options:
  max-time: 30

pipelines:
  default:
    - step:
        name: Unit tests
        script:
          - echo "Run tests here"
    - step:
        name: Build
        script:
          - echo "Build here"
```

Với `options.max-time: 30`, mỗi step dùng giới hạn 30 phút trừ khi được cấu hình riêng. Hai step tuần tự có thể cộng dồn thời gian lớn hơn 30 phút; `max-time` không phải tổng thời gian của cả workflow.

### Ghi đè cho một step chậm

```yaml
options:
  max-time: 20

pipelines:
  default:
    - step:
        name: Fast checks
        max-time: 8
        script:
          - echo "Fast unit tests"
    - step:
        name: Integration tests
        max-time: 60
        script:
          - echo "Potentially longer integration tests"
```

Trong ví dụ, `Fast checks` có tối đa 8 phút; `Integration tests` có tối đa 60 phút. Những lệnh `echo` chỉ chứng minh cú pháp, không tạo test có thật. Khi triển khai thực tế, thay chúng bằng script của repository và kiểm chứng thời gian từ các lần chạy.

### Vì sao không đặt 720 phút cho mọi step?

- Một test bị treo, chờ terminal input hoặc đợi dịch vụ ngoài sẽ mất rất lâu mới thất bại.
- Người review PR bị chậm phản hồi, backlog CI tăng và tốn thời gian tính phí.
- Ngưỡng rất lớn có thể che khuất lỗi môi trường/thiết kế thay vì cải thiện hiệu năng.
- Giới hạn do runner, queue, quota hoặc timeout của dịch vụ bên ngoài có thể vẫn thấp hơn hay khác với `max-time`.

Nên bắt đầu từ **thời gian đo được**: nếu 20 lần chạy gần nhất có p95 khoảng 6 phút, có thể cân nhắc ngưỡng 10–12 phút thay vì 120 phút, sau khi kiểm tra dao động tải. Những số này là **ví dụ thiết kế nội bộ**, không phải khuyến nghị cứng của Atlassian.

### Đếm thời gian của hoạt động tương tác

Với chức năng remote access được hỗ trợ, tài liệu Atlassian cho biết cả thời gian **chờ tại `remote-access`** và thời gian bạn đang kết nối phiên từ xa cũng được tính vào `max-time`. Không dùng remote debugging như một cách để kéo dài step vô hạn.

## 7. Cấu hình tài nguyên bằng `size`

Trên **Bitbucket Cloud infrastructure**, `size` quyết định quy mô tài nguyên build. `1x` là mức mặc định; `2x` có nhiều RAM hơn, còn `4x` và các mức cao có thêm CPU/đĩa theo bảng phân bổ hiện hành.

### Bảng tài nguyên theo tài liệu Atlassian

| `size` | CPU theo bảng phân bổ | RAM tổng cho step và services | Dung lượng volume |
| --- | ---: | ---: | ---: |
| `1x` | 2 vCPU | 4 GB | 64 GB |
| `2x` | 4 vCPU | 8 GB | 64 GB |
| `4x` | 8 vCPU | 16 GB | 256 GB |
| `8x` | 16 vCPU | 32 GB | 256 GB |
| `16x` | 32 vCPU | 64 GB | 256 GB |
| `24x` | 48 vCPU | 96 GB | 256 GB |
| `32x` | 64 vCPU | 128 GB | 256 GB |

Các con số trên mô tả **cấp tài nguyên theo bảng cấu hình chính thức**, không đảm bảo script của bạn luôn sử dụng trọn vẹn CPU hoặc chạy nhanh theo cùng tỷ lệ. Tài liệu còn lưu ý có mức CPU chia sẻ ở size nhỏ và bảo đảm CPU riêng ở các mức cao phù hợp. Các mức **`4x` trở lên** được Atlassian giới hạn cho một số gói trả phí như Standard/Premium; hãy kiểm tra quota và gói workspace trước khi chọn.

### Cấu hình toàn cục

```yaml
options:
  size: 2x

pipelines:
  default:
    - step:
        name: Build with 2x resources
        script:
          - echo "Use the configured resources"
```

### Chỉ tăng size cho step thực sự cần

```yaml
options:
  size: 1x

pipelines:
  default:
    - step:
        name: Lint on 1x
        script:
          - echo "Fast lint"
    - step:
        name: Heavy compile on 2x
        size: 2x
        script:
          - echo "Heavy compilation"
```

Đừng tăng toàn bộ workflow lên `4x` chỉ vì một step biên dịch bị thiếu RAM. Chọn mức **đúng nguyên nhân** và đo lại sau thay đổi.

## 8. Tài nguyên step khác tài nguyên của service container

Một step có thể chạy cùng **database**, **Redis** hoặc **Docker service**. RAM do `size` cấp được chia giữa **build container** chạy `script` và các **service containers**; không phải toàn bộ RAM 8 GB của `size: 2x` đều dành riêng cho Node/Python/Java của bạn.

Theo tài liệu Atlassian:

- Với `1x`, RAM tổng mặc định là **4096 MB**.
- Với `2x`, RAM tổng là **8192 MB**.
- Một service container thường được cấp **1024 MB mặc định**, nhưng có thể cấu hình bộ nhớ riêng.
- Build container cần **tối thiểu 1024 MB** cho lệnh và overhead.
- Các service cộng với build container **không được vượt** tổng RAM của step.

### Bài toán phân bổ bộ nhớ

Giả sử step `1x` chạy:

```text
Tổng RAM step:                4096 MB
PostgreSQL service:           1024 MB
Docker service:               1024 MB
RAM còn lại cho build:        2048 MB
```

Nếu build Java cần 3 GB RAM, tăng `max-time` từ 30 lên 120 phút **không giải quyết** việc bị OOM. Phải đo heap, bộ nhớ service và quyết định tăng `size`, giảm sử dụng RAM hoặc tách công việc.

### Ví dụ cấp RAM riêng cho database

```yaml
image: node:22

definitions:
  services:
    postgres:
      image: postgres:16
      memory: 2048
      variables:
        POSTGRES_DB: integration_test
        POSTGRES_USER: ci_runner
        POSTGRES_PASSWORD: $CI_POSTGRES_PASSWORD

pipelines:
  default:
    - step:
        name: Integration tests with database
        size: 2x
        max-time: 30
        services:
          - postgres
        script:
          - npm ci
          - npm run test:integration
```

Ví dụ giả định dự án có script `test:integration`, biến **`CI_POSTGRES_PASSWORD` được cấp bằng secured variable**, và test biết cách kết nối tới service đã khởi động. RAM 8192 MB của `2x` trừ 2048 MB phân cho PostgreSQL thì còn khoảng 6144 MB cho build và các thành phần khác nếu không có service bổ sung. Trong thực tế cần kiểm tra startup/health của database, vì khai báo service không tự đồng nghĩa dịch vụ đã sẵn sàng nhận kết nối.

**Docker service hoặc các pipe** có thể tiêu thụ tài nguyên riêng; lỗi `Container 'docker' exceeded memory limit` thường yêu cầu kiểm tra/cấp RAM cho **service Docker**, không chỉ tăng size của step. Các runner có cơ chế tài nguyên khác nhau: `size` không có tác dụng tương đương trên **shell runners** (Windows PowerShell, macOS shell, Linux shell) vốn sử dụng tài nguyên host; Docker self-hosted và cloud runners có quy tắc áp dụng riêng.

## 9. Thời gian thực thi và chi phí build minutes

Tăng `size` có thể cải thiện throughput, nhưng cũng tăng **hệ số tính build minutes**. Theo tài liệu Atlassian, `2x` có hệ số 2, `4x` có hệ số 4, các mức cao hơn áp dụng hệ số tương ứng.

Một mô hình đơn giản:

\[
\text{Build minutes tiêu thụ} \approx
\text{Thời gian chạy (phút)} \times \text{Hệ số size}.
\]

| Cách chạy ví dụ | Thời gian step thực tế | Hệ số | Build minutes xấp xỉ |
| --- | ---: | ---: | ---: |
| `1x`, chưa tối ưu | 12 phút | 1 | 12 |
| `2x`, nhanh hơn | 7 phút | 2 | 14 |
| `4x`, rất nhanh | 4 phút | 4 | 16 |

Số liệu này **giả định** để học cách đánh đổi, không phải kết quả benchmark hoặc bảng giá. `4x` có thể giảm thời gian chờ PR nhưng tiêu thụ nhiều build minutes hơn `1x`. Chi phí thực tế phụ thuộc gói, các định mức, cách Atlassian tính thời gian và số lần chạy.

### Khi nào tăng size có ích?

- Biên dịch lớn/webpack/TypeScript hoặc test song song có thể thực sự dùng nhiều CPU/RAM.
- Step đang OOM do thiếu RAM **build container**, sau khi đã đo service memory.
- Công việc cần tài nguyên tạm thời để giảm thời gian chờ review.

### Khi nào size cao không giải quyết được?

- Download dependency chậm do mạng hoặc registry.
- Mỗi lần chạy clone quá nhiều lịch sử hoặc file LFS.
- Test đang chờ external API, database hoặc timeout không liên quan CPU/RAM.
- Script tuần tự không song song hóa được; tăng CPU chưa chắc giúp nhanh hơn.
- Lỗi do **giới hạn memory của service Docker** mặc dù build container còn dư RAM.

**Tối ưu tốt nhất** là giảm công việc không cần thiết và cấu hình tài nguyên dựa trên dữ liệu, không tăng `size` theo cảm giác.

## 10. Ví dụ YAML kết hợp cả clone depth, max-time và size

Giả sử repository Node.js có `package-lock.json`, `npm test` và `npm run build`. Nhóm muốn:

- Nhánh thông thường chạy test nhanh với lịch sử Git nông;
- `main` chạy test và một step dùng **full history** để tạo version metadata;
- Step build nặng trên `main` nhận thêm RAM;
- Một custom pipeline chỉ xem metadata và **không clone mã**.

```yaml
image: node:22

# Clone shallow theo mặc định cho các step phù hợp.
clone:
  depth: 20

# Mặc định cho tất cả step trừ khi được override.
options:
  max-time: 30
  size: 1x

pipelines:
  default:
    - step:
        name: Fast checks
        max-time: 12
        script:
          - node --version
          - npm ci
          - npm test

  branches:
    main:
      - step:
          name: Tests with full Git history
          clone:
            depth: full
          max-time: 30
          script:
            - git rev-parse --is-shallow-repository
            - git describe --tags --always
            - npm ci
            - npm test

      - step:
          name: Resource-heavy build
          size: 2x
          max-time: 45
          script:
            - npm ci
            - npm run build

  custom:
    show-pipeline-metadata:
      - step:
          name: Metadata only
          clone:
            enabled: false
          max-time: 5
          script:
            - printf 'commit=%s\n' "$BITBUCKET_COMMIT"
```

### Giải thích đúng phạm vi

| Thành phần | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `clone.depth: 20` ở root | Step thông thường chỉ cần lịch sử nông. | Không áp dụng giống hệt trong mọi tình huống PR pipeline. |
| `options.max-time: 30` | Mặc định 30 phút/step. | Step có `max-time` riêng sẽ ghi đè. |
| `options.size: 1x` | Không dùng tài nguyên lớn cho mọi step. | Theo bảng tài nguyên đang áp dụng. |
| `default` / Fast checks | Test đơn giản trên những branch không khớp rule riêng. | Không tự đại diện cho mọi loại trigger. |
| `branches.main` / Full history | Lấy lịch sử đầy đủ để chạy `git describe`. | Tăng thời gian clone nhưng tránh thiếu tag cũ. |
| `branches.main` / Heavy build | Chỉ build step tăng lên `2x`, timeout 45 phút. | Step này vẫn dùng clone depth mặc định 20; không thừa hưởng full clone của step trên. |
| `custom.show-pipeline-metadata` | Chạy theo cơ chế custom và không clone mã. | Không tự kích hoạt chỉ vì push branch. |

**Không sao chép mù quáng:** Phiên bản Node, scripts và `main` phải đúng repository thực. Nếu build cần output của step trước, phải khai báo `artifacts`. Mẫu không dùng deployment, không chứa secret và không thay thế phê duyệt phát hành.

### Nếu step vẫn cần cùng dữ liệu mà không nên clone lại?

Bitbucket cho phép truyền artifact từ step tạo sang step tiêu thụ. Ví dụ build một lần ở step A, lưu `dist/**`, sau đó step B dùng `clone.enabled: false` và tải artifact để kiểm tra gói, **nếu không cần đọc mã nguồn hay Git metadata**. Đây là tối ưu có ích nhưng phải kiểm chứng workflow cụ thể và quyền sử dụng artifact; không coi artifact là một bản sao hoàn chỉnh của repository.

## 11. Cách đo và tối ưu trước khi tăng giới hạn

### Tách thời gian của các giai đoạn

Trong **Pipelines → chọn một lần chạy → step → Build Setup / Build logs**, hãy đo:

1. **Queue/wait:** step chờ runner phù hợp hoặc chờ slot.
2. **Build Setup:** clone Git, tải image, chuẩn bị môi trường.
3. **Script:** cài dependency, compile, test, scan.
4. **Artifact upload/download:** lưu hoặc chuyển output nếu cấu hình.
5. **Tổng thời gian và build minutes:** đọc thông tin của giao diện tương ứng.

Một step có `max-time: 30` không được coi là “script chạy 30 phút” nếu phần lớn sự chậm trễ nằm ở queue, image pull hoặc Git clone. Phân biệt log và thời gian theo từng giai đoạn trước khi quyết định.

### Phép đo cơ bản trong script

```bash
echo "Commit: $BITBUCKET_COMMIT"
git rev-parse --is-shallow-repository
git log -1 --oneline
du -sh .git

date -u
npm ci
date -u
npm test
date -u
```

Các lệnh chỉ mang tính minh họa cho container Linux có `date`, `du` và Git. Không đưa `env`, token hoặc private key vào log để đo. Muốn chính xác hơn, dùng hệ thống metrics/build timing, ghi nhãn commit, nhánh, step size, clone depth và kết quả của mỗi lần chạy.

### Thử nghiệm có kiểm soát

| Lần thử | Clone depth | `size` | `max-time` | Điều cần so sánh |
| --- | --- | --- | --- | --- |
| A: Baseline | 50 (mặc định) | `1x` | 120 (mặc định) | Clone time, script time, pass/fail, build minutes. |
| B: Giảm history | 20 | `1x` | 120 | Thời gian setup, lỗi Git/tag, tính đúng đắn. |
| C: Tăng tài nguyên | 20 | `2x` | 120 | Thời gian CPU, OOM, build minutes, kết quả test. |
| D: Giới hạn phù hợp | 20 | `1x` hoặc `2x` | 15 hoặc 30 | Có giảm thời gian phát hiện job treo mà không tăng lỗi giả? |
| E: Full-history riêng | Step cần thiết dùng `full` | Theo step | Theo step | Tool Git đúng hơn, mức tăng setup có chấp nhận được không? |

Để tránh kết luận sai, so sánh nhiều lần chạy trên cùng commit hoặc workload tương đương, ít nhất kiểm tra **median và p95**. Đừng chọn cấu hình chỉ vì một lần chạy nhanh ngẫu nhiên do cache nóng hoặc runner vừa rảnh.

### Câu hỏi trước khi điều chỉnh

- Tốc độ chậm vì Git, network, dependency cache, CPU, memory, disk hay service ngoài?
- Script có cần đủ tag/history hay chỉ cây mã hiện tại?
- Có thể chia bước lớn thành step nhỏ hoặc chạy song song an toàn không?
- OOM xảy ra ở **build container** hay service Docker/database?
- Mức `size` mới có tăng chi phí vượt lợi ích tiết kiệm thời gian?
- Thay đổi có làm yếu khả năng kiểm tra PR hoặc che lỗi test không?

## 12. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Khả năng cần kiểm tra | Hướng giải quyết |
| --- | --- | --- |
| `git describe` không tìm thấy tag mong đợi | Shallow clone thiếu tag/commit cũ, tag chưa fetch. | Kiểm tra `git rev-parse --is-shallow-repository`; cân nhắc `depth: full` tại step cần version. |
| `git merge-base` thất bại | Lịch sử hoặc nhánh đích chưa có trong clone. | Kiểm tra refs, fetch đúng nhánh và tăng depth có kiểm soát. |
| `shallow update not allowed` khi push sang remote ngoài | Remote đích không nhận update từ shallow history. | Xác minh hướng push, quyền, thử full clone nếu đây là thao tác được phép. |
| Rerun commit cũ báo `commit could not be found` | Force-push xóa ref/commit, hoặc clone nông không nhìn thấy commit. | Phân biệt hai nguyên nhân; nếu commit không còn trên remote, full clone cũng có thể không tìm lại được. |
| Đặt `depth: 1` nhưng PR pipeline vẫn clone sâu | PR pipeline cần merge source/destination trong Build Setup. | Đây có thể là hành vi có chủ đích, không đơn giản là YAML lỗi. |
| `Exceeded build time limit` | Step vượt `max-time`, lệnh treo hoặc chạy quá lâu. | Đọc thời gian từng lệnh, sửa bottleneck, chỉ tăng timeout khi hợp lý. |
| Timeout dù vừa tăng RAM | Lỗi network/API, deadlock, test treo hoặc service chưa sẵn sàng. | Phân loại bằng log, không chỉ tăng `size`. |
| Build bị killed / exit code 137 | Có thể OOM hoặc bị SIGKILL; cần xác minh log/tài nguyên. | Xem build container và services, memory usage, tách hoặc tăng tài nguyên. |
| `Container 'docker' exceeded memory limit` | Docker service dùng vượt RAM được cấp. | Cấu hình `definitions.services.docker.memory` phù hợp, kiểm tra tổng RAM step. |
| Tăng `size: 2x` nhưng database vẫn lỗi | Service chưa đủ RAM/đang khởi động/sai kết nối. | Kiểm tra service-specific memory, logs, readiness và biến môi trường. |
| Thêm `size: 4x` nhưng YAML bị từ chối | Gói workspace hoặc loại runner không hỗ trợ. | Kiểm tra gói Standard/Premium và khả năng runner đang dùng. |
| `size` không thay đổi host của shell runner | Shell runner dùng tài nguyên máy tự quản lý. | Điều chỉnh tài nguyên host, runner settings, concurrency và isolation. |
| Pipeline chậm dù step nhanh | Queue chờ runner hoặc quá nhiều build đồng thời. | Xem thời gian queue, tình trạng runner/quota, giảm build trùng. |
| Build minutes tăng sau tối ưu | Hệ số size cao hơn lợi ích giảm thời gian thực. | So sánh tổng phút tiêu thụ và độ trễ review trước/sau. |
| Tắt clone để tăng tốc, script báo thiếu `package.json` | `clone.enabled: false` bỏ qua checkout mã. | Chỉ tắt ở step không cần repo hoặc tải artifact cần thiết. |

### Chẩn đoán theo thứ tự

```text
1. Đúng repository, branch/PR, commit SHA và YAML trong commit đó?
2. Step chạy trên Bitbucket Cloud hay self-hosted runner (Docker/shell)?
3. Tắc ở queue, Build Setup, script hay artifact?
4. Clone có shallow không? Lệnh nào thực sự cần lịch sử dài?
5. Step có max-time cụ thể hay đang dùng options/default?
6. Size hiện tại, CPU/RAM/đĩa được phép và quota workspace là gì?
7. Build container, Docker service hay DB service đang thiếu RAM?
8. Kết quả test và merge checks trên commit mới nhất có đạt không?
9. Thay đổi một thông số, đo nhiều lần, rồi mới quyết định cấu hình cuối.
```

## 13. Lưu ý riêng cho self-hosted runners và độ tin cậy

Bitbucket Cloud có **Cloud-hosted steps** và các kiểu **self-hosted runner**. Cùng một YAML có thể tạo ra hành vi khác khi step được gắn `runs-on`:

```yaml
pipelines:
  default:
    - step:
        name: Linux Docker self-hosted example
        runs-on:
          - self.hosted
          - linux
        clone:
          depth: 20
        max-time: 30
        script:
          - echo "Run on a matching trusted runner"
```

Chỉ sử dụng cấu hình này nếu tổ chức đã đăng ký runner có **đúng labels** và bạn được cấp quyền dùng nó. Step sẽ chờ một runner phù hợp hoặc thất bại khi không có runner online/đúng nhãn theo chính sách hiện hành.

- **Linux Docker self-hosted:** một số lựa chọn `size` và memory allocation áp dụng theo quy tắc runner; cần kiểm tra trần riêng của runner và tài nguyên host.
- **Linux shell, Windows PowerShell, macOS shell:** `size` không cấp thêm CPU/RAM vật lý. Giới hạn thực phụ thuộc máy host, tiến trình chạy song song và quản trị vận hành.
- **Quá tải runner:** tăng `max-time` không tạo thêm runner và không giải phóng queue. Cần kiểm tra số runner, labels, concurrency và throughput.
- **An toàn:** runner tự quản lý có thể truy cập mạng nội bộ, file system hoặc credential; chỉ chạy code đáng tin, kiểm soát quyền và không đặt secret production vào PR tùy ý.
- **Giám sát:** phân biệt lỗi runner bị mất kết nối, hết đĩa host, thiếu bộ nhớ với lỗi thực thi script.

Một mục tiêu của tối ưu tài nguyên là **ổn định và khả năng lặp lại**, không chỉ tốc độ. Với repo có PR từ fork hoặc contributor chưa được tin cậy, cần chính sách riêng trước khi cho phép job chạy trên runner có tài nguyên nhạy cảm.

## 14. Tình huống nhóm: từ CI chậm và lỗi ngẫu nhiên đến cấu hình có căn cứ

**Tình huống giả định:** Nhóm phát triển API đặt `max-time: 120`, `size: 1x`, clone mặc định. PR liên tục mất 30 phút mới có kết quả; step test tích hợp đôi khi bị OOM. Một số step cần tag phát hành để tạo changelog.

Nhóm thu thập dữ liệu:

| Step | Thời gian quan sát | Vấn đề | Thay đổi nên thử |
| --- | --- | --- | --- |
| Unit tests | 4–6 phút | Chủ yếu cài dependency. | Giữ `1x`, thử clone depth thấp và cache hợp lý; `max-time: 12`. |
| Integration tests | 15–22 phút | DB service và build container dùng gần hết RAM. | Đo memory của cả hai, thử `2x` và service memory rõ ràng; timeout khoảng 35 phút. |
| Release changelog | 2–8 phút | `git describe` thiếu tag khi shallow. | Chỉ step này dùng `clone.depth: full`; so sánh thời gian clone. |
| Artifact upload | 3–5 phút | Tệp debug quá lớn. | Chỉ giữ artifact cần thiết, giảm kích thước và dùng lưu trữ riêng khi phù hợp. |

Quy trình cải thiện:

1. Đọc log để xác định **nguyên nhân** trước khi tăng size/timeout.
2. Giảm depth cho unit tests nếu lệnh không cần Git history; kiểm tra kết quả không đổi.
3. Tăng size **chỉ** cho integration step có bằng chứng thiếu RAM; điều chỉnh memory của DB/Docker service.
4. Dùng full clone **riêng** cho changelog; ghi rõ thời gian chuẩn bị tăng bao nhiêu.
5. Đặt max-time theo thời gian bình thường cộng biên độ hợp lý, không cho test treo hàng giờ.
6. Chạy lại trên cùng commit/workload, xem **p95, pass rate, OOM và build minutes**.
7. Đưa thay đổi YAML qua PR, review và merge checks như mã nguồn bình thường.

**Kết luận đúng:** Tối ưu là khi người review nhận bằng chứng sớm hơn, pipeline vẫn đầy đủ/đúng và mức chi phí có thể chấp nhận — không đơn thuần khi YAML dùng `depth: 1` hoặc `size: 8x`.

## 15. Bài thực hành

**Bối cảnh:** Repository sandbox `acme-dev/orders-api-sandbox` dùng Bitbucket Cloud. Mã có unit tests chạy được và một script tạo thông tin phiên bản từ Git tags. Nếu không có repository thực hành, chỉ viết YAML và phân tích kịch bản trên giấy; không thay đổi production branch.

### Phần A — Viết cấu hình

1. Ở gốc YAML đặt `clone.depth: 20`.
2. Đặt mặc định `options.max-time: 30` và `options.size: 1x`.
3. Tạo step `Unit tests` với `max-time: 10`, dùng shallow clone.
4. Tạo step `Generate release metadata` với `clone.depth: full`.
5. Tạo step `Build` có `size: 2x` và `max-time: 45`, chỉ khi build cần tài nguyên lớn.
6. Tạo custom pipeline/step không cần mã nguồn với `clone.enabled: false` và đọc `BITBUCKET_COMMIT`.
7. Xác nhận script, image, branch name và quyền phù hợp repository trước khi push thử.

### Phần B — Dự đoán kết quả

| Trường hợp | Câu hỏi cần trả lời |
| --- | --- |
| Step test mặc định không khai báo `clone` riêng. | Nó nhận depth bao nhiêu và từ đâu? |
| Step version đặt `depth: full`. | Vì sao có thể mất thời gian clone hơn? |
| Step build đặt `size: 2x` với PostgreSQL 1024 MB. | RAM nào được chia giữa build và service? |
| Step lint có `max-time: 8`, bị treo 10 phút. | Kết quả timeout ra sao? |
| PR pipeline bỏ qua depth đã cấu hình. | Tại sao Bitbucket có thể cần lịch sử để merge nhánh đích? |
| Shell runner chỉ có 4 GB RAM host. | `size: 8x` có làm host thành 32 GB không? |
| Step build 12 phút trên `1x`, 7 phút trên `2x`. | Build minutes theo mô hình tính đơn giản lần lượt là bao nhiêu? |
| Step metadata đã tắt clone nhưng chạy `git log`. | Vì sao lệnh có thể lỗi? |

### Phần C — Thử và ghi số liệu

Chọn **một branch sandbox** và tối đa hai cấu hình đủ điều kiện chạy. Ghi:

```text
Commit SHA:
Loại pipeline / step:
Runner type:
Clone depth:
Max-time:
Size:
Build Setup duration:
Script duration:
Build minutes:
Pass / fail:
Error type (nếu có):
```

So sánh kết quả trước/sau và viết một đoạn giải thích tối thiểu: **nút nghẽn ở đâu, thay đổi gì, nhanh hơn bao nhiêu, tốn thêm build minutes không, có ảnh hưởng độ tin cậy không**.

### Câu hỏi tự kiểm tra

1. `clone.depth` mặc định bao nhiêu commit? `full` khác `depth: 1` ở đâu?
2. `clone:` ở root khác `clone:` trong step thế nào?
3. Vì sao `git describe --tags` có thể không đầy đủ khi shallow clone?
4. Vì sao PR pipeline có thể không sử dụng clone depth như branch pipeline?
5. `max-time` tính theo phút hay giây? Mặc định và giới hạn cấu hình là gì?
6. `max-time` là tổng thời gian pipeline hay giới hạn một step?
7. RAM `size: 2x` có phải 8 GB dành riêng cho process build khi có services không?
8. Khi `Container 'docker' exceeded memory limit`, bước đầu cần kiểm tra gì?
9. Tăng từ `1x` lên `4x` có thể làm build minutes tiêu thụ thay đổi thế nào?
10. Tại sao `size` có thể không hiệu quả với shell runner?
11. Khi nào được tắt `clone.enabled`?
12. Lý do gì khiến step nhanh hơn nhưng lại không phải lựa chọn tối ưu?

**Gợi ý:** (1) 50; full lấy lịch sử đầy đủ thay vì một commit; (2) cấu hình chung so với ghi đè riêng; (3) thiếu tag/ancestor; (4) cần merge source/destination khi Build Setup; (5) phút, 120 mặc định và 1–720 theo tài liệu; (6) từng step; (7) không, RAM chia cho services; (8) memory riêng của Docker service và tổng RAM; (9) hệ số build minutes cao hơn; (10) phụ thuộc RAM/CPU host; (11) job thật sự không dùng mã hoặc Git data; (12) có thể tốn phút tính phí hơn hoặc bỏ mất kiểm tra quan trọng.

## 16. Checklist khi thay đổi cấu hình tài nguyên

- [ ] Đang chỉnh đúng `bitbucket-pipelines.yml` trên đúng branch/commit.
- [ ] `clone.depth` chỉ giảm khi các bước kiểm tra không cần lịch sử cũ.
- [ ] Step tính version/changelog đã kiểm tra tag và ancestor thực tế.
- [ ] Đã kiểm tra **PR pipeline exception** trước khi khẳng định depth có hiệu lực.
- [ ] Chỉ tắt `clone.enabled` ở step không phụ thuộc source code.
- [ ] Git LFS được bật có chọn lọc nếu cần file lớn.
- [ ] `max-time` được đặt ở `options` hoặc `step` đúng vị trí YAML.
- [ ] Timeout phù hợp với p95 và vẫn phát hiện job treo kịp thời.
- [ ] `size` phù hợp gói Bitbucket và loại runner đang dùng.
- [ ] RAM build container và tất cả service containers được tính chung.
- [ ] Đã phân biệt lỗi OOM trong build container với lỗi Docker/database service.
- [ ] Không dùng tăng CPU/RAM để che lỗi script, network hoặc dữ liệu test.
- [ ] Đã đo thời gian Build Setup, script, queue và build minutes trước/sau.
- [ ] Không để secret, log nhạy cảm hay quyền deploy vào job PR không được tin cậy.
- [ ] Kết quả test/scan và merge checks trên **commit HEAD mới nhất** vẫn đạt.
- [ ] Thay đổi YAML đã được code review và thử trên sandbox trước production.

## 17. Tài liệu tham khảo chính thức

- [Atlassian — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): `clone.depth`, `full`, `enabled`, `lfs`, clone ở root và từng step.
- [Atlassian — Global options](https://support.atlassian.com/bitbucket-cloud/docs/global-options/): `options.max-time`, `options.size`, giới hạn và bảng tài nguyên.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): cú pháp step, max-time, size, runtime và runner.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): cấu trúc và thuộc tính cấu hình YAML.
- [Atlassian — Databases and service containers](https://support.atlassian.com/bitbucket-cloud/docs/databases-and-service-containers/): phân bổ bộ nhớ giữa build container và services.
- [Atlassian — Cache and service container definitions](https://support.atlassian.com/bitbucket-cloud/docs/cache-and-service-container-definitions/): khai báo `definitions.services.*.memory`.
- [Atlassian — Clone depth not applying for pull request pipelines](https://support.atlassian.com/bitbucket-cloud/kb/clone-depth-not-applying-for-pull-request-pipelines/): ngoại lệ depth khi Build Setup merge source/destination.
- [Atlassian — Exceeded build time limit](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipeline-is-failing-with-exceeded-build-time-limit-error/): phân biệt timeout và cách chỉnh max-time.
- [Atlassian — Docker service memory error](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-container-docker-exceeded-memory-limit-error/): nguyên nhân và xử lý giới hạn RAM Docker service.
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/): giới hạn và cách chọn runner tự quản lý.
- [Atlassian — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): trạng thái, log, thời gian chạy và build minutes.

## Tổng kết

Muốn Bitbucket Pipelines vừa **nhanh, ổn định và tiết kiệm**, hãy đặt **clone depth vừa đủ** cho phần lớn step, dùng **`depth: full` có chọn lọc** khi cần lịch sử Git, thiết lập **`max-time` theo dữ liệu thực tế** và tăng **`size` chỉ ở bước có bằng chứng thiếu tài nguyên**. Đừng quên RAM step được chia cho service containers, tăng size thường tăng hệ số build minutes và PR pipeline có cơ chế clone đặc biệt để kiểm tra merge. Cuối cùng, mọi cải tiến đều phải được kiểm chứng bằng **đúng commit, thời gian chạy, chi phí và kết quả test/merge checks**, không chỉ nhìn một lần build xanh.
