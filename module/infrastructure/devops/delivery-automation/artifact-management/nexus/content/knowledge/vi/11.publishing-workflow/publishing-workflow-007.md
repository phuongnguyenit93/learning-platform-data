# Đánh giá việc thử lại khi không rõ kết quả xuất bản

## 1. Vấn đề: pipeline báo lỗi nhưng artifact có thể đã được lưu

Trong quy trình build và phát hành với **Sonatype Nexus Repository**, một CI job thường tạo artifact, kiểm thử rồi publish vào repository **hosted**. Maven Deploy Plugin có thể gửi JAR/POM; Gradle <code>maven-publish</code> gửi publication; npm publish một package; Docker/OCI push image manifest cùng các layer. Nexus lưu metadata trong database và payload trong blob store, sau đó trả HTTP response cho client.

Sự cố khó xử lý xảy ra khi **client không nhận được kết quả cuối cùng**. Ví dụ, CI đã gửi hết JAR lên Nexus, nhưng kết nối qua reverse proxy bị ngắt ngay trước khi nhận HTTP response. Job kết thúc bằng timeout hoặc mã lỗi, trong khi Nexus có thể đã lưu nội dung thành công.

**Không thể kết luận “publish thất bại” chỉ vì lệnh client trả exit code khác 0 khi kết quả server chưa được xác nhận.** Thử lại ngay có thể tạo artifact trùng, làm thay đổi snapshot metadata, ghi đè tag hoặc gây xung đột với chính sách không cho redeploy. Ngược lại, không thử lại khi upload thật sự chưa thành công sẽ khiến pipeline thiếu artifact.

Mục tiêu của bài trong chương **Quy trình xuất bản**:

1. Phân biệt lỗi rõ nguyên nhân với **kết quả xuất bản chưa xác định**.
2. Hiểu vì sao HTTP retry và tính **idempotent ở mức nghiệp vụ** không đồng nghĩa.
3. Xác minh trạng thái trên **đúng hosted repository**, đúng artifact và đúng checksum/digest trước khi quyết định.
4. Thiết lập quyết định **chấp nhận thành công, thử lại an toàn, dừng điều tra hoặc báo xung đột**.
5. Áp dụng cho Maven/Gradle release, Maven snapshot, npm package và Docker/OCI image.
6. Tạo quy trình CI/CD có log, số lần retry hữu hạn, tránh phát hành sai hoặc tự động ghi đè dữ liệu.

> **Nguyên tắc quan trọng nhất:** Khi kết quả chưa rõ, **đọc và xác minh trạng thái phía Nexus trước khi gửi lại lệnh ghi**. Một artifact trùng tên không đủ: cần kiểm tra định danh, version và **byte nội dung** của đúng bản build.

## 2. “Không rõ kết quả” khác “thất bại đã xác nhận” thế nào?

Một thao tác publish không phải chỉ có hai trạng thái “thành công/thất bại” từ góc nhìn CI. Cần phân biệt **trạng thái quan sát ở client** và **trạng thái đã commit tại server**.

| Quan sát ở client | Server có thể đã làm gì? | Kết luận an toàn |
|---|---|---|
| HTTP success và client nhận đủ response | Có thể đã hoàn tất thao tác được API xác nhận | Ghi nhận kết quả và thực hiện read-back hậu kiểm |
| Client timeout khi chờ response | Request có thể đã được xử lý hoặc chưa | **UNKNOWN**: xác minh từ server |
| TCP reset/mất kết nối sau khi upload dữ liệu | Server có thể đã ghi nội dung trước khi kết nối bị ngắt | **UNKNOWN** |
| Reverse proxy trả HTTP 502/504 | Backend có thể đã commit nhưng proxy không nhận phản hồi kịp | **UNKNOWN**, kiểm tra Nexus và proxy |
| HTTP 500/503 từ đường publish | Có thể lỗi trước, trong hoặc sau bước ghi metadata/blob | **UNKNOWN** cho đến khi kiểm tra trạng thái |
| HTTP 401/403 được nhận đầy đủ | Yêu cầu bị từ chối do xác thực/quyền, theo thông tin từ endpoint | Thường là lỗi xác định; sửa credential/role, không retry mù |
| HTTP 400 do version/layout policy | Dữ liệu hoặc repository policy không phù hợp | Sửa cấu hình/version, không retry nguyên request |
| HTTP 409 hoặc thông báo artifact đã tồn tại | Có xung đột hoặc chính sách không cho ghi đè | Kiểm tra artifact hiện có trước khi quyết định |
| HTTP 429 / Retry-After | Bị giới hạn lưu lượng hoặc chính sách gateway | Đánh giá request đã thực hiện đến đâu; đọc trạng thái trước retry |

Mã HTTP có thể khác theo format, Nexus version, plugin, reverse proxy và đường truy cập. **Một mã 5xx không chứng minh dữ liệu đã bị rollback**, còn HTTP 409 sau khi CI retry **không chứng minh lần đầu thất bại**. Hãy xác định **postcondition** của publish: nội dung được chấp nhận, lưu đúng repository và có thể tải lại.

### Ba kết quả server có thể xảy ra

~~~mermaid
sequenceDiagram
    participant CI as CI / Publisher
    participant PX as Proxy / Gateway
    participant NX as Nexus Repository
    participant BS as DB và blob store
    CI->>PX: Upload artifact
    PX->>NX: Chuyển tiếp request
    NX->>BS: Ghi metadata / payload
    alt Lưu thành công, response tới client
        BS-->>NX: Đã ghi
        NX-->>PX: HTTP success
        PX-->>CI: HTTP success
    else Lưu thành công nhưng response thất lạc
        BS-->>NX: Đã ghi
        NX--xPX: Response bị mất / quá hạn
        PX-->>CI: Timeout hoặc gateway error
    else Ghi không hoàn tất
        NX-->>PX: Lỗi hoặc không có response
        PX-->>CI: Lỗi / timeout
    end
