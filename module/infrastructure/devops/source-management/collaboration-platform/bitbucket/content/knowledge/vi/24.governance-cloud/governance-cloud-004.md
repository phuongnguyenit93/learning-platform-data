# Theo dõi hạn mức Pipelines, lưu trữ LFS và Packages

## 1. Mục tiêu bài học

Bitbucket Cloud không chỉ là nơi lưu repository Git để cộng tác qua workspace, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook và runner. Khi nhiều nhóm dùng chung workspace hoặc tổ chức, việc **chạy CI/CD, giữ file lớn và xuất bản package** tạo ra những loại sử dụng tài nguyên khác nhau. Nếu không có người theo dõi, nhóm có thể gặp chi phí vượt định mức, pipeline bị chặn, Git LFS push thất bại hoặc không thể phân phối phiên bản package.

Bài học thuộc chương **Quản trị Cloud** của module `COLLABORATION_BITBUCKET`. Mục đích là giúp người quản trị, DevOps và chủ sở hữu repository **đọc đúng số liệu, dự báo, cảnh báo và xử lý có kiểm soát**.

Sau bài, bạn có thể:

- Nhận diện **bốn usage meters** của Bitbucket Cloud: **Pipelines Build Minutes**, **Git LFS Storage**, **Packages Storage**, **Packages Network**.
- Phân biệt **dòng sử dụng theo chu kỳ** (build minutes, network transfer) với **dung lượng đang lưu** (LFS, Packages Storage).
- Tra cứu usage trong **Atlassian Administration**, **Workspace settings** và chi tiết từng pipeline/repository, tùy gói, quyền và hệ thống billing.
- Tính gần đúng build minutes theo **thời gian chạy × step size**, kể cả parallel steps và các lần rerun.
- Đọc hạn mức tham khảo Free/Standard/Premium, phân biệt **included allowance**, **overage**, **usage pack**, **pay-as-you-go** và quyền chỉnh billing.
- Hiểu Git LFS pointer khác Git repository size, tránh xóa LFS object đang được branch/tag tham chiếu.
- Theo dõi số phiên bản, kích thước và lượt tải của **Bitbucket Packages** (OCI, Maven, npm, NuGet, PyPI).
- Lập bảng tiêu thụ và **ngưỡng theo dõi nội bộ**, điều tra nguyên nhân tăng đột biến, tối ưu pipeline mà không bỏ qua kiểm thử.
- Xây dựng quy trình dọn dữ liệu có **đánh giá tác động, backup, quyền phê duyệt và xác minh sau thay đổi**.
- Biết giới hạn của self-hosted runners, pipeline artifacts, cache và package registry để không tối ưu sai đối tượng.

> **Phạm vi và thời điểm:** **Bitbucket Cloud**, theo tài liệu Atlassian được tra cứu ngày **15/12/2026**. Từ **26/10/2026 tới hết tháng 3/2027**, Atlassian đang chuyển dần billing dạng pay-as-you-go của các gói monthly sang **Atlassian Administration**; vì vậy menu và mức tổng hợp có thể khác giữa các tổ chức. Mọi giá, quota và loại quyền dưới đây là **mốc tham khảo tại thời điểm tra cứu**, phải đối chiếu **plan, billing cycle, hợp đồng và usage screen thực tế** trước khi dự toán hoặc thay đổi thanh toán. Không có SPECIAL_NOTE bổ sung cho bài học này.

## 2. Mô hình bốn đồng hồ đo

```text
                     Bitbucket Cloud Organization
                                  |
                  Workspace(s) + Repository Git
                                  |
                +-----------------+------------------+
                |                                    |
          Pipelines CI/CD                      Files / Packages
                |                                    |
       Atlassian-hosted steps          +-------------+-------------+
                |                      |                           |
      PIPELINES BUILD MINUTES     Git LFS objects            Bitbucket Packages
            min / month               GB stored                  |
                |                      |                   +------+------+
    duration × size multiplier         |                   |             |
                |                LFS STORAGE         PACKAGES       PACKAGES
                |                                     STORAGE        NETWORK
                |                                     GB stored      GB egress/month
                +----------------------+--------------------------+
                                       |
                         Billing / usage dashboard
                          quota → trend → alert
                         investigate → optimize
```

### 2.1. Cách phân loại đo lường

| Meter | Đơn vị | Đo gì? | Đặc điểm |
| --- | --- | --- | --- |
| **Pipelines Build Minutes** | Phút tính phí trong **billing cycle** | Thời gian chạy step cloud-hosted có hệ số size | **Tích lũy theo kỳ**; build lặp lại làm tăng số phút |
| **Git LFS Storage** | **GB stored** | Tổng dung lượng LFS objects được lưu | **Dung lượng tồn**; lịch sử nhị phân có thể vẫn giữ nhiều phiên bản |
| **Packages Storage** | **GB stored** | Dung lượng package/image versions trong Bitbucket Packages | **Dung lượng tồn**; các phiên bản giữ lại làm tăng storage |
| **Packages Network** | **GB transferred** | Dữ liệu được **tải ra (egress)** từ Bitbucket Packages | **Tích lũy theo kỳ**; nhiều client/CI tải cùng package làm tăng lượng truyền |

Mấu chốt: Nếu chỉ nhìn một biểu đồ “GB” rồi kết luận đó là lượng lưu trữ, bạn có thể bỏ sót **Packages Network** vì đây là **data transfer**. Tương tự, số phút chạy CI theo đồng hồ không nhất thiết bằng số **billed build minutes**, vì step size có hệ số nhân.

### 2.2. Những thứ khác không tự bị tính vào bốn meters

Theo hướng dẫn quản lý billing của Atlassian, các hoạt động như **Git push/pull thông thường, xem code/diff, PR review, merge checks, branch permissions và repository hosting** không phải cùng một loại sử dụng của bốn meters kể trên. Tuy nhiên **repository Git size** vẫn có giới hạn kỹ thuật riêng: không được coi “Git repository storage không đo theo LFS” là “Git repository có dung lượng vô hạn”.

**Self-hosted runner** không tiêu thụ Pipelines cloud build minutes theo tài liệu, nhưng có **chi phí host, nhân sự, network, bảo mật**, và tùy trường hợp có chi phí **Premium runners/concurrency**. Vì thế việc “chuyển hết CI sang runner riêng để giảm phút” chưa chắc giảm tổng chi phí.

## 3. Kế hoạch Free, Standard, Premium và các hạn mức cần ghi nhớ

### 3.1. Build minutes và Git LFS included allowances

Bảng số tham khảo theo tài liệu **Limitations of Bitbucket Pipelines** và **Storage policy for Git LFS**:

| Gói Bitbucket Cloud | Build minutes có sẵn / tháng | LFS storage có sẵn |
| --- | ---: | ---: |
| **Free** | 50 phút | 1 GB |
| **Standard** | 2.500 phút | 5 GB |
| **Premium** | 3.500 phút | 10 GB |

Đối với **Academic** hoặc hợp đồng đặc biệt, giới hạn có thể khác; tài liệu LFS đề cập một mức riêng cho Academic. Các mức nêu trên là điểm bắt đầu để lập kế hoạch, **không phải số dư còn lại của một workspace cụ thể**.

