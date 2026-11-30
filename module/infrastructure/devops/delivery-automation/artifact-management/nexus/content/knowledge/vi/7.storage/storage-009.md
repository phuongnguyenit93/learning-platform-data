# Không sửa hoặc xóa trực tiếp tệp blob để quản lý artifact

## Mục tiêu bài học

Sonatype Nexus Repository là hệ thống quản lý và phân phối artifact trong chuỗi build, kiểm thử và phát hành. Khi vận hành Maven, npm, Docker/OCI hoặc các repository hosted/proxy/group, người quản trị thường phải xử lý dung lượng tăng, artifact cũ, bản phát hành bị upload nhầm hoặc lỗi lưu trữ. **Không được tự sửa, đổi tên, di chuyển hay xóa các tệp nằm trong blob store để quản lý artifact**: Nexus quản lý đồng thời dữ liệu nhị phân, metadata và quan hệ giữa chúng.

Sau bài này, bạn có thể:

- Phân biệt **component**, **asset**, **blob**, **blob store**, metadata trong database và cache của repository.
- Giải thích vì sao xóa một tệp vật lý không tương đương với xóa một artifact hợp lệ trong Nexus.
- Chọn đúng công cụ: UI, REST API, cleanup policy, scheduled task, compact blob store và quy trình sao lưu/khôi phục.
- Nhận diện tình huống đặc biệt của Maven, npm và Docker, nhất là manifest/layer dùng chung và dependency proxy cache.
- Xử lý sự cố nếu ai đó đã can thiệp trực tiếp vào blob store, tránh làm tổn thất dữ liệu lan rộng.
- Viết checklist kiểm thử an toàn cho hoạt động dọn dẹp và quản lý dung lượng phục vụ CI/CD.