~~~

Đây là sơ đồ **logic**, không mô tả transaction nội bộ chính xác của mọi version Nexus. Một publish có thể gồm **nhiều request** (JAR, POM, metadata, sources, checksum, manifest/layer). Một số file thành công không đồng nghĩa **toàn bộ publication** đã hoàn tất.

## 3. Vì sao thử lại không mặc nhiên an toàn?

Retry là việc phát lại một thao tác sau lỗi tạm thời. Nhưng “gửi lại giống hệt” có hai khía cạnh khác nhau:

- **Idempotency của phương thức/transport:** HTTP <code>PUT</code> được thiết kế có semantics idempotent đối với tài nguyên đích, nhưng điều đó **không bảo đảm** mọi implementation của registry hay publication nhiều request có tác động giống hệt nhau.
- **Idempotency nghiệp vụ:** sau một hoặc nhiều lần thực hiện, trạng thái repository và bản phát hành vẫn đúng **một ý định xuất bản**, không bị thay đổi sang binary khác, không tạo trạng thái thiếu hoặc vượt policy.

Ví dụ: một pipeline Maven snapshot chạy lại <code>deploy</code> có thể tạo timestamped snapshot khác và cập nhật <code>maven-metadata.xml</code>. Một Docker push có thể ghi lại tag trỏ đến manifest mới. Việc đều dùng một version/tag logic không bảo đảm byte hoặc lịch sử publish bất biến.

### Các rủi ro điển hình khi retry mù

| Rủi ro | Trường hợp minh họa | Hậu quả |
|---|---|---|
| **Trùng artifact** | Một upload đã hoàn tất, lần retry lặp lại | Bị từ chối do redeploy policy hoặc phát sinh bản mới |
| **Ghi đè release** | Hosted cho phép redeploy và cùng version được build lại | Mất tính bất biến và khả năng tái hiện |
| **Snapshot mới ngoài ý định** | Chạy lại Maven/Gradle build + deploy | Metadata trỏ tới snapshot timestamp mới |
| **Ghi đè Docker tag** | Tag như <code>staging</code> được push lại từ một image khác | Consumer pull ra image không phải bản đã kiểm thử |
| **Xung đột publish đồng thời** | Hai CI run cùng phát hành một GAV/version | Kết quả phụ thuộc thứ tự hoàn tất; khó xác định owner |
| **Publication không đầy đủ** | JAR được lưu nhưng POM hoặc nguồn/Javadoc chưa xong | Consumer resolve sai, thiếu dependency hoặc tài liệu |
| **Lạm dụng tài nguyên** | Retry liên tục trong khi storage/database gặp lỗi | Tăng tải, làm sự cố Nexus nghiêm trọng hơn |

**Quy tắc thiết kế:** nếu quy trình cho phép retry, hãy làm cho **ý định xuất bản được định danh** bằng một key rõ ràng như repository + package coordinate/version + CI run/commit + checksum/digest. Không sử dụng chỉ một “tag/latest” làm bằng chứng về identity.

## 4. Phân loại lỗi theo quyết định hành động

Một runbook tốt không gán duy nhất một hành động cho mọi exit code khác 0. Có thể chia thành bốn nhóm:

| Nhóm | Dấu hiệu | Hành động ưu tiên |
|---|---|---|
| **Xác định lỗi cấu hình (deterministic)** | Credential sai, thiếu quyền, repository URL sai, version policy không cho phép | **Dừng**, sửa nguyên nhân rồi thực hiện run mới có kiểm soát |
| **Kết quả chưa biết (ambiguous)** | Timeout, 502/504, connection reset, một số 5xx | **Read-back** trên hosted, log và checksum trước retry |
| **Xung đột nội dung (conflict)** | Đúng GAV/version đã tồn tại nhưng checksum khác | **Dừng và báo xung đột**; không overwrite |
| **Lỗi tạm thời đã khoanh vùng (transient)** | Gateway overload, 429, DB/network ngắn hạn và xác nhận đích chưa commit | Retry **hữu hạn**, backoff có jitter, kiểm tra sau mỗi lần |

Không coi <code>404</code> từ một yêu cầu đọc là bằng chứng chắc chắn artifact chưa có: client có thể truy cập sai URL, nhầm group, thiếu quyền, search index chưa cập nhật hoặc trạng thái chưa nhất quán. Với tài nguyên private, một số hệ thống có thể chủ động che giấu tài nguyên bằng status không dễ phân biệt. Trước khi quyết định “chưa tồn tại”, xác nhận **đúng hosted + credential đọc hợp lệ + đường asset chính xác**, đồng thời kiểm tra server log và trạng thái metadata khi cần.

## 5. Quy trình quyết định trước khi retry

~~~mermaid
flowchart TD
    A["Publish trả lỗi / mất phản hồi"] --> B["Ghi nhận CI run, GAV/tag, repository, checksum, request log"]
    B --> C{"Lỗi xác định do auth, policy, config?"}
    C -- "Có" --> F["Dừng, sửa nguyên nhân, không retry mù"]
    C -- "Không / chưa chắc" --> D["Read-back từ đúng hosted, đủ quyền"]
    D --> E{"Artifact có thể tải và khớp checksum/digest?"}
    E -- "Có, đủ asset" --> S["Đánh dấu publish thành công đã xác minh; không retry"]
    E -- "Tồn tại nhưng khác" --> X["Dừng: content conflict; điều tra owner/version"]
    E -- "Không / dữ liệu thiếu" --> G{"Đã xác nhận chưa commit hoặc có đường khắc phục an toàn?"}
    G -- "Chưa" --> U["UNKNOWN: giữ bằng chứng, khoanh vùng và chuyển xử lý thủ công"]
    G -- "Có" --> H{"Retry còn hợp lệ theo policy và quota?"}
    H -- "Không" --> U
    H -- "Có" --> R["Retry hữu hạn, backoff + jitter, cùng input bất biến"]
    R --> D