Atlassian cũng ghi nhận:
- Tối đa **100 steps/pipeline** theo trang giới hạn tại thời điểm tra cứu.
- Giới hạn số **concurrent steps**, step size, memory và thời gian tùy plan và cách chạy.
- Push đồng thời hơn **5 refs** trong một sự kiện có thể không kích hoạt Pipelines để tránh tiêu hao phút bất ngờ.
- Với Free, giới hạn sử dụng và **overage protection** khác gói trả phí; không lập kế hoạch dựa trên khả năng mua vượt mức như Standard/Premium.

**Quyết định quản trị:** Trước khi thay `size` hoặc tăng parallel builds, kiểm tra hạn mức concurrency, quota và billing ở workspace thực. Bảng giá ngoài trang marketing có thể cập nhật nhanh hơn tài liệu cũ.

### 3.2. Bitbucket Packages chỉ trên Standard/Premium

**Bitbucket Packages** là registry tích hợp của Bitbucket Cloud, hỗ trợ container/OCI images, Maven, npm, NuGet và PyPI theo tài liệu hiện hành. Tính năng này yêu cầu **Standard hoặc Premium**, với mức storage/network và điều kiện sử dụng theo plan.

Trong bài này **không cố định một con số GB included cho Packages** vì mức hợp đồng và allowance có thể được quản lý khác nhau theo thời điểm migration/organization. Người quản trị phải xem hai meters riêng:

- **Packages Storage allowance**.
- **Packages Network allowance**.

Nếu chưa có tab Packages trong Free workspace, không giả định rằng không có chi phí phần mềm phân phối nào khác: registry bên ngoài có billing độc lập.

### 3.3. Overage khác included allowance

Theo trang **Manage your plan and billing** tại thời điểm bài học:

| Sử dụng vượt allowance | Mốc giá tham khảo |
| --- | --- |
| Cloud Pipelines build minutes | **10 USD / 1.000 build minutes bổ sung** |
| Git LFS storage | **10 USD / 100 GB LFS bổ sung mỗi tháng** |
| Bitbucket Packages Storage | **0,35 USD / GB / tháng** bổ sung |
| Bitbucket Packages Network | **0,70 USD / GB transferred** bổ sung |

Không tự tính số tiền phải trả từ bảng khi chưa biết **currency, kỳ thanh toán, mức included, mức tròn tính phí, hợp đồng, thuế, prepaid packs và pay-as-you-go settings**. Mức giá này là mốc từ tài liệu chính thức tháng 12/2026, không phải báo giá cố định cho mọi tenant.

### 3.4. Dung lượng repository Git và LFS là hai giới hạn khác

Bitbucket Cloud có **ngưỡng repository size riêng**: Atlassian khuyến nghị Git repository dưới khoảng **2 GB** và nêu ngưỡng kỹ thuật **4 GB** cho repository trên các gói liên quan. Free còn có những quy tắc tổng dung lượng workspace riêng theo tài liệu gần đây. Đây là giới hạn của Git repository, **không phải** hạn mức Git LFS; đẩy binary trực tiếp vào Git để tránh LFS meter có thể đẩy repository tới giới hạn Git trước.

Không coi Git LFS là giải pháp để lưu mọi loại file:
- Source code/text trong Git thông thường.
- Asset lớn cần version cùng mã có thể dùng **Git LFS** khi đã đánh giá.
- Binary build/test nên vào **Pipelines artifacts** hoặc registry/storage theo mục tiêu.
- Container images và language dependencies nên vào **package registry** thay vì commit vào Git.

## 4. Xem usage trong Atlassian Administration và Bitbucket

### 4.1. Quy trình theo billing mới (organization)

Atlassian hướng dẫn:

1. Mở **https://admin.atlassian.com** bằng tài khoản có quyền phù hợp.
2. Chọn đúng **organization** nếu bạn thuộc nhiều tổ chức.
3. Vào **Billing and subscriptions**.
4. Chọn **Usage → Meters** (hoặc trang meter/subscription tương ứng ở giao diện hiện hành).
5. Chọn một trong bốn meter:
   - **Bitbucket Pipelines Build Minutes**
   - **Git LFS**
   - **Packages Storage**
   - **Packages Network**
6. Ghi lại **allowance, usage, phần vượt hạn, billing cycle** và xu hướng.
7. Đối chiếu tổ chức, linked subscriptions và workspace/repository liên quan trước khi giao trách nhiệm tối ưu.

Tại hệ thống billing mới, allowance có thể **gộp ở cấp organization** qua các subscriptions. Đừng lấy hạn mức một workspace rồi **cộng lại bằng tay** nếu dashboard đã tổng hợp hoặc hợp đồng dùng một pool. Người xem billing cần đúng **billing administrator** hoặc quyền tương đương; repo developer có Write không tự xem được hóa đơn.

### 4.2. Trong Bitbucket Cloud (workspace/repository)

Tài liệu mô tả các đường xem sau, tùy rollout:

- **Workspace settings → Plans and billing**: chọn meter cần xem.
- **Workspace settings → Pipelines usage**: bảng phút Pipelines theo repository cho current/previous billing period, theo điều kiện quyền/gói.
- **Workspace settings → Plan details**: plan, usage tổng hợp và billing cycle (ở một số giao diện billing cũ).
- **Workspace settings → Git LFS**: kiểm tra dung lượng LFS workspace.
- **Repository settings → Git LFS**: xem đối tượng LFS của một repository; quản trị viên có thể xem danh sách/điều kiện xóa.
- **Workspace/Project/Repository → Packages**: xem packages, versions, linked repository và metadata; storage/network tổng lấy từ meters, không suy chỉ bằng số package trong danh sách.
- **Repository → Pipelines → chọn run/step**: xem thời lượng, step size, rerun, cache và nguyên nhân tiêu thụ phút.

**Lưu ý về migration:** Các màn hình của tổ chức chuyển sang Atlassian Administration có thể không trùng tài liệu cũ dùng “Plan details”. Dùng tên chức năng **Usage/Meters/Pipelines usage** để định vị, không đánh giá tính năng bị mất khi chỉ đường menu thay đổi.

### 4.3. Ma trận vai trò truy cập

| Vai trò | Thông tin cần có | Khả năng điển hình |
| --- | --- | --- |
| Organization/Billing admin | Hóa đơn, pay-as-you-go, quota, linked subscriptions | Xem/điều chỉnh chính sách thanh toán theo quyền |
| Workspace admin/owner | Usage theo workspace, tổng Pipelines, LFS, group/repo | Điều phối owner và tối ưu giữa repo |
| Repository admin | Run history, pipeline config, LFS objects, linked packages | Đề xuất điều chỉnh CI, xử lý tệp theo quyền |
| Repository Write developer | Run logs, Git LFS usage local, đề xuất sửa `bitbucket-pipelines.yml` | Không tự mua pack, đổi billing hoặc xóa dữ liệu phát hành quan trọng |
| Security/FinOps | Báo cáo usage, tài sản package, xu hướng và rủi ro | Đánh giá chi phí, phê duyệt retention/budget |

Để rà soát chính xác, tránh gán quyền **workspace admin** cho mọi developer chỉ vì muốn họ xem usage. Có thể lập bảng/report với số liệu đã được bộ phận có quyền trích xuất, không tiết lộ secrets hay dữ liệu private.

## 5. Theo dõi Pipelines Build Minutes

### 5.1. Build minutes tính theo hệ số step size