> **Phạm vi:** Nexus Repository 3.x, đặc biệt deployment tự vận hành có file blob store hoặc object storage. Tên tác vụ và chi tiết UI thay đổi theo phiên bản. Tài liệu chính thức của Sonatype nêu rõ cần tránh thay đổi các tệp blob bên ngoài Nexus: [Storage Guide](https://help.sonatype.com/en/storage-guide.html). Bài này mô tả quy tắc vận hành và các thao tác quản trị được phép; không hướng dẫn chỉnh sửa trực tiếp nội bộ database/blob store.

## 1. Blob store lưu thứ gì?

### 1.1. Từ package logic tới nội dung vật lý

Một artifact được lập trình viên nhìn thấy dưới tên dễ hiểu, chẳng hạn:

- Maven: `com.acme:billing-sdk:2.4.0`, cùng JAR, POM và các tệp checksum/metadata.
- npm: `@acme/ui-kit@1.8.1`, với tarball và registry metadata.
- Docker: `registry.example.org/payments/api:2.4.0`, gắn với manifest, config và các layer.

Trong Nexus, các lớp thông tin được quản lý riêng:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Repository** | Kho logic theo format và loại hosted/proxy/group | `maven-releases`, `npm-proxy`, `docker-hosted` |
| **Component** | Gói hoặc phiên bản được Nexus biểu diễn theo format | Maven `billing-sdk:2.4.0` |
| **Asset** | Đối tượng nội dung hoặc metadata thuộc repository/component | Tệp `.jar`, `.pom`, npm tarball, Docker manifest/layer |
| **Blob** | Dữ liệu vật lý trong blob store do Nexus quản lý | Binary content và dữ liệu phụ trợ liên quan |
| **Blob store** | Backend chứa các blob; có thể là filesystem, object storage hoặc cấu hình được hỗ trợ khác | `default`, S3 bucket đã gắn vào Nexus |
| **Database metadata** | Bản ghi mô tả component/asset, repository, đường dẫn và tham chiếu blob | Quan hệ giữa asset và blob thực tế |

Trong triển khai dùng **file blob store**, dữ liệu thường nằm dưới data directory của Nexus (ví dụ `$data-dir/blobs`). Với cloud object storage, blob là đối tượng trong bucket/container được Nexus quản lý. **Không suy rằng artifact có đường dẫn vật lý giống URL download**; Nexus tổ chức nội dung bằng định danh và layout nội bộ, có thể đổi giữa các phiên bản.

Sonatype mô tả việc đổi tên/làm mờ tên nội dung khi lưu để tránh xung đột và giới hạn filesystem; blob store chứa cả tệp nội dung và thông tin phụ trợ. Từ bản Nexus 3.83, blob mới có thể sử dụng layout theo ngày, trong khi blob cũ vẫn ở layout `vol/chap`. Việc phụ thuộc tên/đường dẫn vật lý để viết script xóa vì vậy càng dễ sai. Tham khảo [Storage Guide](https://help.sonatype.com/en/storage-guide.html) và [Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html).

### 1.2. Quan hệ giữa các lớp

~~~mermaid
flowchart TD
    Client["Maven / npm / Docker / CI"] --> API["Nexus Repository: REST và registry APIs"]
    API --> Repo["Hosted / Proxy / Group"]
    Repo --> DB["Database: repository, component, asset, tham chiếu"]
    Repo --> Store["Blob store: binary và metadata blob"]
    DB <-->|Nexus duy trì quan hệ| Store
    Store --> FS["Filesystem hoặc object storage"]
    Admin["Quản trị viên"] -->|UI / API / task hợp lệ| API
~~~

Sơ đồ mang tính khái niệm: Nexus quản lý sự nhất quán của metadata và blob. Một lần publish hoặc delete theo API đi qua logic repository; script thao tác trực tiếp vào thư mục/blob bucket **bỏ qua lớp logic này**.

**Một blob store có thể được nhiều repository sử dụng.** Do đó xóa “một phần thư mục vì chỉ repository A cần dọn” có thể ảnh hưởng repository B. Group repository còn kết hợp nhiều nguồn đọc; việc nhìn thấy package ở group không nói lên package được lưu trong blob store nào.

## 2. Vì sao không được sửa hoặc xóa blob bằng tay?

### 2.1. Xóa tệp vật lý không xóa bản ghi của Nexus

Giả sử Nexus đang quản lý `billing-sdk-2.4.0.jar`:

~~~text
Component: com.acme:billing-sdk:2.4.0
  |
  +-- Asset: billing-sdk-2.4.0.jar
         |
         +-- DB ghi nhận blob ID và thông tin asset
         |
         +-- Blob store chứa dữ liệu thực
~~~

Nếu người vận hành xóa riêng binary khỏi filesystem hoặc bucket:

- Metadata có thể vẫn hiển thị component/asset trong **Browse** hoặc **Search**.
- Lệnh `mvn dependency:get` hoặc `mvn deploy` của pipeline khác có thể gặp lỗi tải/đọc; loại HTTP và log phụ thuộc lỗi, format, cấu hình proxy và version.
- Thống kê dung lượng, số blob hoặc dữ liệu cho các tác vụ repair/cleanup có thể không còn phản ánh quan hệ thật ngay lập tức.
- Build trước đó chạy được nhờ cache cục bộ của Maven/npm/Docker không chứng minh Nexus còn dữ liệu.
- Một bản release nội bộ có thể mất vĩnh viễn nếu không còn backup hoặc artifact nguồn để khôi phục.

**Xóa trên filesystem không thông báo cho database rằng một component đã được gỡ theo quy trình.** Việc sửa các tệp metadata bên cạnh blob hoặc “đổi tên cho khớp” còn có thể làm tăng mức bất nhất.

### 2.2. Thay binary nhưng giữ tên là nguy cơ toàn vẹn và an ninh

Nếu một script ghi đè dữ liệu blob:

- Nội dung thực tế có thể không còn khớp checksum, digest hoặc metadata mà Nexus và client đã biết.
- Maven có thể phát hiện sai checksum, npm có thể báo `integrity` không khớp, Docker có thể từ chối layer/manifest theo digest.
- Một bản release đã được kiểm thử và phê duyệt không còn giữ cùng nội dung; khó truy vết và rollback.
- Bằng chứng SBOM, chữ ký và provenance (nếu có) có thể không còn hợp lệ.

Bởi vậy **không “vá” file JAR, tarball, Docker layer hay tệp `.properties` ở blob store**. Muốn phát hành bản sửa, tạo một version/digest mới qua pipeline và publish đúng endpoint repository, theo chính sách overwrite/retention của tổ chức.

### 2.3. Hệ quả theo định dạng

| Format/loại dữ liệu | Tác động có thể gặp nếu xóa blob thủ công | Điều cần nhớ |
|---|---|---|
| **Maven hosted** | Thiếu JAR/POM/checksum; consumer còn thấy metadata nhưng không tải đủ | Giữ đồng bộ component/asset; phát hành theo version |
| **Maven proxy** | Cache/metadata bất nhất, tải lại không chắc khôi phục mọi quan hệ | Quản lý cache và proxy qua Nexus |
| **npm hosted/proxy** | Thiếu tarball hoặc metadata; `npm ci` lỗi integrity/404/5xx | Không xóa tarball để “gỡ package khỏi UI” |
| **Docker/OCI** | Một layer hoặc manifest mất khiến nhiều tag/digest không pull được | Layer và manifest có thể được nhiều image tham chiếu |
| **Group repository** | Group vẫn dẫn tới member chứa asset không hợp lệ | Group là endpoint đọc, không phải thư mục blob riêng |
| **Cloud blob store** | Thao tác xóa object hoặc đổi lifecycle ngoài Nexus có thể làm mất binary | Bucket lifecycle/retention phải khớp vận hành Nexus |

Không dựa vào tên file hoặc kích thước file để xác định “blob không còn dùng”. Đặc biệt với Docker, dọn layer theo cách thủ công có thể làm **nhiều image** không hoạt động dù chỉ định xóa một tag.

### 2.4. Rủi ro lan rộng

Nexus có thể chạy nhiều node và nhiều repository cùng dùng một blob store. Một script tự động xóa trong thư mục `blobs`, lệnh dọn bucket theo prefix hoặc chính sách lifecycle object storage quá ngắn có thể gây lỗi trên cả cluster. Backup và cơ chế HA cũng không giúp nếu dữ liệu bị xóa đã được đồng bộ hoặc bản backup hợp lệ cũng đã quá hạn.

## 3. Tách mục tiêu quản lý khỏi thao tác lưu trữ vật lý

Câu hỏi đúng là **“Tôi muốn đạt kết quả gì?”**, sau đó chọn khả năng do Nexus hỗ trợ.

| Mục tiêu | Cách xử lý qua Nexus | Tuyệt đối tránh |
|---|---|---|
| Xóa **một component** đã upload nhầm | UI Browse/Components hoặc REST API DELETE component với quyền đúng | Xóa `.bytes`/`.properties` tìm thấy trên disk |
| Xóa nhiều bản cũ theo tuổi/tần suất tải | Cleanup policy gắn repository và tác vụ cleanup | Chạy cron `find` xóa file blob theo `mtime` |
| Thu hồi dung lượng sau soft delete | `Admin - Compact blob store` theo loại storage/version | Xóa thư mục `content` hoặc object có cờ deleted |
| Xử lý artifact thuộc proxy | Cơ chế cache/maintenance/invalidate theo khả năng Nexus, kiểm tra upstream | Tự xóa blob cache sau lưng Nexus |
| Di chuyển repository sang blob store khác | Tác vụ thay đổi repository blob store/migration được hỗ trợ | Copy/move thủ công một số blob rồi sửa đường dẫn |
| Sửa dữ liệu không nhất quán | Backup/restore phù hợp; repair plan được hỗ trợ với kiểm tra version và Sonatype Support khi cần | Chỉnh bản ghi DB hoặc metadata file bằng tay |
| Điều chỉnh quota/dung lượng | Cleanup, retention, quy hoạch storage, mở rộng backend | Xóa file lớn nhất bằng công cụ filesystem |

**Không có thao tác nào trong bảng là lời mời xóa ngay production.** Xóa qua UI/API cũng có thể làm mất khả năng rollback nếu xóa nhầm artifact quan trọng. Cần thống nhất quyền, retention, phê duyệt và có bản sao lưu trước khi làm thay đổi lớn.

## 4. Quy trình xóa một artifact đúng cách

### 4.1. Xác định chính xác đối tượng

Để xóa một bản bị publish nhầm, hãy ghi nhận:

1. **Repository name và format**, ví dụ `maven-snapshots`, không chỉ URL group đang dùng để đọc.
2. **Component và version**, ví dụ `com.acme:billing-sdk:2.4.0-SNAPSHOT`.
3. **Các asset liên quan**, checksum/digest và thời gian publish.
4. **Consumer đang sử dụng**, CI/CD job và môi trường production/staging có thể đang pin version hoặc digest.
5. **Quyền xóa**, người phê duyệt và khả năng khôi phục từ backup/artifact gốc.

Trên UI, vào khu vực **Browse** hoặc trang quản lý **Components/Assets** (bố cục thay đổi theo phiên bản), tìm đúng component trong hosted repository, kiểm tra kỹ trước khi chọn **Delete**. Xóa component khác với xóa toàn bộ repository; cần biết đối tượng được chọn.

### 4.2. API tìm kiếm trước, xóa có kiểm soát sau

Nexus REST API có endpoint tìm component và xóa một component bằng ID. Ví dụ **truy vấn chỉ đọc**:

~~~bash
NEXUS_URL="https://nexus.example.org"
REPOSITORY="maven-snapshots"

# Tìm component; ví dụ không chứa thông tin xác thực.
# Thêm credential qua cơ chế bảo vệ bí mật theo yêu cầu hệ thống.
curl -fsS -G "$NEXUS_URL/service/rest/v1/search" \
  --data-urlencode "repository=$REPOSITORY" \
  --data-urlencode "group=com.acme" \
  --data-urlencode "name=billing-sdk" \
  --data-urlencode "version=2.4.0-SNAPSHOT"
~~~

Kết quả cần kiểm tra **repository, component ID, tên, version, format và danh sách asset**. Search API có phân trang `continuationToken`; nếu tự động hóa trên nhiều kết quả, phải xử lý hết trang và xác minh đúng toàn bộ tập đối tượng.

Theo hướng dẫn [Keeping Disk Usage Low](https://help.sonatype.com/en/keeping-disk-usage-low.html), khi cần xóa theo tiêu chí không được cleanup policy hỗ trợ, quản trị viên có thể dùng REST API:

~~~http
DELETE /service/rest/v1/components/{componentId}
~~~

Đây là **mô tả endpoint**, không có lệnh DELETE chạy sẵn. Trước khi tích hợp vào script thật, yêu cầu review danh sách ID, xác minh privilege trên repository, backup và log kết quả. Không dùng component ID lấy từ môi trường staging để xóa ở production; ID là định danh của instance.

Một số format có quan hệ giữa component/asset, tag/digest, index/metadata và quyền riêng; hãy dùng API/delete operation phù hợp thay vì suy rằng xóa một asset luôn tương đương xóa cả package.

### 4.3. Kiểm tra sau xóa

Sau thao tác hợp lệ:

- Xác nhận component/version bị gỡ khỏi đường đọc theo chính sách.
- Xác nhận các artifact khác, đặc biệt release đang được pin cho CD, vẫn tải thành công.
- Theo dõi audit/task log, metrics số component/asset và trạng thái repository.
- Hiểu rằng **dung lượng vật lý có thể chưa giảm ngay**: đó là giai đoạn soft delete.
- Chỉ chạy compact khi đã đánh giá khả năng phục hồi và lịch bảo trì; compact có thể làm nội dung bị xóa không còn khôi phục trực tiếp được.

## 5. Dọn dữ liệu có kế hoạch bằng Cleanup Policy

### 5.1. Cleanup theo tiêu chí và repo

Cleanup policy được dùng để chọn các component/asset phù hợp điều kiện do Nexus hỗ trợ (ví dụ tuổi hoặc thời gian không được tải, tiêu chí asset, format/release type tùy phiên bản). Thường cấu hình tại **Administration/Settings → Repository → Cleanup Policies**, sau đó **gắn policy cho repository phù hợp**.

Ví dụ:

| Repository | Yêu cầu nghiệp vụ | Chính sách đề xuất |
|---|---|---|
| `maven-snapshots` | Snapshot không cần giữ dài, nhưng nhóm có thể cần điều tra lỗi | Cleanup theo tuổi phù hợp, ví dụ 21 ngày, kèm quyền phê duyệt |
| `npm-ci-cache` (nếu là kho tạm phù hợp) | Nội dung ít dùng có thể tái tạo từ upstream | Policy theo mức sử dụng/tuổi và bảo vệ gói cần thiết |
| `maven-releases` | Release production cần rollback | Retention theo nhu cầu ứng dụng; không áp tiêu chí xóa rộng |
| `docker-hosted-dev` | Image thử nghiệm sinh nhiều tag | Cleanup tag theo policy, tiếp theo xử lý manifest/layer mồ côi |
| `docker-hosted-prod` | Image đã duyệt cần pin digest và audit | Chính sách lâu dài, bảo vệ image còn được runtime tiêu thụ |

Các mốc như 21 ngày chỉ là **ví dụ chính sách tổ chức**, không phải mặc định của Nexus. Trước khi gắn policy, cần rà điểm tới hạn của rollback và các package đang được nhiều pipeline dùng chung.

### 5.2. Preview và phạm vi

Quy trình triển khai an toàn:

1. Inventory repository, số lượng component/asset, dung lượng, người sở hữu và thời hạn rollback.
2. Xây điều kiện cleanup đủ hẹp, giải thích vì sao artifact hợp lệ được xóa.
3. Sử dụng chức năng **Preview** (nếu được phiên bản hỗ trợ) để xem đối tượng dự kiến; lưu ý preview có thể có giới hạn và dữ liệu có thể thay đổi trước khi task thực thi.
4. Thử chính sách trên repository test hoặc subset an toàn; xác minh cả Maven/npm/Docker client.
5. Gắn policy đúng repo, lập lịch task và giám sát log/metrics.
6. Chỉ compact sau khi có quyết định rõ về cửa sổ phục hồi và tác động tới storage.

Không áp cùng một chính sách cho snapshot, release, image production và cache upstream nếu yêu cầu retention khác nhau.

### 5.3. Soft delete không giải phóng dung lượng ngay

Sonatype mô tả cleanup policy **đánh dấu xóa mềm** bằng metadata. Component có thể không còn hiển thị trên UI nhưng blob vẫn chiếm chỗ trong storage. Tác vụ `Admin - Compact blob store` thực hiện việc thu hồi dung lượng vật lý cho các blob đã đủ điều kiện. <https://help.sonatype.com/en/cleanup-policies.html>

~~~mermaid
flowchart LR
    Policy["Cleanup policy và repo association"] --> Cleanup["Cleanup task"]
    Cleanup --> Soft["Soft delete: ẩn khỏi truy cập, blob còn lưu"]
    Soft --> Hold{"Đã qua thời gian giữ và có thể compact?"}
    Hold -->|Chưa| Keep["Giữ để có cơ hội khôi phục theo khả năng hệ thống"]
    Hold -->|Có| Compact["Admin - Compact blob store"]
    Compact --> Reclaim["Thu hồi dung lượng theo backend"]
~~~

Từ **Nexus 3.80.0**, compact task có tùy chọn `Blobs Older Than` để trì hoãn việc xóa cứng các blob đã soft delete theo số ngày. Giá trị mặc định được Sonatype ghi là **0 ngày**; phải tự thiết kế khoảng giữ phù hợp quy trình khôi phục. Đối với Nexus Cloud, Sonatype quản lý lịch compact riêng và object storage phía dưới có thể có thời gian xóa thực tế khác.

**Khác nhau giữa hai bước:**

- **Cleanup**: chọn object không còn cần theo điều kiện của repository, cập nhật trạng thái Nexus.
- **Compact**: thu hồi nội dung blob đã đủ điều kiện xóa, làm giảm khả năng phục hồi và tác động trực tiếp tới storage.

Trường hợp object storage có versioning hoặc chính sách lifecycle, dung lượng được tính phí có thể chưa giảm ngay sau compact; phải xem cả metrics của Nexus **và** metrics thực từ backend.

## 6. Docker/OCI cần dọn tag, manifest và layer có thứ tự

Docker không giống một JAR độc lập. Một image có các lớp:

~~~text
Tag: payments/api:2.4.0
    └── Manifest (định danh bằng digest)
          ├── Config
          ├── Layer A
          ├── Layer B
          └── Layer C

Tag: payments/api:2.4.1
    └── Manifest khác
          ├── Config khác
          ├── Layer A (có thể dùng chung)
          ├── Layer B (có thể dùng chung)
          └── Layer D
~~~

Nếu xóa tay **Layer A**, cả hai image có thể bị ảnh hưởng. Nếu xóa tag qua Nexus, các layer hoặc manifest có thể còn được tham chiếu bởi image khác hoặc chưa được dọn. Do đó việc dọn Docker phải dùng các task/policy do Nexus hỗ trợ.

Theo [Cleanup Policies – Docker Cleanup Strategies](https://help.sonatype.com/en/cleanup-policies.html), chuỗi nghiệp vụ có thể gồm:

1. Dọn upload chưa hoàn tất bằng tác vụ Docker chuyên dụng nếu cần.
2. Chạy cleanup policy để soft delete **tag/component** không còn được giữ.
3. Dùng tác vụ **Docker - Delete unused manifests and images** để xử lý manifest/layer mồ côi theo quan hệ tham chiếu.
4. Chạy compact blob store phù hợp backend và phiên bản để thu hồi dung lượng.
5. Xác minh pull được **các tag/digest còn cần dùng** và kiểm tra disk/bucket usage.

**Lưu ý quan trọng:** Sonatype cảnh báo yêu cầu pull Docker theo **digest** không mang tham chiếu tag theo cách task cleanup dùng để xác định bản đang được sử dụng. Một image chỉ được triển khai theo digest mà không còn tag được bảo vệ có thể bị task dọn manifest đánh giá là không cần. Bảo đảm inventory những digest đang chạy, thiết kế retention/tag bảo vệ hoặc phương án được hỗ trợ, và kiểm thử trên môi trường an toàn trước khi bật cleanup production.

## 7. Với proxy cache: đừng nghĩ “đã tải rồi thì muốn xóa gì cũng được”

Proxy Maven/npm/Docker lưu dữ liệu nhận từ upstream để tăng tốc, giảm phụ thuộc Internet. Tuy vậy:

- Cache hit không chứng minh upstream còn phục vụ gói.
- Registry bên ngoài có thể xóa/đổi metadata hoặc áp rate limit.
- Nếu proxy blob bị xóa thủ công, Nexus có thể giữ record tham chiếu nội dung không còn tồn tại; không đảm bảo một request kế tiếp tự sửa hoàn toàn trạng thái.
- Nếu tổ chức dùng chính sách bảo vệ chuỗi cung ứng, gói đã cache vẫn phải tuân theo policy; không coi cache là “approved”.
- Một gói proxy có thể ảnh hưởng nhiều nhóm thông qua **group**, nên không có script xóa “theo team” khi các repo cùng dùng blob store.

Muốn thay đổi hành vi cache, xem chức năng **invalidate cache**, cấu hình TTL, cleanup hoặc các tác vụ maintenance dành cho format/phiên bản; thử bằng client thực trong môi trường phù hợp. Nếu cần giữ dependency cho build offline, phải lập chiến lược cache và backup được kiểm chứng; một proxy cache không mặc nhiên là kho lưu trữ bất biến dài hạn.

## 8. Nếu cần giải phóng dung lượng gấp

Khi storage sắp đầy, áp lực vận hành dễ dẫn tới “xóa vài file lớn dưới `blobs`”. Đây là thời điểm phải giữ đúng trình tự.

### Phân loại nguyên nhân

| Dấu hiệu | Điều cần kiểm tra | Hành động phù hợp |
|---|---|---|
| Nhiều snapshot cũ | Policy retention, nhu cầu debug/rollback | Cleanup theo repo và tuổi hợp lệ |
| Nhiều image Docker dev | Tag, manifest/layer tham chiếu, upload dở | Docker cleanup chain rồi compact |
| Nhiều blob soft deleted | Lịch compact, cấu hình `Blobs Older Than` | Compact đúng cửa sổ, theo dõi kết quả |
| Proxy cache phình to | Repository upstream, cache policy, yêu cầu tái tạo | Cleanup/invalidate phù hợp và đánh giá dung lượng |
| Disk báo đầy nhưng UI usage thấp | Filesystem, inode, log, DB, snapshot hoặc bucket versioning | Đối chiếu metrics OS/backend và task log |
| Nhiều blob store cùng chia volume | Mapping repository→store, quota, growth | Mở rộng storage hoặc chỉnh kiến trúc qua cơ chế hỗ trợ |
| Dung lượng gần bằng backup/snapshot | Cơ chế backup, bản snapshot storage, lịch giữ | Dọn tài nguyên backup theo policy riêng, tránh xóa dữ liệu gốc |

### Runbook xử lý an toàn

1. **Ghi lại trạng thái:** dung lượng, inode, alert, repository/blob store nào đang tăng, phiên bản Nexus, tác vụ đang chạy.
2. **Ngăn tăng dữ liệu có kiểm soát:** cân nhắc tạm dừng job CI phát hành/thao tác ghi không khẩn cấp; thông báo team phụ thuộc Nexus.
3. **Xác định nguồn tiêu thụ:** theo UI Blob Stores, metrics backend và logs; phân biệt blob còn sống, soft-deleted, DB, log, backup, cache.
4. **Ưu tiên nghiệp vụ:** bảo vệ release đang phục vụ production, artifact cần rollback và các package không thể tái tạo.
5. **Chọn policy/task được hỗ trợ:** cleanup hẹp, xem preview và lịch compact; đánh giá version và known issues trước khi chạy tác vụ repair/maintenance.
6. **Giám sát tác động:** lưu task log, disk metrics, lỗi publish/download, smoke test Maven/npm/Docker.
7. **Giải quyết nguyên nhân dài hạn:** tăng dung lượng, điều chỉnh retention, tách blob store khi có nhu cầu thực và được hệ thống hỗ trợ, thêm cảnh báo sớm.

Nếu kho đã hết dung lượng đến mức Nexus không hoạt động, dùng tài liệu chuyên dụng của Sonatype và hỗ trợ nhà cung cấp để giải quyết theo loại lỗi. Không thử giải phóng bằng cách xóa random file, sửa database hay di chuyển thư mục blob khi dịch vụ đang chạy.

## 9. Nếu blob đã bị sửa hoặc xóa trực tiếp: xử lý sự cố

Giả sử sau một thao tác quản trị filesystem, CI xuất hiện lỗi `blob missing`, `checksum mismatch` hoặc tải asset thất bại. Mục tiêu ban đầu là **hạn chế tổn thất tiếp diễn và thu thập bằng chứng**, không chạy sửa chữa hoặc compact ngay.

### 9.1. Dừng tác động và bảo toàn bằng chứng

1. **Dừng ngay script/lifecycle rule** đã can thiệp file hoặc object, thu hồi quyền của tác vụ gây lỗi nếu phù hợp.
2. Nếu có dấu hiệu mất dữ liệu, **tạm dừng upload/cleanup/compact hoặc job CI nhạy cảm** theo quy trình incident; tránh biến động dữ liệu trong khi đánh giá. Cân nhắc read-only/maintenance window đúng cách nếu cần.
3. Ghi **thời điểm**, blob store/bucket, repository, artifact/version/digest, loại thao tác, log và phạm vi ảnh hưởng.
4. Bảo toàn snapshot/backup hiện có và tạo bản sao bằng phương án nhất quán được phê duyệt **trước khi** thử công cụ sửa chữa.
5. Thông báo Platform/SRE, release owner và Sonatype Support theo mức độ sự cố; lập danh sách consumer production/CI bị ảnh hưởng.

Không thao tác phục hồi tự phát bằng cách chép từng file bất kỳ vào đường dẫn blob. Nếu một binary thật đã mất, việc “rebuild index” cũng không thể tạo lại byte dữ liệu gốc.

### 9.2. Phân biệt ba tình huống bất nhất

| Trạng thái | Triệu chứng | Khả năng khôi phục |
|---|---|---|
| **DB có row, binary đã mất** | Browse/Search có asset, nhưng download lỗi | Phải phục hồi binary từ backup hoặc nguồn gốc đáng tin cậy; repair có thể **báo thiếu binary**, không tự tạo lại |
| **Blob còn, DB thiếu row** | File/object có trong storage nhưng Nexus không lập chỉ mục component | Tác vụ reconcile/data repair **có thể** phục hồi metadata nếu đủ điều kiện và format hỗ trợ |
| **Binary có, metadata blob thiếu/hỏng** | Lỗi đồng bộ metadata, hiển thị/tải bất thường | Repair **có thể** khôi phục một phần metadata tùy trạng thái; cần xem plan và báo cáo |

Một số trường hợp soft delete còn đủ dữ liệu có thể được khôi phục trước compact. Sau khi hard delete, khả năng phục hồi phụ thuộc vào backup, object versioning được hỗ trợ hoặc bản artifact gốc. Không coi soft delete là một chiến lược backup.

### 9.3. Chọn giữa restore và repair

**Restore:** dùng bản sao lưu **database và blob store tương ứng cùng thời điểm**. Sonatype khuyến nghị phối hợp lịch backup hai phía để giảm sai lệch trạng thái khi khôi phục. Với hệ thống PostgreSQL, dùng quy trình backup/restore phù hợp PostgreSQL; với H2, dùng quy trình H2 và backup blob đồng bộ. Test restore trong môi trường tách biệt trước khi áp production khi có thể. Tham khảo [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) và [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html).

**Repair/reconcile:** Nexus có các tác vụ hỗ trợ lập kế hoạch kiểm tra, phát hiện metadata thiếu hoặc blob thiếu. Từ bản **3.84.0**, tên tác vụ trong UI đổi thành:

- `Repair - Data Repair Plan` (trước đây `Verify and Repair Data Consistency`).
- `Repair - Execute Data Repair Plan` (trước đây `Execute Plan Data Repair`).

Các tác vụ này dùng cho **recovery** khi database và blob store lệch nhau, **không phải cron bảo trì để chạy đại trà**. Với layout cũ `vol/chap`, việc phát hiện blob phục hồi còn phụ thuộc reconciliation logs theo tài liệu Sonatype; không phải file còn trên disk thì repair chắc chắn nhận ra.

> **Cảnh báo phiên bản đã được Sonatype xác nhận:** Nexus Repository **3.83.0–3.89.1** có lỗi khiến một số thao tác Verify and Repair/Data Repair Plan có thể xóa nhầm asset hợp lệ. Sonatype công bố đã sửa ở **3.90.0** và yêu cầu nâng lên 3.90.0+ trước khi chạy các tác vụ đó. Kiểm tra chính xác bản đang chạy, release notes và hướng dẫn Support trước khi thực hiện. [Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-87-0-release-notes.html)

**Trình tự an toàn cho repair:**

1. Xác minh version Nexus và các known issues, hoàn tất phương án backup/snapshot đủ để rollback.
2. Xác định blob store, repository và khoảng thời gian có sự cố; không lập kế hoạch phủ toàn bộ dữ liệu nếu chỉ một phần bị ảnh hưởng.
3. Tạo **repair plan/dry run** khi phiên bản hỗ trợ, xem các action dự kiến và danh sách missing binary.
4. Nhờ người có thẩm quyền hoặc Sonatype Support phê duyệt; chỉ chạy plan ở môi trường/phạm vi phù hợp.
5. Sau repair, chạy lại các tác vụ rebuild browse/search/metadata phù hợp format **nếu tài liệu yêu cầu**.
6. Smoke test read/publish và xác minh checksum/digest cho artifact quan trọng.
7. Ghi chính xác những dữ liệu đã cứu được và những binary còn thiếu; lập kế hoạch tái publish/restoration từ nguồn tin cậy cho phần mất.

**Không bao giờ kỳ vọng repair index bù lại JAR hoặc Docker layer đã bị xóa vật lý.**

## 10. Sao lưu, chuyển storage và quản trị quyền hạ tầng

### 10.1. Backup cần bao quát cả hai phía

Một backup chỉ gồm `blobs` có thể thiếu metadata/configuration của repository. Ngược lại, chỉ backup database có thể phục hồi danh mục component nhưng không còn binary để phục vụ CI/CD.

~~~mermaid
flowchart TD
    Nexus["Nexus Repository"] --> DB["Database: repository/component/asset metadata"]
    Nexus --> Blobs["Blob store: binary và metadata blob"]
    DB --> Snapshot["Backup nhất quán theo thời điểm"]
    Blobs --> Snapshot
    Snapshot --> Restore["Diễn tập restore trong môi trường tách biệt"]
    Restore --> Check["Kiểm tra search, download, upload, checksum, CI"]
~~~

Quy trình đúng phụ thuộc backend và phiên bản; không tự sao chép database đang ghi bằng một lệnh copy file thông thường. Sau backup, xác minh **khả năng restore**, không chỉ số lượng GB đã được sao chép.

### 10.2. Di chuyển blob store phải dùng cơ chế Nexus

Nếu cần đổi từ filesystem sang object storage hoặc di chuyển repository qua blob store khác, hãy dùng quy trình/tác vụ **Change Repository Blob Store** hoặc migration được Sonatype hỗ trợ cho edition/backend hiện tại. Đọc hướng dẫn về task conflict, downtime/latency và khả năng rollback.

Một số tác vụ như compact, reconcile hoặc thay member của blob store group có thể xung đột với tác vụ di chuyển. Không sao chép một phần thư mục sang backend khác rồi sửa cấu hình bằng tay: Nexus vẫn quản lý các tham chiếu và có thể tiếp tục truy cập vị trí cũ.

Tham khảo [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html).

### 10.3. Giới hạn quyền của quản trị viên và automation

- Chỉ tài khoản dịch vụ Nexus có quyền đọc/ghi blob store ở phạm vi cần thiết; CI và developer **không** được có quyền filesystem/S3 bucket trực tiếp.
- Automation cleanup chạy qua Nexus với role/privilege được cấp và có log; tách tài khoản quản trị khỏi tài khoản publish.
- Đối với object storage, xem kỹ lifecycle expiration, versioning, retention, replication và policy của bucket để không xóa content trước khi Nexus cho phép.
- Giám sát cấu hình drift: cron job, OS cleanup agent, backup tool, security scanner hoặc bucket lifecycle có thể thay đổi tệp ngoài ý muốn.
- Ghi audit ai thay policy, task, blob store hoặc xóa component; review định kỳ quyền `delete`, `edit`, `admin` trên repository.

**Không cấu hình tác vụ “tự dọn file cũ” bằng cách chỉ dựa vào ngày sửa `mtime`**: một blob cũ hoàn toàn có thể là release đang được production sử dụng.

## 11. Ví dụ tình huống thực tế

### Tình huống A — Dung lượng tăng, người quản trị định xóa trực tiếp

**Bối cảnh:** Nexus chứa Maven hosted release/snapshot và Docker hosted. Disk còn 8%. Một đồng nghiệp đề xuất xóa mọi file dưới blob store có thời gian sửa hơn 90 ngày.

**Phân tích:** Tuổi file không mô tả thời điểm được sử dụng gần nhất hay nhu cầu rollback. Blob store có thể được nhiều repository dùng chung, và xóa trực tiếp sẽ làm database lệch. Một image Docker cũ vẫn có thể là bản triển khai của khách hàng.

**Hướng xử lý:** Đo dung lượng theo blob store/repository, thống nhất retention; cleanup snapshot và Docker dev theo policy, compact đúng thứ tự; bảo vệ release, giám sát dung lượng và bổ sung storage nếu cần.

### Tình huống B — Xóa một blob Maven để “ép tải lại”

**Bối cảnh:** `maven-public` là group chứa Maven proxy và hosted. Một dependency qua proxy bị nghi ngờ lỗi; người quản trị tìm file nhị phân và xóa dưới `blobs` để buộc tải lại upstream.

**Phân tích:** Group không sở hữu một đường dẫn blob đơn giản; Nexus có metadata/cache riêng. Xóa binary có thể để lại asset đang tham chiếu tới nội dung mất.

**Hướng xử lý:** Kiểm tra checksum của gói, source upstream, cache/metadata và chính sách proxy; dùng thao tác invalidate cache hoặc maintenance được hỗ trợ, sau đó thử bằng Maven client với local cache được kiểm soát. Nếu đã xóa nhầm, chuyển sang runbook incident/restore.

### Tình huống C — Docker pull lỗi sau cleanup ngoài Nexus

**Bối cảnh:** Một job hệ thống xóa các object “không còn được dùng” theo prefix/tuổi trong bucket Docker blob store. Một tag cũ vẫn hiện, nhưng `docker pull` báo thiếu layer.

**Phân tích:** Nhiều manifest có thể dùng chung layer; tác vụ xóa trực tiếp không biết quan hệ tham chiếu trong Nexus.

**Hướng xử lý:** Dừng lifecycle rule, xác định danh sách image/digest bị ảnh hưởng, khôi phục object có bằng chứng từ backup/versioning, đối chiếu database và blob store, dùng quy trình repair được hỗ trợ nếu cần. Sau phục hồi, pull lại các image production bằng digest và xác nhận checksum.

### Tình huống D — Chạy repair sai phiên bản

**Bối cảnh:** Nexus 3.88 đang hoạt động, người vận hành phát hiện metadata không nhất quán và định chạy Data Repair Plan trên production.

**Phân tích:** Dòng phiên bản 3.83.0–3.89.1 có known issue về mất dữ liệu khi chạy các tác vụ này.

**Hướng xử lý:** Bảo toàn backup, kiểm tra hướng nâng cấp, phối hợp Sonatype Support, nâng lên bản đã sửa theo hướng dẫn (3.90.0+), thử repair plan trong môi trường an toàn rồi mới xem xét sản xuất. Không chạy “sửa một lần cho xong” trên phiên bản có lỗi đã biết.

## 12. Checklist vận hành và nghiệm thu

| Câu hỏi kiểm tra | Kết quả cần có |
|---|---|
| Blob store nào đang lưu repository quan trọng? | Danh sách repository→blob store, loại backend, owner và dung lượng |
| Có automation nào thao tác trực tiếp blob data? | Không có cron/script/lifecycle rule làm thay đổi blob ngoài cơ chế hỗ trợ |
| Quyền của CI và developer thế nào? | Chỉ dùng URL Nexus và privilege repo; không có quyền xóa file/bucket |
| Cleanup policy đã được duyệt chưa? | Tiêu chí, scope, lịch, preview/test và retention được xác nhận |
| Compact task được lên lịch đúng không? | Đúng backend/version, giữ soft-delete phù hợp và có log |
| Docker cleanup đã tính tag/digest cần rollback? | Có inventory manifest/layer và test pull sau dọn |
| Có backup đồng bộ database và blob store? | Có lịch, bằng chứng và lần restore thử đạt |
| Có kiểm tra known issues trước repair? | Version, release notes, backup và phê duyệt |
| Sau cleanup đã kiểm tra thật qua client? | Maven/npm resolve, Docker pull, hosted publish test đều đạt |
| Khi có missing blob ai xử lý? | Runbook incident, owner và đường liên hệ Support rõ ràng |

### Tiêu chí hoàn tất một đợt dọn storage

Một đợt dọn không nên được tuyên bố thành công chỉ vì số GB giảm. Phải xác nhận:

1. Không xóa asset đang được CI/CD hoặc production tiêu thụ; các bản rollback còn tải được.
2. Các task cleanup/compact kết thúc bình thường và có log đối chiếu.
3. Dung lượng được đo ở **cả Nexus và backend storage**; không nhầm giữa soft delete và xóa cứng.
4. Read path và write path được kiểm tra bằng account thực tế.
5. Không xuất hiện lỗi missing blob, checksum/digest mismatch, hoặc tăng đột biến HTTP `404/5xx`.
6. Backup tiếp tục hoạt động và có kế hoạch restore theo RPO/RTO đã cam kết.

## 13. Bài tập thực hành

### Bài tập 1 — Chọn thao tác an toàn

Một Nexus có các repository: `maven-releases`, `maven-snapshots`, `npm-proxy`, `docker-dev`, `docker-prod`. Ổ đĩa còn 12% dung lượng. Quy trình CI chạy mỗi giờ, production có thể rollback về bản Docker từ ba tháng trước.

Hãy đề xuất:

1. Cách thu thập dữ liệu để biết nơi đang tiêu thụ storage nhiều nhất.
2. Repository nào nên được ưu tiên khảo sát cleanup và repository nào cần bảo vệ.
3. Sự khác nhau giữa bước cleanup và compact.
4. Tại sao không được dùng `mtime` file blob để xóa trực tiếp.
5. Ít nhất ba bài smoke test sau cleanup có thể phát hiện hỏng repository.

**Gợi ý:** ưu tiên snapshot/dev có retention đã phê duyệt; tránh áp tiêu chí tuổi đơn giản cho release và image đang chạy; dùng cleanup policy + compact; đo lại dung lượng và kiểm thử read/publish/pull.

### Bài tập 2 — Điều tra mất blob

CI báo tải `com.acme:billing-sdk:2.4.0` từ hosted thất bại, UI vẫn nhìn thấy component. Hôm trước một script đã xóa một số file ở blob directory.

Học viên cần viết runbook trả lời:

- Vì sao UI còn hiện component nhưng download thất bại?
- Có thể dùng `Repair - Rebuild repository search` để tạo lại JAR không? Tại sao?
- Nguồn nào có thể phục hồi byte nội dung thật?
- Bước nào phải làm trước khi chạy repair/reconcile hoặc compact?
- Nếu Nexus đang ở bản 3.88, cần kiểm tra cảnh báo phiên bản nào?

**Đáp án định hướng:** Metadata còn trong database nhưng binary đã mất. Rebuild search không tạo lại binary; cần backup đồng bộ hoặc artifact gốc tin cậy. Dừng thao tác gây hại, bảo toàn dữ liệu, xác minh phiên bản/known issues, lập kế hoạch restore và phối hợp Support. Bản 3.88 nằm trong phạm vi known issue của các tác vụ Data Repair Plan, phải xử lý theo hướng dẫn Sonatype.

### Bài tập 3 — Thiết kế policy dọn Docker

Một nhóm có 300 image tag ở Docker hosted dev; 20 image tag ở production. Một số deployment production dùng **digest** thay vì tag.

Hãy vẽ luồng từ cleanup tag tới xử lý manifest/layer và compact, đồng thời viết điều kiện bảo vệ các digest vẫn được triển khai. Mô tả cách đo chất lượng kết quả bằng `docker pull` theo tag và digest cần giữ, kiểm tra storage backend và đối chiếu release inventory.

## Tài liệu tham khảo chính thức

- [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): blob store, quan hệ repository và cảnh báo không thay đổi blob file bên ngoài Nexus.
- [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html): trạng thái, dung lượng, soft quota và cấu hình blob store.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): soft delete, compact, giữ blob đã soft delete và chiến lược Docker.
- [Sonatype — Keeping Disk Usage Low](https://help.sonatype.com/en/keeping-disk-usage-low.html): cleanup và REST API khi cần xóa component theo tiêu chí đặc biệt.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): danh sách maintenance/repair tasks và phạm vi sử dụng.
- [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): metadata/DB/blob mismatch, repair plans và giới hạn phục hồi.
- [Sonatype — 3.87.0–3.87.4 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-87-0-release-notes.html): known issue 3.83.0–3.89.1 với Verify and Repair/Data Repair Plan.
- [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): bảo vệ database, blob store và quy trình khôi phục.
- [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): phối hợp snapshot/backup database và blob.
- [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html): di chuyển dữ liệu bằng tác vụ được hỗ trợ.