~~~

Điểm dừng an toàn là **UNKNOWN** nếu bằng chứng chưa đủ. Tự động “xóa rồi làm lại” trong trường hợp này có thể xóa thành quả của pipeline khác hoặc phá vỡ tham chiếu đang được consumer sử dụng.

### Bảng trạng thái mà pipeline nên ghi nhận

| Trạng thái nội bộ | Điều kiện | Quyết định |
|---|---|---|
| <code>VERIFIED_SUCCESS</code> | Đã đọc lại mọi asset bắt buộc; checksum/digest trùng build; metadata đúng | Chấp nhận publish; chuyển sang quality gate tiếp theo |
| <code>VERIFIED_ABSENT</code> | Có bằng chứng tin cậy rằng request không được commit, chưa có artifact và không có ghi đang chạy | Được xét retry theo policy |
| <code>PARTIAL</code> | Một số asset tồn tại nhưng publication thiếu | Dừng và dùng quy trình repair/re-publish được phê duyệt |
| <code>CONTENT_CONFLICT</code> | Cùng identity đã tồn tại với nội dung khác | Dừng; không redeploy/overwrite |
| <code>UNKNOWN</code> | Không đủ quyền, log thiếu, backend không đọc được, hoặc nhiều writer đang chạy | Dừng tự động, báo người phụ trách |
| <code>CONFIG_ERROR</code> | Lỗi xác thực, đường dẫn, version policy hoặc cấu hình được xác nhận | Sửa cấu hình, không retry nguyên trạng |

<code>VERIFIED_ABSENT</code> phải dựa trên nhiều yếu tố phù hợp bối cảnh; một kết quả Search API rỗng ngay sau upload **không đủ** để đặt trạng thái này.

## 6. Chuẩn bị bằng chứng trước khi phát hành

Muốn xác minh sau timeout, pipeline cần có thông tin từ **trước khi bắt đầu publish**, không chỉ log lỗi cuối cùng.

| Bằng chứng | Ví dụ | Dùng để làm gì? |
|---|---|---|
| **Package identity** | <code>com.example:catalog-api:2.4.0</code> | Xác định chính xác release cần kiểm tra |
| **Repository đích** | <code>maven-releases</code> (hosted) | Tránh kiểm nhầm group/proxy |
| **Build identity** | Git full SHA + CI run ID | Phân biệt các build cùng version |
| **Tệp thực tế** | JAR, POM, sources, Javadoc, npm tarball, OCI manifest | Xác định phạm vi một publication |
| **Digest** | SHA-256 của JAR; integrity npm; OCI manifest digest | Xác minh byte không bị thay |
| **Thời điểm** | Bắt đầu/được nhận lần cuối, thời điểm lỗi | Ghép log CI, reverse proxy, Nexus |
| **Publisher identity** | Tên service account/role | Kiểm tra quyền và ownership |
| **Trạng thái retry** | Attempt ID và số lần đã gửi | Tránh có nhiều writer vô tình cùng phát hành |

Ví dụ một publish intent lưu trong CI artifact/log đã che thông tin nhạy cảm:

~~~yaml
publish_intent:
  id: "catalog-api-2.4.0-ci482"
  ci_run: "482"
  git_commit: "FULL_COMMIT_SHA"
  repository: "maven-releases"
  package: "com.example:catalog-api:2.4.0"
  expected_assets:
    - "catalog-api-2.4.0.jar"
    - "catalog-api-2.4.0.pom"
  sha256_jar: "SHA256_FROM_THIS_BUILD"
  sha256_pom: "SHA256_FROM_THIS_BUILD"
  publish_attempts: 1
  state: "UNKNOWN"
  approved_retry_count: 0
~~~

Đây là **minh họa của bản ghi kiểm toán**, không phải cấu hình tự động mà Nexus bắt buộc hỗ trợ. Chỉ điền digest thật của cùng lần build; không tạo lại JAR từ source rồi mặc định hash sẽ luôn giống nếu toolchain hoặc timestamp không được kiểm soát.

**Không lưu password, access token, bearer token, raw Authorization header hay đường URL chứa secret** trong bản ghi intent hoặc log phục vụ điều tra.

## 7. Kiểm chứng sau lỗi: đọc đúng hosted và đúng asset

### Phạm vi xác minh

Để kết luận một publication Maven đã hoàn tất, phải nhìn **tập asset kỳ vọng**, không chỉ một dòng component trên UI:

1. Tọa độ groupId/artifactId/version nằm ở **hosted repository định publish**.
2. JAR/WAR hoặc artifact chính **có thể tải**.
3. POM có thể tải và mô tả đúng dependency/tọa độ.
4. Nếu pipeline yêu cầu, sources JAR, Javadoc JAR, chữ ký hoặc metadata khác cũng có mặt và hợp lệ.
5. Byte tải xuống khớp **digest ghi trước publish**; với snapshot cần xác định exact timestamped asset trước khi so.