Đối với cloud-hosted steps, Atlassian mô tả công thức gần đúng:

```text
Billed minutes ≈ actual step duration (minutes) × size multiplier

Workspace usage ≈ sum(billed minutes of every cloud-hosted step/run
                       in the billing cycle)
```

Ví dụ:

| Step | Thời lượng | Size | Phút tiêu thụ |
| --- | ---: | ---: | ---: |
| Lint | 3 phút | 1x | 3 phút |
| Unit test | 8 phút | 2x | 16 phút |
| Package | 6 phút | 1x | 6 phút |
| **Tổng một pipeline run** | **17 phút thực thi cộng dồn** | — | **25 phút tính phí** |

**Công thức**: `3 × 1 + 8 × 2 + 6 × 1 = 25` phút. Nếu PR này chạy lại 4 lần với thời lượng tương tự, tổng gần **100 billed minutes**. Nếu steps chạy parallel, wall-clock của pipeline có thể ngắn hơn nhưng usage vẫn **cộng phút của từng step**.

Đây là phép tính **đào tạo**, không phải engine billing chính thức: thời gian thực tế, làm tròn, setup/runtime và mức size cần đọc theo con số Bitbucket hiện trên step/usage.

### 5.2. Các yếu tố khiến usage tăng bất ngờ

- **Trigger trùng**: cùng commit vừa chạy `default`/`branches`, vừa chạy `pull-requests`.
- **Rerun nhiều lần** khi test flaky hoặc lỗi môi trường.
- **Step size** tăng từ 1x lên 2x/4x/8x mà runtime giảm không tương xứng.
- **Parallel steps** mở rộng nhưng không có điều kiện chạy riêng cho từng service.
- **Cache miss** do dependency version thay đổi hoặc cache bị xóa.
- **Build image** tải/cài toolchain mỗi lần, thay vì pin image hợp lệ.
- **Integration tests** treo do external service, retry không giới hạn.
- **Scheduled pipelines** chạy nhiều lần dù code không thay đổi.
- **Release branch/tag** kích hoạt job trùng với main trong một lần push.
- **Pipeline không fail fast**: lệnh lỗi bị nuốt qua `|| true`, khiến các step sau vẫn chạy vô ích.

### 5.3. Xem top repositories và chi tiết run

Từ **Workspace settings → Pipelines usage** (nếu khả dụng), quản trị viên xem:
1. Kỳ thanh toán hiện tại và trước đó.
2. Usage theo repository.
3. Repo tiêu thụ nhiều nhất.
4. Liên kết tới Pipelines của repo tương ứng.
5. Những build gần thời điểm tăng usage.
6. Step duration, size, rerun và các pattern trigger.

Nếu tổ chức chỉ có trang Usage/Meters, dùng số liệu đó làm tổng chuẩn, kết hợp thông tin Pipelines run để **phân bổ trách nhiệm**, không tự bịa báo cáo từng repo nếu màn hình chưa hỗ trợ.

### 5.4. Self-hosted không có nghĩa chi phí bằng 0

Bitbucket hỗ trợ **self-hosted runners** để chạy CI trên máy Linux Docker/Linux Shell/Windows/macOS của tổ chức. Các step đó **không bị trừ build minutes** theo tài liệu Bitbucket, nhưng:

- Máy/VM, CPU, RAM, disk và network vẫn có phí.
- Người quản trị phải vá OS, runner agent, Docker, build tools.
- Cần cô lập mã PR không tin cậy khỏi secrets và private network.
- Có thể có chi phí **Premium runners/concurrency** tùy tính năng đã bật.

Nếu chuyển một step từ cloud sang self-hosted, hãy đánh giá **TCO (total cost of ownership)** và tốc độ/độ tin cậy, không kết luận tiết kiệm chỉ từ Build Minutes meter.

## 6. Tối ưu Pipelines có kiểm soát

### 6.1. Chọn trigger vừa đủ, không bỏ kiểm thử bắt buộc

Để giảm trùng, xác định rõ:
- Lint/test khi push vào feature branch?
- Test khi PR mở/cập nhật?
- Test/scan trên `main` sau merge?
- Release/tag jobs được duyệt khi nào?
- Job nặng cần **custom/manual** hay chạy schedule?

Một pipeline theo commit có thể chạy hai lần nếu `default` và `pull-requests` cùng áp dụng. Tránh bỏ job đang được **merge checks** sử dụng chỉ để tiết kiệm minutes. Giảm trùng theo thiết kế trigger là tốt; bỏ review/test là tối ưu sai.

### 6.2. Dùng điều kiện `changesets` khi phù hợp

Ví dụ repository có thư mục `services/api` và `docs`, team muốn chỉ chạy test API khi code API hoặc build config liên quan đổi:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  pull-requests:
    "**":
      - step:
          name: Verify API when relevant paths change
          condition:
            changesets:
              includePaths:
                - "services/api/**"
                - "pom.xml"
                - "bitbucket-pipelines.yml"
          caches:
            - maven
          script:
            - mvn -B -ntp -pl services/api -am verify
```

**Đây là ví dụ cho Maven multi-module**, chỉ áp dụng nếu project thực sự có module `services/api`; phải kiểm tra `pom.xml`, dependencies và các file shared. Điều kiện `changesets` trên PR xét các commit thay đổi liên quan theo tài liệu; với pipeline không phải PR, quy tắc có thể chỉ xét commit cuối nên dễ **bỏ sót tác động** nếu push nhiều commits.

**Không dùng path filter cho các kiểm tra bắt buộc như secret scan trên toàn repo** nếu rủi ro phụ thuộc vào file ngoài danh sách. Nếu step bị skipped, cần hiểu merge checks của đội sẽ đọc kết quả đó thế nào.

### 6.3. Sử dụng caches chính xác

Ví dụ Maven:

```yaml
caches:
  - maven
script:
  - mvn -B -ntp clean verify
```

Cache `~/.m2/repository` giảm thời gian tải dependency nếu reuse được. Nhưng:
- Cache không phải artifact version đã được duyệt.
- Cache có thể trống hoặc hết hạn; build vẫn phải đúng khi không có cache.
- Không lưu token/credentials trong caches hoặc artifacts.
- Cache sai key/path có thể làm build chậm, nhưng **không** nên sửa bằng cách bỏ qua test.

### 6.4. Giảm thời gian mà không giảm chất lượng

| Hành động | Khi hữu ích | Kiểm soát bắt buộc |
| --- | --- | --- |
| Pin Docker image hợp lệ | Tránh cài compiler/dependencies từ đầu | Update và scan image theo lịch |
| Cache dependencies | Ít thay đổi lockfile/POM | Build pass khi cache trống |
| Tách fast tests và slow tests | Có nhiều tầng kiểm thử | Không để PR thiếu kiểm tra bắt buộc |
| Path-based `condition` | Monorepo nhiều service | Rà soát phạm vi changesets/shared code |
| Build một lần, dùng artifacts | Nhiều steps cần cùng binary | Không rebuild ra binary khác ngoài kiểm soát |
| Tối ưu flaky tests | Nhiều rerun | Sửa nguyên nhân thay vì auto-retry vô hạn |
| Tối ưu size | Step dư CPU/RAM | Đo runtime và billed minutes trước/sau |
| Dùng custom/scheduled job | Kiểm thử nặng không cần mọi push | Đảm bảo lịch/approval đáp ứng chính sách |
| Self-hosted runner | Cần private network/hardware hoặc quy mô ổn định | Tính cả TCO, bảo mật và capacity |

## 7. Theo dõi Git LFS Storage

### 7.1. LFS pointer không phải file nhị phân thật

Git LFS (Large File Storage) là phần mở rộng Git dùng **pointer file nhỏ** nằm trong Git tree; dữ liệu nhị phân được đặt trong **LFS object storage**. Đặt một file `design.psd` vào LFS không có nghĩa Git repository sẽ tăng đúng bằng dung lượng PSD đó; đồng thời mỗi phiên bản nhị phân mới có thể tạo thêm dữ liệu lưu trên LFS.

```text
Repository Git:
  assets/design.psd  -> LFS POINTER
                         oid sha256:...
                         size 104857600
                               |
                               v
                      Bitbucket LFS storage
                      binary object ~100 MB
```

Một asset có nhiều phiên bản khác nhau có thể chiếm dung lượng lớn hơn file mới nhất. Xóa file ở working tree hoặc xóa một commit mới **không tự xóa mọi LFS object cũ** đang nằm trong storage/historical pointers.

### 7.2. Kiểm tra usage LFS ở đâu?

Đối với workspace admin:
1. Mở **Workspace settings → Git LFS**, hoặc meter Git LFS trong **Billing/Usage**.
2. Ghi dung lượng đang dùng, allowance, ngưỡng, thời điểm thống kê.
3. Phân bổ theo repository nếu UI hỗ trợ.
4. Trong repo có quyền admin, mở **Repository settings → Git LFS** để xem danh sách objects/size và hành động quản lý.
5. Đối chiếu các repo/video/binary lớn với owner trước khi đề xuất xóa.

Ở local, các lệnh sau giúp hiểu **những file LFS được clone hiện tại tham chiếu**, không thay thế số usage toàn workspace trên server:

```bash
git lfs version
git lfs ls-files
git lfs status
git lfs track
git status
```

`git lfs ls-files` có thể liệt kê các tệp LFS tương ứng refs hiện có trong clone, nhưng **không thể tính chính xác tổng storage remote từ một clone local** vì các refs, forks hoặc lịch sử và đối tượng lưu server có thể khác.

### 7.3. Quy tắc chi phí và sự cố quota

Theo tài liệu Atlassian tại thời điểm tra cứu:
- Free có khoảng **1 GB**, Standard **5 GB**, Premium **10 GB** LFS included storage.
- Gói trả phí có thể tự được tính thêm **100 GB** khi vượt allowance theo chính sách billing hiện hành.
- Khi push file mới **vượt storage limit**, Bitbucket có thể **từ chối LFS push**.
- Billing về LFS là **GB stored**, không phải GB tải xuống như Packages Network.

Không nhầm một lỗi `HTTP 413` hoặc lỗi giới hạn kích thước file với hết quota LFS: cần đọc **mã lỗi thực và meter hiện tại**.

## 8. Chọn Git LFS hay nơi lưu binary khác?

| Nội dung | Nơi thường phù hợp | Vì sao |
| --- | --- | --- |
| Source code và config văn bản | Git repository | Diff/merge theo Git |
| Tệp thiết kế lớn phải version cùng dự án | Git LFS | Pointer lưu trong Git, binary ngoài Git |
| Installer/JAR build bởi CI | Package registry/Downloads | Tách output build khỏi source history |
| Docker/OCI image | Bitbucket Packages hoặc container registry khác | Pull theo version/digest |
| Unit-test report vài ngày | Pipelines artifact | Tạm theo pipeline run (thường 14 ngày) |
| Bộ dữ liệu rất lớn hoặc immutable backup | Object storage/registry chuyên dụng | Retention/lifecycle riêng, không phình LFS vô hạn |

**LFS không phải kho artifact dành cho mọi file.** Đưa binary release thay đổi mỗi ngày vào LFS sẽ giữ nhiều object và tăng storage, trong khi package manager không đọc trực tiếp LFS pointer như một registry.

### 8.1. Bật LFS cho loại file thích hợp

```bash
# Chỉ tại clone lab được cấp quyền:
git lfs install
git lfs track "*.psd"
git lfs track "*.blend"