Nexus có REST API để duyệt/tìm component và asset, nhưng **Search API có thể chưa phản ánh ngay lập tức một lần upload** nếu chỉ mục chưa cập nhật. Một truy vấn tìm kiếm rỗng không đủ để xác định không có dữ liệu. Đọc trực tiếp asset qua endpoint hosted và đối chiếu log/metadata thường cho bằng chứng mạnh hơn.

### Ví dụ chỉ đọc: xác minh JAR release qua HTTPS

Giả sử CI đã lưu <code>EXPECTED_SHA256</code> của JAR trước khi publish và có một URL **chính xác** đến hosted. Đoạn Bash dưới đây chỉ thực hiện đọc, không publish hay xóa gì:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Các biến này phải được CI cung cấp từ publish intent đã lưu.
# ASSET_URL là đường JAR thuộc hosted, không phải URL tìm kiếm/group.
test -n "$ASSET_URL"
test -n "$EXPECTED_SHA256"

DOWNLOADED="$(mktemp)"
trap 'rm -f "$DOWNLOADED"' EXIT

# Đối với private repo, cấu hình credential đọc trong môi trường runner
# theo chính sách tổ chức. Không thêm password/token vào URL.
curl --fail --silent --show-error \
  --proto '=https' --max-redirs 0 \
  --output "$DOWNLOADED" "$ASSET_URL"

# Chỉ trả kết quả OK khi byte của đúng asset khớp digest đã ghi.
printf '%s  %s\n' "$EXPECTED_SHA256" "$DOWNLOADED" | sha256sum --check -
~~~

Đoạn ví dụ cần có <code>ASSET_URL</code> và <code>EXPECTED_SHA256</code> được khai báo ở runner; lệnh <code>curl</code> sẽ không thành công với private repo nếu thiếu credential đọc. Dùng kênh xác thực an toàn đã được phê duyệt (ví dụ netrc file có quyền tối thiểu được CI cấp hoặc client Maven đã cấu hình), không in secret ra dòng lệnh/log. Việc dùng <code>--max-redirs 0</code> tránh vô tình gửi credential qua đích redirect không được kiểm soát; nếu hạ tầng hợp lệ cần redirect thì phải kiểm tra điểm đích theo chính sách.

**Trường hợp không match** không đủ để kết luận lần publish trước chưa thành công. Có thể artifact đã tồn tại với nội dung **khác**, URL đọc nhầm hoặc file bị thay đổi sau upload. Khi hash khác, chuyển sang trạng thái <code>CONTENT_CONFLICT</code> và điều tra, **không retry tự động**.

### Xác minh metadata và log

Nếu đọc JAR thành công nhưng POM không có, đó là trạng thái **publication chưa đầy đủ**. Không đánh dấu <code>VERIFIED_SUCCESS</code> chỉ nhờ JAR khớp hash. Cần kiểm tra Nexus access/request log theo thời gian, HTTP method và asset path, đồng thời kiểm tra dữ liệu ở hosted chứ không nhầm bản cache từ group hoặc Maven local repository.

## 8. Maven release: không ghi đè phiên bản đã phát hành

Maven release điển hình:

~~~text
com.example:catalog-api:2.4.0
Hosted: maven-releases
Đường asset:
com/example/catalog-api/2.4.0/catalog-api-2.4.0.jar
com/example/catalog-api/2.4.0/catalog-api-2.4.0.pom
~~~

**Khuyến nghị:** hosted release cấu hình **không cho redeploy** và account CI chỉ có quyền đủ để xuất bản theo quy trình. Nếu lần đầu Nexus đã ghi thành công nhưng client mất response, lần retry có thể nhận lỗi “artifact already exists” hoặc conflict. Đây có thể là dấu hiệu **lần đầu đã commit**, chứ không phải chứng minh hỏng.

### Runbook riêng cho release

1. CI phải giữ bản JAR/POM và SHA-256 từ build đã kiểm thử. **Không rebuild khi đang điều tra**.
2. Nếu client timeout/5xx, đọc đúng JAR và POM từ <code>maven-releases</code> bằng quyền thích hợp.
3. Nếu **mọi asset bắt buộc khớp hash** và repository/path đúng: ghi <code>VERIFIED_SUCCESS</code> dù lệnh deploy trước báo lỗi kết nối.
4. Nếu asset tồn tại nhưng hash khác: **dừng**; kiểm tra publish trùng version, version đã có trước CI run, hoặc một publisher khác ghi đè.
5. Nếu chỉ có JAR hoặc chỉ có POM: **dừng và xử lý trạng thái partial** theo runbook Nexus, thay vì bật Allow redeploy cho toàn kho.
6. Nếu được chứng minh không có dữ liệu và không có upload đang chạy: có thể retry **cùng tệp, cùng GAV, cùng account**, với retry budget hữu hạn và xác minh lại.

Ví dụ Maven Deploy Plugin:

~~~bash
mvn -B -ntp -s ci-settings.xml clean deploy
~~~

Lệnh trên chạy cả build/test và deploy; **không dùng lại nguyên lệnh như một “retry truyền tải”** khi nó có thể tạo JAR khác. Nếu cần khôi phục riêng bước publish, phải dùng pipeline có artifact **đã đóng băng** và cơ chế upload lại được cho phép, hoặc một công cụ được kiểm soát sử dụng chính xác binary/POM đã được kiểm thử. Nếu không có cách tách build và publish an toàn, nên đưa run sang quy trình điều tra thay vì rebuild tùy tiện.

## 9. Maven snapshot: cùng base version có thể khác binary

Snapshot như <code>2.5.0-SNAPSHOT</code> thường được publish dưới dạng **unique snapshot** có timestamp/build number và metadata trỏ đến bản mới nhất. Một lần retry gọi lại plugin deploy từ project có thể:

- Sinh hoặc upload bản timestamped mới.
- Cập nhật <code>maven-metadata.xml</code> trỏ đến snapshot khác.
- Tạo kết quả khó đối chiếu khi hai pipeline có cùng baseVersion.
- Khiến Maven consumer nhận nội dung mới nếu chính sách refresh metadata cho phép.

Ví dụ:

~~~text
Coordinate logic: com.example:catalog-api:2.5.0-SNAPSHOT

Lần publish A: catalog-api-2.5.0-20261130.083000-2.jar
Lần publish B: catalog-api-2.5.0-20261130.083200-3.jar
~~~

Tên file là ví dụ minh họa. **Một bản mới không tự động là lần retry “giống y hệt”**; có thể đó là một publication mới.

Quy trình an toàn hơn:

1. Ghi **unique snapshot version**, timestamp/build number thực và checksum của CI run khi có.
2. Kiểm tra <code>maven-metadata.xml</code> từ hosted cùng các asset timestamped có liên quan. Đừng chỉ kiểm tra tồn tại đường <code>2.5.0-SNAPSHOT</code>.
3. Đối chiếu đúng file được upload bởi CI run; ghi lại metadata có thể đã bị run khác cập nhật sau đó.
4. Serialize/khóa publish theo baseVersion hoặc dùng định danh build riêng để tránh hai writer đè metadata của nhau.
5. Chỉ tạo một snapshot mới nếu điều đó là **ý định phát hành mới được phép**, chứ không gọi nó là retry của artifact cũ.

Nếu pipeline phát hiện unique snapshot từ run này đã có trên Nexus và đúng hash, **không upload thêm chỉ để làm sạch trạng thái CI**. Có thể ghi nhận <code>VERIFIED_SUCCESS</code> với chứng cứ thực tế.

## 10. Gradle maven-publish: publication có nhiều asset

Gradle có thể publish JAR, sources JAR, Javadoc JAR, Maven POM và Gradle Module Metadata qua task như:

~~~bash
./gradlew --no-daemon \
  publishMavenJavaPublicationToNexusRepository
~~~

Một lỗi timeout sau khi Gradle upload binary JAR **không bảo đảm** POM, sources, Javadoc hay file <code>.module</code> đã được upload. Ngoài ra, chạy lại Gradle task có thể tạo artifact khác nếu build không tái lập hoàn toàn.

Nên kiểm:

| Asset | Yêu cầu sau lỗi |
|---|---|
| Binary JAR | Đúng GAV và SHA-256 |
| POM | Khớp metadata/dependency mong đợi |
| Sources/Javadoc JAR | Nếu pipeline yêu cầu, phải hiện diện và khớp |
| Gradle Module Metadata | Nếu xuất bản, phải hợp lệ, truy cập được |
| Snapshot metadata | Trỏ đến bản dự kiến hoặc được ghi rõ nếu có cập nhật tiếp |

**Không sửa trực tiếp file trong blob store hay bản ghi database** để điền phần thiếu. Dùng task xuất bản, API hoặc quy trình khôi phục được Nexus hỗ trợ, đồng thời giữ nguyên log để điều tra nếu publication đã ở trạng thái partial.

## 11. npm: package version, integrity và nguy cơ publish trùng

Với npm hosted repository trong Nexus, một lần <code>npm publish</code> có thể gặp timeout ngay sau khi registry đã nhận tarball và metadata package. Chính sách có cho phép ghi đè cùng tên/version hay không phụ thuộc cấu hình registry, tính năng và quy tắc quản trị. **Không mặc định npm hosted hoạt động giống registry.npmjs.org hoặc cho phép publish lại mọi version.**

Ví dụ package <code>@example/catalog-client@2.4.0</code>:

~~~bash
# Ví dụ minh họa; cần cấu hình .npmrc và quyền publish từ CI secret store.
npm publish ./example-catalog-client-2.4.0.tgz \
  --registry "https://nexus.example.internal/repository/npm-hosted/"
~~~

Với tình huống UNKNOWN, thay vì publish lại ngay:

1. Truy vấn **đúng registry hosted**, không phải một group có thể lấy package từ member khác.
2. Xác nhận <code>name</code>, <code>version</code> và metadata phân phối; kiểm tra <code>dist.integrity</code> hoặc <code>dist.shasum</code> nếu registry trả về.
3. Tải tarball thực bằng client được cấp quyền, so nội dung/hash với **tarball đã đóng băng trước publish**.
4. Nếu có đúng version với integrity/hash khớp và metadata đầy đủ, đánh dấu thành công.
5. Nếu cùng version nhưng nội dung khác, dừng và điều tra. **Không sử dụng unpublish rồi publish lại** làm cách sửa tự động.
6. Nếu chưa có bằng chứng commit và không có xung đột, chỉ retry trong giới hạn policy và bằng chính tarball đã đóng băng.

Truy vấn chỉ đọc minh họa:

~~~bash
npm view "@example/catalog-client@2.4.0" \
  dist.integrity dist.tarball --json \
  --registry "https://nexus.example.internal/repository/npm-hosted/"
~~~

Đoạn lệnh này có thể cần authentication được cấu hình qua <code>.npmrc</code> tạm của CI. Giá trị <code>dist.integrity</code> nếu có thường ở dạng **Subresource Integrity** (ví dụ SHA-512 base64), không phải chuỗi SHA-256 hex. Không so sánh thô hai định dạng hash khác nhau. Nếu registry không trả integrity, dùng phương án tải tarball và đối chiếu byte cùng chính sách của tổ chức.

**Nên pack một lần, publish nhiều nơi từ cùng tarball khi được cho phép**, thay vì chạy lại các bước build/pack có thể tạo file khác. Một lần retry upload phải giữ cùng nội dung đã được kiểm thử.