# Xem .gitattributes được tạo/chỉnh:
git lfs track
git status
```

`git lfs track` ghi chính sách vào `.gitattributes`. Team phải review và commit `.gitattributes` để đồng đội dùng cùng quy tắc. Việc theo dõi pattern từ hôm nay **không tự chuyển toàn bộ lịch sử binary đã commit trước đó**; di chuyển lịch sử là một dự án riêng, có thể rewrite Git SHAs và yêu cầu phối hợp.

## 9. Dọn Git LFS: thao tác nguy hiểm cần phê duyệt

### 9.1. Không xóa object đang được lịch sử tham chiếu

Theo Atlassian, xóa object LFS khỏi server bằng trang repository Git LFS là **hành động phá hủy**:

- File nhị phân trong LFS storage bị xóa.
- **Pointer file trong Git history vẫn còn**.
- Những branch/tag/commit tham chiếu pointer đó có thể không tải được nội dung tương ứng khi checkout.
- Chỉ xóa pointer bằng rewrite Git history/BFG không có nghĩa object trong LFS storage tự biến mất.
- Một số tùy chọn “skip LFS download errors” chỉ che lỗi và để lại pointer, khiến build/test sai mà không báo thất bại rõ.

**Vì vậy không dùng `Delete LFS file` làm nút dọn rác hàng loạt** khi chưa chứng minh object không còn cần cho release, kiểm toán, nhánh đang hoạt động, tag hoặc bản clone của đồng đội.

### 9.2. Quy trình giảm storage an toàn

1. Export **LFS usage và danh sách objects** có kích thước lớn.
2. Gắn từng object/repository với owner, môi trường sử dụng, retention và mục đích nghiệp vụ.
3. Xác định branch/tag/revision nào vẫn trỏ tới object; đối chiếu lịch sử release.
4. **Backup** binary và khả năng restore bằng quy trình được thử nghiệm.
5. Tách quyết định:
   - File cần version trong Git → tiếp tục LFS.
   - Binary build → chuyển phiên bản mới sang package registry/storage, không rewrite tùy tiện.
   - File cũ không còn cần → lên kế hoạch loại bỏ object theo hướng dẫn.
6. Xin phê duyệt của owner và nhóm compliance/security nếu dữ liệu nhạy cảm hoặc retention bắt buộc.
7. Thử trên repository clone/lab, đánh giá checkout cũ, branches và Pipelines.
8. Thực hiện cleanup đúng quyền và lịch bảo trì.
9. Xác minh usage sau cleanup, thử clone/checkout các refs quan trọng, ghi lại thay đổi và backup location.

**Không ép tất cả developer chạy `git push --force --all` hoặc xóa toàn history để giảm vài GB.** Những hành động đó có thể phá releases, PR links và khả năng tái lập lịch sử.

## 10. Theo dõi Bitbucket Packages Storage và Network

### 10.1. Packages là registry, khác LFS và Pipelines artifact

Bitbucket Packages chứa gói có **tên/version/metadata** phục vụ package managers:

- Docker/OCI container images và layers.
- Maven artifacts/JAR/POM.
- npm packages.
- NuGet packages.
- PyPI distributions.

Package liên kết với repository và tuân theo quyền **Private/Internal** hoặc những chính sách phù hợp. Từ workspace/project/repository có thể xem Packages và versions; nhưng số package trong danh sách không trực tiếp cho biết tổng **bytes đã lưu** hay **lượt tải**.

### 10.2. Hai meters của Packages

| Meter | Công thức ước tính | Thường tăng khi |
| --- | --- | --- |
| **Packages Storage** | Tổng GB package/image versions đang lưu (có thể theo cách registry tối ưu layers) | Publish phiên bản mới, giữ image layers và bản cũ |
| **Packages Network** | Tổng GB dữ liệu tải **ra** từ registry trong kỳ | CI, máy developer, runner và môi trường deploy pull/install |

Ví dụ minh họa (không phải phép đo registry thực):
- Có **10 versions** của một gói trung bình **0,4 GB** → dung lượng dữ liệu thô ước tính **4 GB**.
- Có **50 lượt tải** mỗi lượt **0,4 GB** → traffic tải ước tính **20 GB**.
- OCI layers có thể được **chia sẻ/deduplicate/cache**, vì vậy hóa đơn actual có thể khác phép nhân này. Đo chính thức bằng **Packages Storage/Network meter**, không suy từ size Docker image hiển thị.

### 10.3. Theo dõi package/version nào gây tăng usage

Quy trình:

1. Trong **Usage → Meters**, xem **Packages Storage** và **Packages Network** riêng, ghi kỳ đo.
2. Từ **Workspace/Project/Repository → Packages**, xác định các gói lớn, nhiều versions hoặc không còn owner.
3. Đọc **package type, linked repository, version, publish time, source pipeline** nếu có.
4. Đối chiếu registry client logs/CDN/runner logs có thẩm quyền để tìm workload pull lặp lại.
5. Kiểm tra image labels, digest và package versions đang được production sử dụng.
6. Đánh dấu **giữ lại** các version đang được deploy hoặc cần rollback.
7. Đề xuất retention và cleanup theo từng loại package; **không xóa tất cả versions cũ** chỉ vì count lớn.
8. Kiểm tra usage meter và tình trạng install/pull sau thay đổi.

### 10.4. Quyền xóa package/version

Theo tài liệu Bitbucket Packages:
- **Repository Read** thường có thể consume package private tương ứng theo quyền.
- **Repository Write** có thể publish và **xóa package version**.
- **Repository Admin** có thể tạo package entry và **xóa cả package**.
- Chuyển package thành **Internal** cho phép thành viên workspace đọc rộng hơn, tùy cấu hình; không tự động có quyền publish.

Việc xóa một **package version** có thể khiến `npm install`/`mvn dependency:get`/`docker pull` đang dùng bản đó bị thất bại về sau. Xác minh dependency lockfiles, image digests và các deployment manifests trước khi xóa.

## 11. Quy trình dọn Packages và rủi ro 30 ngày sau khi xóa repo

### 11.1. Giữ lại đúng phiên bản cần thiết

Một chính sách retention nên phân loại:

| Loại phiên bản | Ví dụ | Quyết định |
| --- | --- | --- |
| Production đang chạy | `api-service:1.4.0@sha256:...` | Giữ |
| Bản rollback đã phê duyệt | `1.3.9` | Giữ theo chính sách |
| Bản release đã ký/audit | `v1.3.0`, Maven package tương ứng | Giữ theo compliance |
| Nightly snapshot cũ | `snapshot-2026-09-14` | Có thể xóa sau khi hết retention |
| PR preview image đã đóng | `pr-142-abc123` | Có thể xóa khi không còn phụ thuộc |
| Image chỉ gắn tag `latest` | Mutable alias, không rõ digest | Kiểm tra digest trước, không xóa theo tên đơn thuần |

Dọn phiên bản không dùng có thể giảm storage, nhưng phải xác minh pipeline/deploy có còn tham chiếu **digest/package version** đó không.

### 11.2. Xóa repository không xóa ngay chi phí Packages

Tài liệu Atlassian nhấn mạnh:
- Khi **xóa repository**, packages liên kết có thể trở nên **không thể truy cập** nhưng vẫn còn trong hệ thống **tới 30 ngày**, **vẫn có thể bị tính phí storage** trong thời gian đó.
- Để tránh phát sinh chi phí không cần, cần xem xét **xóa packages trước khi xóa repository** theo quy trình được phê duyệt.
- Khi **xóa workspace**, packages có thể vẫn tồn tại trên hệ thống tới 30 ngày nhưng tài liệu nêu không tính phí storage trong khoảng tương ứng.

Những hành động này có thể **không khôi phục được theo cách người dùng mong đợi**. Không dùng xóa repo/workspace như mẹo làm giảm bill. Đầu tiên kiểm tra backup, quyền, dữ liệu được phép xóa và mọi người dùng phụ thuộc.

### 11.3. Không nhầm Docker tag và OCI digest

`api-service:latest` là tag có thể trỏ digest mới, còn `api-service@sha256:...` xác định content. Quy trình cleanup cần xác nhận image digest đang deploy, số tag cùng trỏ layers và chính sách immutable tags của registry. Xóa tag có thể không tương đương giải phóng toàn bộ storage vì layers có thể được nhiều versions sử dụng.

## 12. Phân biệt quota, usage, overage và chi phí

### 12.1. Công thức quản trị cơ bản

```text
Remaining allowance = Included / prepaid allowance - Usage trong kỳ

Projected period usage ≈ (Usage đến hiện tại / số ngày đã qua)
                         × số ngày của billing cycle

Potential overage = max(0, Projected usage - Allowance)
```

Công thức trên là **mô hình ước tính nội bộ**, không thay thế chính sách làm tròn/khấu trừ prepaid packs hoặc biểu đồ Atlassian. Cũng phải phân biệt:

- **Build Minutes và Packages Network:** thích hợp dự báo theo tốc độ tiêu thụ trong kỳ.
- **Git LFS và Packages Storage:** đo **dung lượng đang giữ**; dự báo bằng số dữ liệu/versions mới và cleanup, không nhân tuyến tính theo thời gian nếu workload không đều.
- **Pay-as-you-go:** vượt allowance có thể phát sinh charge ở kỳ tiếp theo.
- **Usage limits/notifications:** có thể được admin đặt hoặc nhận theo khả năng của billing engine mới.
- **Prepaid packs:** có thể làm allowance/chi phí thực khác biểu giá mặc định.
- **Free plan:** không giả định có quyền tự động mua vượt allowance khi bị chặn.

### 12.2. Ví dụ dự báo build minutes

Một workspace Standard tham khảo có **2.500 phút/tháng**. Sau ngày thứ 10 của chu kỳ 30 ngày, số meter ghi **1.100 phút**:

```text
Average usage per elapsed day = 1100 / 10 = 110 minutes
Projected total for cycle    = 110 × 30 = 3300 minutes
Projected overage            = 3300 - 2500 = 800 minutes
```

Đây là tín hiệu cần điều tra **trước khi hết kỳ**, không phải khẳng định hóa đơn là 8 USD: Atlassian có thể tính overage theo block 1.000 phút, allowance đã mua và billing policies. Cũng không thể giả định traffic 20 ngày còn lại giống 10 ngày đầu nếu đội đang chuẩn bị release lớn.

### 12.3. Ví dụ Packages Storage và Network

Giả định plan/hợp đồng của tổ chức cho biết allowances:
- Packages Storage: `S_allow` GB.
- Packages Network: `N_allow` GB mỗi kỳ.

Sau khi đo:
- Storage hiện tại `S_used` GB.
- Network egress tháng này `N_used` GB.

```text
Storage overage estimate = max(0, S_used - S_allow) GB
Network overage estimate = max(0, N_used - N_allow) GB

Không lấy số package/version trong UI làm đại diện duy nhất cho S_used.
Không lấy số lần push image làm đại diện cho N_used.
```

Cần đối chiếu số trên meter chính thức và thời gian đo, nhất là khi storage đã được GC sau khi xóa version hoặc registry dùng layer deduplication.

## 13. Thiết kế cảnh báo nội bộ và báo cáo định kỳ

### 13.1. Mẫu ngưỡng đề xuất (không phải mặc định Bitbucket)

Đội có thể tự chọn ví dụ:

| Mức theo dõi | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| **Theo dõi** | ≥ 70% allowance | Báo owner, so sánh tốc độ usage với chu kỳ trước |
| **Cảnh báo** | ≥ 85% allowance hoặc forecast vượt 100% | Điều tra top repo/package/runner, lập phương án tối ưu |
| **Khẩn cấp** | ≥ 95% allowance hoặc push/build bắt đầu bị từ chối | Escalate workspace/billing admin, ưu tiên khôi phục CI và an toàn dữ liệu |
| **Vượt allowance** | Meter > 100% hoặc usage cap bị chạm | Kiểm tra overage, pack, pay-as-you-go và policy, không tự thay billing |

**Đây là ngưỡng vận hành do nhóm thiết kế**, không phải cảnh báo tự động cố định của Bitbucket. Atlassian Administration có cơ chế thông báo hạn mức/usage controls theo điều kiện của billing engine; khi cần tự động hóa khác, phải xác minh một integration được hỗ trợ trước khi hứa có một API cảnh báo chưa kiểm chứng.

### 13.2. Lịch kiểm tra phù hợp

- **Hàng tuần:** Build Minutes theo repo, số rerun/flaky jobs và các spike.
- **Hai tuần/lần:** Git LFS objects lớn mới, thay đổi tập file, repo vượt ngưỡng.
- **Hàng tuần hoặc sau release:** Packages Storage và số versions/image digests.
- **Hàng tháng:** Packages Network, dự báo theo pull/install, runner TCO.
- **Trước kỳ billing và trước release lớn:** Snapshot meters, allowance còn lại, người trực và policy overage.
- **Sau sự cố:** Root cause, hành động phòng ngừa, quyền/quota được điều chỉnh và bằng chứng hiệu quả.

Không nhất thiết có tự động export đủ chi tiết mọi meter ở mọi plan/tenant. Nếu cần dashboard ngoài, xác minh nguồn API có quyền và khả năng xuất dữ liệu chính thức; không viết scraper/đọc trực tiếp dữ liệu billing có quyền cao như workaround mặc định.

### 13.3. Mẫu bảng quản trị

| Trường | Ý nghĩa |
| --- | --- |
| Ngày chốt số | Timestamp kèm timezone |
| Organization/workspace | Nguồn sử dụng được đo |
| Billing cycle | Ngày bắt đầu/kết thúc |
| Meter | Build Minutes / LFS / Packages Storage / Network |
| Plan và allowance | Giá trị từ billing, không ước đoán |
| Usage hiện tại | Số chính thức trong UI |
| % dùng | Usage / Allowance × 100 |
| Forecast | Riêng cho flows, theo dự kiến release |
| Top contributors | Repo, step hoặc package được phép xem |
| Biến động so kỳ trước | Số tuyệt đối, % |
| Owner | Người chịu trách nhiệm hành động |
| Nguy cơ | Pipeline block, LFS push reject, install fail, bill tăng |
| Đề xuất | Tối ưu có kiểm chứng |
| Kết quả và bằng chứng | URL màn hình/run, biên bản thay đổi |

## 14. Xử lý tăng đột biến mà không làm gián đoạn nhóm

### 14.1. Runbook Pipelines

Nếu build minutes tăng:

1. Xác định meter và billing cycle, tránh nhầm tuần với tháng.
2. Lấy usage theo repo, tìm top contributor.
3. Kiểm tra lịch sử run/step, thời lượng và **size multiplier**.
4. Xem commit/PR trigger có chồng nhau, scheduler có chạy quá dày?
5. Xem rerun, flaky tests, cache miss, dependency download và các job treo.
6. Đề xuất thay đổi `bitbucket-pipelines.yml` bằng PR, không sửa trực tiếp trên main khi branch được bảo vệ.
7. Chạy thử, so sánh minutes/quality trên cùng workload.
8. Giữ bắt buộc merge checks/security checks; theo dõi sau khi merge.
9. Nếu khả năng quá quota đe dọa release, báo billing admin để đánh giá allowance/usage pack theo policy.

### 14.2. Runbook Git LFS

Nếu LFS storage gần đầy hoặc push bị từ chối:

1. Xem Usage/Meter và Git LFS workspace, xác định độ lớn và repo liên quan.
2. Kiểm tra Git LFS object sizes và lịch sử assets.
3. Phân biệt file mới do thiết kế hợp lệ với build artifact vô tình đưa vào LFS.
4. Tránh xóa object đang được branch/tag/release tham chiếu.
5. Nếu cần giảm storage, đánh giá migrate sang object storage/registry, backup và duy trì khả năng checkout.
6. Chỉ admin có quyền mới thao tác xóa theo phê duyệt; thử trên lab và xác minh.
7. Nếu không thể xóa an toàn, đánh giá nâng allowance/billing theo quy trình.
8. Ghi tài liệu quay lại dữ liệu: SHA/LFS object ID, refs phụ thuộc và chủ sở hữu.

### 14.3. Runbook Packages Storage/Network

Nếu Packages Storage tăng:
- Tìm gói/versions không còn dùng, PR preview builds, nightly snapshots.
- Kiểm tra image digests và dependency consumers.
- Áp dụng retention có owner, backup và lệnh xóa theo UI/tài liệu chính thức.
- Không xóa version đang nằm trong production deployment, release hoặc lockfile đang hoạt động.

Nếu Packages Network tăng:
- Tìm service/runner gọi `docker pull`/`npm install`/`mvn dependency:resolve` thường xuyên.
- Kiểm tra cache thực sự hiệu quả mà không giữ credential nhạy cảm.
- Tránh tải lại large image giữa steps/regions nếu có cách cache hợp lệ.
- Đánh giá mirror và phân phối theo địa lý/registry phù hợp mà không vi phạm policy.
- Đo lại **network egress meter** sau tối ưu; dọn storage không nhất thiết giảm network traffic.

## 15. Phân biệt các lỗi quota thường gặp

| Biểu hiện | Nguyên nhân khả dĩ | Việc nên kiểm tra |
| --- | --- | --- |
| Pipelines không chạy vì hết minutes | Gói Free hoặc usage cap, allowance vượt mức | Plan/Usage Build Minutes, policy overage |
| Build minutes tăng sau khi thêm `size: 2x` | Runtime không giảm đủ so với multiplier | Step duration × size, so cùng workload |
| Pipeline chạy hai lần trên mỗi PR commit | `default`/`branches` và `pull-requests` cùng khớp | YAML triggers, run history |
| Build lâu bất thường | Cache miss, image pull, test flaky/network | Step logs, cache, dependency resolution |
| Self-hosted vẫn tốn tiền | Host/VM/network, Premium runner/concurrency | Invoice hạ tầng và runner feature settings |
| Git LFS push bị từ chối | Workspace LFS vượt quota hoặc lỗi auth/size/network | Git LFS meter, error text, token |
| LFS file chỉ là pointer khi checkout | Object đã bị xóa hoặc tải LFS thất bại | `git lfs status`, repo LFS object availability |
| Xóa file trong Git nhưng LFS storage không giảm | LFS object remote còn tồn tại | LFS admin view và refs/history |
| Xóa object LFS khiến tag cũ không checkout | Pointer Git vẫn trỏ binary bị xóa | Restore từ backup hoặc xử lý refs theo kế hoạch |
| Repo Git vượt 2/4 GB nhưng LFS còn chỗ | File lớn đã commit trực tiếp trong Git | Repository size khác LFS meter |
| Không thấy Packages | Workspace chưa Standard/Premium, chưa bật/khác UI | Plan, workspace Packages settings |
| Packages Storage tăng dù ít tên package | Một package có nhiều versions/layers | Package versions và storage meter |
| Packages Network cao dù storage ổn | Nhiều người/CI pull lặp lại | Network meter và consumer usage |
| Xóa package version gây build 404 | Consumer vẫn pin version đã xóa | Dependency manifests/lockfiles, release audit |
| Xóa repo nhưng vẫn thấy Packages charge | Package liên kết giữ tới 30 ngày theo policy | Trạng thái linked packages, billing cycle |
| Người dùng không thấy Usage/Meters | Thiếu organization billing role hoặc menu đang migration | Billing admin và Workspace settings |
| Gói có quota nhưng phí overage phát sinh | Pay-as-you-go bật, usage vượt allowance | Meters, invoice, usage packs, plan |

Đừng giải quyết mọi vấn đề bằng cách **xóa dữ liệu**: phải phân biệt **thiếu dung lượng lưu, quá phút chạy, nhiều lượt tải, lỗi mạng, credential, quyền và thay đổi giá**. Những nguyên nhân này có những biện pháp khác nhau.

## 16. Bảo mật, trách nhiệm và quyền quản trị

### 16.1. Quyền tối thiểu

- Developer có quyền sửa CI qua PR, nhưng không tự đổi billing.
- Repository owner được phép xem run, LFS/packages mà họ quản lý; thao tác xóa cần chính sách retention.
- Workspace admin phối hợp phân bổ usage giữa teams.
- Organization/billing admin quản lý allowance, pay-as-you-go, prepaid packs và invoice.
- Security/Compliance quyết định giữ lại release, dependency metadata và dữ liệu có yêu cầu audit.

**Không cấp Admin chỉ để xem biểu đồ** nếu số liệu có thể cung cấp qua báo cáo được phê duyệt.

### 16.2. Secrets, private packages và runners

- Không ghi access tokens, registry passwords hoặc billing credentials vào `bitbucket-pipelines.yml` hay artifacts.
- Tránh in biến môi trường bí mật trong logs và không dùng caches để lưu credentials.
- Package **Internal** có thể được thành viên workspace đọc rộng hơn repository; chọn Private/Internal có đánh giá rủi ro.
- Runner tự quản lý nằm trong mạng nội bộ phải giới hạn host permissions, ngăn PR không tin cậy truy cập private registry/token deploy.
- Dọn versions cần xét vulnerability scans, SBOM, license compliance và khả năng rollback.
- Lưu snapshot số liệu billing đã được che thông tin nhạy cảm; không chia sẻ invoice/organization ID trong public issue.

### 16.3. Phân tách “tiết kiệm” và “vẫn tuân thủ”

Một hành động cắt giảm chi phí chỉ hợp lệ khi **không phá vỡ**:
- Merge checks và CI bắt buộc.
- Khả năng tái lập release đã công bố.
- LFS history/checkout của các branch/tag còn hiệu lực.
- Dependency resolution cho application đã deploy.
- Điều kiện retention của pháp lý, hợp đồng hoặc bảo mật.
- Quyền truy cập registry và audit.

## 17. Bài thực hành: lập bảng theo dõi và xử lý tình huống

### 17.1. Bối cảnh

Nhóm lab quản lý ba repository giả định:
- `api-service`: Maven Java, PR nhiều.
- `design-assets`: dùng Git LFS cho `.psd` và `.blend`.
- `ui-kit`: publish npm package qua Bitbucket Packages.

Bạn có thể xem trang usage do admin cung cấp, nhưng **không thay đổi billing, không xóa LFS object và không xóa package version thật**. Dữ liệu mô phỏng dưới đây dùng để luyện phân tích.

### 17.2. Số liệu giả định

| Meter | Allowance giả định | Usage ghi nhận | Ghi chú |
| --- | ---: | ---: | --- |
| Build Minutes | 2.500 phút/kỳ | 2.050 phút | Kỳ 30 ngày, còn 7 ngày |
| Git LFS | 5 GB | 4,4 GB | `design-assets` tăng gần đây |
| Packages Storage | 8 GB | 6,5 GB | Giá trị **giả định**, không phải Standard quota thực |
| Packages Network | 40 GB/kỳ | 34 GB | Giá trị **giả định**, không phải Standard quota thực |

### 17.3. Phần A — Phân loại và tính toán

Tính tỷ lệ:
- Build Minutes: `2050 / 2500 = 82%`.
- LFS Storage: `4.4 / 5 = 88%`.
- Packages Storage: `6.5 / 8 = 81.25%`.
- Packages Network: `34 / 40 = 85%`.

Với ngưỡng nội bộ `70%` theo dõi, `85%` cảnh báo, `95%` khẩn cấp, hãy chọn thứ tự ưu tiên. **LFS** ở `88%` và **Packages Network** ở `85%` phải được kiểm tra sớm; Build Minutes `82%` có thể vẫn vượt vào cuối kỳ nếu tốc độ tiêu thụ cao. **Packages Storage `81,25%`** cũng đáng theo dõi khi liên tục publish.

### 17.4. Phần B — Phân tích Pipelines

Cho pipeline giả định:

| Step | Duration | Size |
| --- | ---: | ---: |
| Maven test | 7 phút | 2x |
| Docker package | 5 phút | 1x |
| Security scan | 4 phút | 1x |

Tính build minutes một run:

```text
7 × 2 + 5 × 1 + 4 × 1 = 23 billed minutes
```

Nếu mỗi ngày có 12 lượt chạy: `12 × 23 = 276 phút/ngày`. 7 ngày tới có thể thêm khoảng `1.932 phút`, khiến vượt allowance nếu không thay đổi. Phải xác minh run thật và nguyên nhân reruns/triggers; **không bỏ security scan** để giảm số phút.

### 17.5. Phần C — Điều tra LFS

1. Ghi danh sách 5 LFS objects lớn nhất theo dữ liệu lab.
2. Xác định object có đang được tag/release cần giữ tham chiếu.
3. Chọn file phù hợp chuyển sang LFS hoặc storage ngoài **trong tương lai**.
4. Viết plan backup, xác minh checkout và các bước phê duyệt trước khi xóa object cũ.
5. Giải thích tại sao xóa file trong branch HEAD không tự giải phóng toàn bộ LFS storage.

### 17.6. Phần D — Điều tra Packages

1. Liệt kê versions npm/OCI cũ đã ngừng dùng theo dữ liệu giả định.
2. Tìm application/lockfile/deployment manifests đang pin version.
3. Phân loại `keep`, `review`, `candidate for cleanup`.
4. Tính số network GB dự kiến khi 50 CI jobs tải một package 0,2 GB: `50 × 0.2 = 10 GB` trước cache và layer optimizations.
5. Đề xuất tối ưu download/cache và retention mà không làm package 404 cho consumer.

### 17.7. Biên bản kết quả

```text
Organization / workspace: [tên môi trường lab hoặc anonymized]
Ngày ghi số và timezone: [YYYY-MM-DD, TZ]
Billing cycle: [start ... end]
Plan: [Free/Standard/Premium, trạng thái migration]
Meters:
  Build Minutes: [allowance / usage / % / projected]
  Git LFS: [allowance / GB stored / %]
  Packages Storage: [allowance / GB stored / %]
  Packages Network: [allowance / GB egress / %]