## 12. Docker/OCI: cần kiểm tra manifest digest, không chỉ tag

Quá trình Docker push gồm nhiều bước: upload hoặc xác nhận sự tồn tại của layer/config blob, sau đó đẩy **manifest** để định danh image. Registry có thể đã lưu một số layer nhưng chưa có manifest; hoặc manifest đã được ghi nhưng client mất response.

Một tag như <code>registry.example.internal/catalog-api:staging</code> là **nhãn tham chiếu có thể thay đổi**. Cần phân biệt:

| Định danh | Ý nghĩa | Độ tin cậy khi xác minh |
|---|---|---|
| <code>catalog-api:staging</code> | Tag logic, có thể được gán lại | Không chứng minh image vẫn là bản CI đã push |
| <code>catalog-api:2.4.0</code> | Tag theo phiên bản, nên được bảo vệ bởi policy | Vẫn cần kiểm tra digest; tag có thể thay đổi nếu registry cho phép |
| <code>catalog-api@sha256:...</code> | Digest của manifest (hoặc index) cụ thể | Định danh nội dung chính xác hơn nếu so đúng loại manifest |

Sau timeout từ <code>docker push</code>, phải kiểm tra:

1. Registry/namespace đúng **Docker hosted**, không bị nhầm proxy/group hoặc hostname.
2. Manifest có tồn tại tại tag hoặc digest dự kiến hay không.
3. Digest từ registry có khớp **expected manifest/index digest** ghi từ bản build/push không.
4. Các layer có thể pull được, image kiểm tra hoạt động đúng theo pipeline.
5. Nếu manifest chưa có, xem log và chính sách hỗ trợ resumable upload; layer hiện có **chưa đủ** để coi publish đã thành công.

Ví dụ với Docker Buildx khi công cụ hỗ trợ đọc registry:

~~~bash
docker buildx imagetools inspect \
  "registry.example.internal/catalog-api:2.4.0"
~~~

Lệnh đọc metadata ở registry; có thể cần Docker credentials. Để kiểm chứng đầy đủ, dùng image/manifest digest đã ghi từ cùng CI run, không so bừa <code>docker image inspect</code> local image ID với **remote manifest digest**: chúng là các định danh khác nhau. Với multi-platform image, cần phân biệt **OCI image index/manifest list digest** với digest của từng platform manifest.

**Không retry Docker push đến tag production đang thay đổi** khi chưa khóa quyền ghi/tag ownership. Tốt hơn là publish một tag duy nhất theo build và deploy bằng digest đã kiểm chứng, sau đó thực hiện promotion/đổi tag qua bước có phê duyệt theo chính sách.

## 13. Retry policy: giới hạn, backoff, jitter và quyền sở hữu

Retry chỉ nên diễn ra khi **đã qua bước xác minh trạng thái** và còn cơ sở tin rằng thao tác có thể lặp an toàn. Không dùng chuỗi retry vô hạn hoặc retry trên mọi mã HTTP.

Một chính sách minh họa:

| Điều kiện | Hành động |
|---|---|
| Timeout/502/504 nhưng read-back đủ và hash khớp | **Dừng retry, ghi success đã xác minh** |
| Read-back thấy version tồn tại nhưng hash khác | **Dừng**, báo conflict |
| Read-back thiếu một phần asset | **Dừng**, áp dụng quy trình recovery cho partial |
| Read-back không thể thực hiện do Nexus DB/storage lỗi | **UNKNOWN**, không ghi thêm |
| Đã xác nhận request không commit và endpoint hồi phục | Thử lại **cùng input**, số lần hữu hạn |
| HTTP 429 với <code>Retry-After</code> | Tôn trọng thời gian chờ và giới hạn; vẫn xác minh trạng thái trước retry |
| HTTP 401/403/400 do policy | Sửa cấu hình hoặc quyền, không retry nguyên trạng |

Ví dụ logic thuật toán ở mức khái niệm, không gắn với công cụ CI cụ thể:

~~~text
publish_with_verification(intent):
    freeze_binary_and_metadata(intent)
    acquire_lock(intent.repository, intent.coordinate_or_tag)

    for attempt in 1..MAX_ATTEMPTS:
        outcome = publish_same_frozen_input(intent)

        if outcome.is_confirmed_success:
            if remote_readback_matches_every_required_asset(intent):
                return VERIFIED_SUCCESS
            return PARTIAL_OR_UNKNOWN

        if outcome.is_deterministic_configuration_error:
            return CONFIG_ERROR

        observation = inspect_remote_hosted_and_logs(intent)
        if observation.matches_all_required_digests:
            return VERIFIED_SUCCESS
        if observation.has_different_content:
            return CONTENT_CONFLICT
        if observation.is_partial_or_inconclusive:
            return UNKNOWN

        if not observation.confirms_not_committed:
            return UNKNOWN
        if attempt == MAX_ATTEMPTS:
            return UNKNOWN

        sleep_with_bounded_exponential_backoff_and_jitter()

    return UNKNOWN
~~~

Đây là **pseudocode**, không phải một script có thể chạy trực tiếp. Mỗi môi trường cần thiết kế khóa publish, log và giao diện truy vấn phù hợp. Với CI runner, khóa theo tọa độ/version hoặc tag giúp giảm rủi ro hai run cùng upload, nhưng **khóa trong CI không thay thế quyền và policy phía Nexus** khi có publisher bên ngoài hệ thống CI.

### Quy tắc vận hành cho backoff

- Đặt **MAX_ATTEMPTS** nhỏ, rõ ràng theo SLO; mỗi lần retry phải có kết quả read-back mới.
- Dùng **exponential backoff có jitter** để không đồng loạt tăng tải lúc Nexus vừa hồi phục.
- Tôn trọng <code>Retry-After</code> từ gateway/registry nếu có, nhưng không bỏ bước xác minh commit.
- Retry cùng **đường hosted, account, nội dung bất biến**; không thay GAV, nâng version hoặc đổi URL chỉ để làm hết lỗi.
- Sau khi hết budget hoặc thiếu bằng chứng, **trả trạng thái UNKNOWN** thay vì tự chấp nhận thành công/thất bại giả.

## 14. Xung đột đồng thời và tính bất biến của release

Một kịch bản nguy hiểm:

~~~text
CI #482  build commit A  -> com.example:catalog-api:2.4.0
CI #483  build commit B  -> com.example:catalog-api:2.4.0

CI #482 upload hoàn tất nhưng mất response.
CI #483 chạy sau đó và thấy version 2.4.0 đã tồn tại.
~~~

Nếu chỉ kiểm tra “GAV đã có”, CI #483 có thể nhầm artifact của #482 là của mình. **So checksum với artifact của chính CI run** sẽ phát hiện binary khác. Không được tự xóa phiên bản trên Nexus để #483 upload lại.

Thiết kế nên dùng:

1. **Một owner cho mỗi release version**: version/tag được cấp bởi một quy trình phát hành duy nhất.
2. **Không cho redeploy release** nếu công cụ và edition hỗ trợ policy thích hợp.
3. **Lock publish** theo GAV/tag để tránh hai CI run phát hành trùng.
4. **Build once, publish/promote cùng một artifact**: lưu binary đã kiểm thử, không rebuild khi retry.
5. **Digest làm bằng chứng cuối**: GAV/tag cho biết tên, digest cho biết chính xác nội dung.
6. **Tách giai đoạn**: CI build → kiểm tra → publish → read-back → phê duyệt → CD deploy.

Một sự kiện “đã tồn tại” với hash **khớp** có thể cho phép kết luận thao tác dự kiến đã được hoàn thành, nếu đã kiểm tra đầy đủ metadata và quyền sở hữu. Nếu hash **khác**, kết quả là xung đột, không phải một cơ hội “force push”.

## 15. Khi dữ liệu chỉ được ghi một phần

Với một publication Maven/Gradle có nhiều asset, server có thể tiếp nhận JAR nhưng thất bại khi ghi POM hoặc metadata; với OCI, layer có thể tồn tại mà chưa có manifest; với npm, metadata hoặc tarball có thể chưa đồng nhất. Tình trạng này không nên bị che bằng một phép kiểm “repository có package rồi”.

**Quy trình xử lý:**

1. Cô lập quyết định publish: tạm dừng consumer sử dụng version bị nghi ngờ nếu có rủi ro.
2. Ghi nhận **tập asset hiện có** và từng digest, không chỉ tên component.
3. Kiểm tra log Nexus, blob store, DB và policy; xác định upload nào thực sự hoàn tất.
4. Nếu có quy trình **repair/redeploy phần thiếu** được version Nexus/format hỗ trợ và chủ sở hữu phê duyệt, thực hiện với binary/POM gốc.
5. Nếu không có đường sửa an toàn, dừng sử dụng version đó, ghi nhận incident và xem xét phát hành **version mới** sau khi đã hoàn tất thủ tục xử lý bản lỗi.
6. Chỉ mở lại luồng CD sau khi các kiểm tra read-back, checksum và dependency resolution đạt.

**Không tự chỉnh sửa metadata DB, xóa file trong blob store hoặc gọi API delete trên một component đang được người khác sử dụng.** Các thao tác phục hồi và dọn dẹp phải theo quy trình Nexus hỗ trợ cùng kế hoạch backup/rollback.

## 16. Runbook thực chiến khi CI báo publish timeout

Giả sử CI release Java <code>catalog-api:2.4.0</code> dùng Maven Deploy Plugin, Nexus hosted <code>maven-releases</code>. Job báo:

~~~text
Upload artifact... connection reset / read timeout
Process exit code: non-zero
Không nhận được HTTP response cuối cùng
~~~

### Giai đoạn A — Khoanh vùng

1. **Không bấm retry ngay** và không chạy lại <code>mvn clean deploy</code> nếu có khả năng rebuild JAR.
2. Ghi thời điểm, URL đích, user CI, version, commit, CI run và checksum JAR/POM đã build.
3. Xác nhận đúng repository <code>maven-releases</code>, không phải <code>maven-public</code> group.
4. Tìm HTTP request tương ứng trong log Nexus/reverse proxy bằng thời điểm, method, path và thông tin correlation nếu có; không log secret.

### Giai đoạn B — Xác minh trạng thái phía Nexus

1. Tải trực tiếp JAR qua hosted bằng tài khoản đọc hợp lệ và so SHA-256.
2. Tải POM, kiểm tra GAV/dependency và so với nội dung đã build hoặc bản ghi publication.
3. Kiểm tra sources/Javadoc/chữ ký nếu quy trình release yêu cầu.
4. Nếu UI/API Search chưa hiển thị, không vội kết luận absent; kiểm tra URL asset thực và log.
5. Kiểm tra có publisher khác vừa ghi cùng version không.

### Giai đoạn C — Ra quyết định