Top contributors: [repo/step/package/lượt tải]
Các điểm bất thường: [trigger trùng, cache miss, object lớn]
Tác động: [quota/bill/CI/release]
Hành động đề xuất: [không xóa khi chưa được phê duyệt]
Owner và deadline: [người, ngày]
Bằng chứng: [usage screen, pipeline run, package version]
Kết quả đo lại: [trước/sau, có giữ build/test/checkout không]
```

## 18. Câu hỏi tự kiểm tra

1. Bitbucket Cloud có những usage meters nào liên quan Pipelines, LFS và Packages?
2. Vì sao Packages Storage và Packages Network phải xem **riêng**?
3. Số phút chạy thực tế khác billed build minutes thế nào khi step size là 2x?
4. Nếu hai steps chạy parallel, thời gian wall-clock có thể ít hơn tổng billed minutes không?
5. Build của self-hosted runner có bị trừ cloud build minutes không? Có phải miễn mọi chi phí không?
6. Standard và Premium có bao nhiêu included build minutes theo tài liệu tại thời điểm bài?
7. Vì sao Git LFS Storage không đồng nghĩa Git repository size?
8. Xóa LFS object trên server có xóa pointer trong Git history không?
9. Tại sao `git lfs ls-files` ở clone local không phản ánh đầy đủ LFS usage của workspace?
10. Bitbucket Packages hỗ trợ những định dạng package nào và gói nào có tính năng này?
11. Khi một package version bị xóa, dependency consumer sẽ gặp vấn đề gì?
12. Vì sao số package versions không đủ suy ra chính xác GB trên hóa đơn?
13. Xóa repository liên kết Packages có thể làm phát sinh storage charge trong thời gian nào theo Atlassian?
14. Vì sao chuyển CI sang self-hosted runner cần tính TCO?
15. Ngưỡng 70/85/95% ở bài là cài đặt mặc định Bitbucket hay chính sách ví dụ?
16. Khi tháng còn 10 ngày và Build Minutes tăng nhanh, nên dùng số liệu nào để forecast?
17. Vì sao không bỏ merge checks/security scans để tiết kiệm build minutes?
18. Khi billing đã chuyển sang Atlassian Administration, cần kiểm tra role và đường xem nào?
19. Cần kiểm tra những gì trước khi xóa LFS object hoặc package version?
20. Điều gì cần ghi trong báo cáo tháng để người quản trị có thể kiểm toán chi phí?

## 19. Checklist hoàn thành

- [ ] Tôi phân biệt được Pipelines Build Minutes, Git LFS Storage, Packages Storage và Packages Network.
- [ ] Tôi biết đơn vị và cách tính khác nhau của storage và network transfer.
- [ ] Tôi biết hạn mức Build Minutes/LFS tham khảo của Free/Standard/Premium và cách kiểm tra plan thật.
- [ ] Tôi biết tìm Usage → Meters trong Atlassian Administration và màn hình Workspace settings phù hợp.
- [ ] Tôi biết phân biệt Included Allowance, overage, pay-as-you-go, usage pack và billing cycle.
- [ ] Tôi tính được billed minutes từ duration và step size; hiểu parallel/rerun tăng tổng usage.
- [ ] Tôi biết tìm repositories/steps tạo spike Pipelines và không bỏ qua test bắt buộc.
- [ ] Tôi hiểu self-hosted không trừ cloud minutes nhưng có TCO và rủi ro vận hành riêng.
- [ ] Tôi biết kiểm tra Git LFS storage theo workspace/repo mà không dựa vào clone local duy nhất.
- [ ] Tôi hiểu LFS pointer có thể còn trong Git history sau khi xóa LFS object, gây checkout fail.
- [ ] Tôi phân biệt Git repo size, Pipelines artifacts, LFS storage và Packages registry.
- [ ] Tôi biết Packages hỗ trợ OCI/Maven/npm/NuGet/PyPI và có hai meters Storage/Network.
- [ ] Tôi kiểm tra package versions, digest, consumers và quyền trước khi đề xuất retention.
- [ ] Tôi biết xóa repo có linked packages không nhất thiết xóa phí storage ngay lập tức.
- [ ] Tôi biết đặt ngưỡng theo dõi nội bộ, forecast theo cycle và phân công owner.
- [ ] Tôi có runbook riêng cho spike Pipelines, LFS và Packages.
- [ ] Tôi bảo vệ secrets, private packages, CI runner và audit logs khi tối ưu chi phí.
- [ ] Tôi thực hiện được bài thực hành trên số liệu giả định mà không xóa dữ liệu thật.
- [ ] Tôi so sánh được usage trước/sau thay đổi và chứng minh CI/release vẫn hoạt động.
- [ ] Tôi biết cần hỏi billing admin trước khi đổi plan, trả phí hoặc bật overage.

**Kết luận:** Quản trị Bitbucket Cloud hiệu quả không chỉ là “còn bao nhiêu dung lượng”. Phải xem **bốn meters riêng**, theo dõi **đúng billing cycle và phạm vi organization/workspace**, phân tích **phút CI, LFS objects, package versions và lượt tải package**, sau đó tối ưu có bằng chứng. Mọi thay đổi phải giữ nguyên **chính sách PR/merge checks, khả năng tái lập release, quyền truy cập và retention**. Đó là cách cân bằng hiệu năng cộng tác, độ tin cậy phát hành, bảo mật và chi phí.

## Tài liệu tham khảo chính thức

- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [How usage-based pricing works — Atlassian Support](https://support.atlassian.com/subscriptions-and-billing/docs/usage-charges-and-billing/)
- [Limitations of Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/)
- [View your pipeline and build duration — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Step options and changeset conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Cache dependencies — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Storage policy for Git LFS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/)
- [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Use Git LFS with existing repositories — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/)
- [Troubleshoot Git LFS in Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-git-lfs-in-bitbucket/)
- [Reduce repository size — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/)
- [Set up and use Packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Working with the npm registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the container registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Working with the Maven registry — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Pipeline artifacts, distinct from storage meters — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