| Quan sát sau điều tra | Quyết định | Trạng thái cuối |
|---|---|---|
| JAR + POM + asset bắt buộc đủ, hash đúng, repository đúng | Không retry; ghi success đã xác minh | <code>VERIFIED_SUCCESS</code> |
| Có version cùng tên nhưng checksum khác | Dừng, kiểm tra source/owner; giữ bằng chứng | <code>CONTENT_CONFLICT</code> |
| JAR đủ nhưng POM thiếu, hoặc metadata lỗi | Tạm dừng, dùng quy trình recovery được duyệt | <code>PARTIAL</code> |
| Không thể truy vấn vì Nexus offline/DB lỗi | Đợi phục hồi quan sát; không phát sinh ghi mới | <code>UNKNOWN</code> |
| Có bằng chứng chắc chắn không commit, không có writer khác | Retry cùng artifact và budget hữu hạn | <code>RETRY_ALLOWED</code> |

### Giai đoạn D — Kết thúc

1. Lưu log điều tra, kết quả checksum, link artifact và lý do quyết định.
2. Cập nhật kết quả CI bằng trạng thái thực sự được xác minh; nếu vẫn UNKNOWN thì không đánh dấu xanh giả.
3. Cho consumer/CD chạy khi artifact đủ, bất biến theo release policy và đã qua quality gate.
4. Cập nhật retry policy, timeout của client/proxy, monitoring Nexus và hướng dẫn vận hành nếu sự cố tái diễn.

## 17. Kiểm thử chính sách retry bằng fault injection an toàn

Một chính sách chưa được diễn tập có thể thất bại đúng khi production gặp sự cố. Nên kiểm thử trong **Nexus lab** hoặc môi trường staging với artifact giả, không đụng release đang dùng.

| Tình huống kiểm thử | Cách tạo tình huống ở mức kiểm soát | Kết quả mong đợi |
|---|---|---|
| Client nhận success | Publish thử bình thường | Read-back khớp, <code>VERIFIED_SUCCESS</code> |
| Server lưu thành công nhưng client mất response | Mô phỏng lỗi response tại test gateway sau khi backend hoàn tất | Read-back khớp, **không retry** |
| Request bị chặn trước khi tới Nexus | Chặn request ở test gateway có log xác nhận | Sau xác minh absent, retry hữu hạn |
| Artifact đã tồn tại cùng hash | Publish intent lại đúng version/content đã ghi | Xác nhận đúng content; không cần upload lại |
| Artifact tồn tại khác hash | Hai build thử cùng GAV nhưng byte khác | Dừng với <code>CONTENT_CONFLICT</code> |
| Publication thiếu POM | Mô phỏng thất bại giữa các asset ở môi trường thử nghiệm | <code>PARTIAL</code>, không tự xóa/overwrite |
| Docker tag đổi bởi writer khác | Một test publisher cập nhật tag được phép | So digest phát hiện drift, không coi là success |
| Nexus/search tạm không sẵn sàng | Mô phỏng lỗi đọc/độ trễ trên hạ tầng test | <code>UNKNOWN</code>, không ghi thêm |

Điểm kiểm thử quan trọng là **khả năng nhận ra tình huống đã commit nhưng response thất lạc**. Hệ thống retry đúng phải tránh tạo thêm bản publish trong trường hợp này.

## 18. Checklist đưa quy trình retry vào CI/CD

- [ ] Pipeline lưu đúng **publish intent**: repository hosted, package identity, commit, CI run, danh sách asset.
- [ ] Đã tính checksum/digest của **bản build cố định** trước khi publish.
- [ ] Xử lý timeout, HTTP 502/504/5xx và connection reset như **kết quả chưa xác định** cho đến khi read-back.
- [ ] Kiểm tra đủ asset bắt buộc, không dựa vào Search API hoặc trạng thái “có component” đơn lẻ.
- [ ] Với Maven/Gradle, kiểm JAR/POM cùng sources/Javadoc/module metadata theo policy.
- [ ] Với snapshot, xác định **unique timestamped asset** và thay đổi metadata liên quan.
- [ ] Với npm, so đúng package version và integrity/tarball; không tự động unpublish.
- [ ] Với Docker/OCI, so manifest/index digest; không chỉ nhìn tag hay layer tồn tại.
- [ ] CI không rebuild để retry cùng version trừ khi có quy trình bảo đảm byte thực sự bất biến.
- [ ] Release có policy chống redeploy, khóa publish và owner rõ ràng.
- [ ] Retry có giới hạn lần thử, exponential backoff/jitter, tuân thủ Retry-After khi phù hợp.
- [ ] Các trạng thái <code>PARTIAL</code>, <code>UNKNOWN</code>, <code>CONTENT_CONFLICT</code> đều chặn tiếp tục CD.
- [ ] Có log quan sát, tài khoản đọc tối thiểu để verify và runbook khôi phục được phê duyệt.
- [ ] Chính sách đã được kiểm thử trong môi trường an toàn bằng các tình huống mất response và ghi thành công.

## 19. Tóm tắt

Trong Nexus Repository, publish không phải một hành động “chắc chắn thất bại” chỉ vì CI mất phản hồi. Lệnh client có thể timeout sau khi server đã ghi artifact; với publication gồm nhiều asset, kết quả còn có thể chỉ **thành công một phần**. Do đó, trước khi retry cần **kiểm tra trạng thái từ đúng hosted repository, đối chiếu toàn bộ nội dung với checksum/digest của bản build gốc, phân biệt thành công/xung đột/partial/unknown**, sau đó mới xét retry hữu hạn.

Nguyên tắc này xuyên suốt Maven, Gradle, npm và Docker/OCI, dù cách xác minh chi tiết khác nhau. Một quy trình CI/CD an toàn phải coi **tính bất biến, quyền xuất bản và khả năng truy vết artifact** là điều kiện của việc retry — không phải các bước làm sau khi đã ghi đè dữ liệu.
