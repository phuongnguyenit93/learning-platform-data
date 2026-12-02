# Phân biệt proxy cache với bản sao đầy đủ của kho nguồn

> **Chương:** Proxy và cache. **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — học cách vận hành Sonatype Nexus Repository để phân phối artifact Maven, npm và Docker bằng hosted/proxy/group repository, quản lý CI/CD, lưu trữ, quyền, sao lưu và sự cố.

## 1. Tại sao phân biệt này quan trọng?

Một nhóm triển khai Nexus Repository nội bộ, tạo `maven-central-proxy` hướng tới Maven Central rồi nói: “Từ giờ công ty đã có **bản sao Maven Central**. Khi Internet mất, mọi dependency Java vẫn tải được.” Đây là một **giả định sai** và có thể dẫn đến sự cố lớn khi build hoặc cần khôi phục môi trường.

**Proxy repository trong Nexus về cơ bản là cache theo nhu cầu (on-demand):** khi client yêu cầu một artifact, Nexus tìm trong cache; nếu chưa có, Nexus hỏi kho nguồn (upstream), nhận dữ liệu, lưu cục bộ và trả cho client. Nó **không tự tải toàn bộ mọi package/version** trong kho nguồn chỉ vì được cấu hình URL proxy. Nội dung chưa từng được yêu cầu có thể hoàn toàn không tồn tại trên máy chủ Nexus.

Ví dụ, nếu nhóm chỉ tải `org.slf4j:slf4j-api:2.0.16`, Nexus có thể cache các file tương ứng, nhưng điều đó không chứng minh nó đã cache `org.slf4j:slf4j-api` ở mọi version, tất cả dependency khác của Maven Central hay các metadata cần thiết cho mọi kiểu truy vấn.

**Mục tiêu bài học:** người học tự chứng minh “đã cache cái gì”, hiểu khi nào phải liên hệ upstream, và lựa chọn giải pháp phù hợp nếu nghiệp vụ yêu cầu offline, phân phối đa vùng hoặc phục hồi thảm họa.

Sau bài này, người học có thể:

1. So sánh proxy cache, hosted, group repository, mirror đầy đủ, content replication và backup.
2. Giải thích cache miss, cache hit, metadata TTL, component TTL và negative cache (404).
3. Kiểm chứng bằng Maven, npm và Docker rằng “đã từng tải” **khác** “đã có toàn bộ kho nguồn”.
4. Đánh giá tác động khi upstream chậm/mất kết nối, khi một version mới vừa xuất hiện hoặc khi nguồn gốc thay đổi nội dung.
5. Thiết kế phương án cache warming theo tập dependency cố định, theo dõi hiệu quả cache và lập runbook cho CI/CD.

## 2. Mô hình truy xuất thực tế: on-demand

```mermaid
flowchart TD
    C["Maven / npm / Docker client"] --> G["Nexus group repository"]
    G --> P["Nexus proxy repository"]
    P --> Q{"Nội dung đã cache và hợp lệ?"}
    Q -- "Có" --> H["Trả dữ liệu từ local cache"]
    Q -- "Chưa có / cần kiểm tra upstream" --> U["Remote registry (upstream)"]
    U --> E{"Upstream có nội dung?"}
    E -- "Có" --> S["Nexus tải, cache rồi trả cho client"]
    E -- "Không (404)" --> N["Negative cache: nhớ kết quả Not Found theo TTL"]
    S --> C
    H --> C
    N --> C
```

Trong hệ thống thực tế còn có kiểm tra authentication, authorization, format-specific metadata, cache validation và chính sách chặn upstream. Sơ đồ này chỉ diễn tả **ý chính**: nội dung được đưa vào cache **khi có yêu cầu phù hợp**, chứ không phải một tác vụ tự đồng bộ toàn bộ upstream.

### 2.1. Những lớp cache cần phân biệt

| Tầng | Ai quản lý? | Cache gì? | Một hạn chế cần nhớ |
| --- | --- | --- | --- |
| Cache cục bộ Maven/Gradle | Client hoặc CI runner | Artifact, POM, module metadata đã resolve | Build từ cache này có thể thành công dù Nexus đang lỗi |
| Cache cục bộ npm | npm client/runner | Tarball và metadata theo cơ chế npm | Không chứng minh tarball tương ứng đã nằm trên Nexus |
| Cache image Docker | Docker Engine/container runtime | Image layers/manifests đã pull | Node khác hoặc architecture khác có thể thiếu layer |
| **Nexus proxy cache** | Nexus Repository | Artifact và metadata đã được yêu cầu từ một upstream | Không bao phủ mọi artifact/version của upstream |
| Cache của upstream/CDN | Nhà cung cấp registry | Nội dung đã được CDN edge lưu | Không thuộc quyền sở hữu hay chính sách backup của tổ chức |

Nếu chạy một Maven build trong máy phát triển đã có `~/.m2/repository` đầy đủ, yêu cầu có thể **không đến Nexus**. Muốn đo cache server, cần runner có local cache riêng mới, đối chiếu Nexus request log hoặc metrics upstream.

### 2.2. Vòng đời một artifact đi qua proxy

1. **Chưa truy cập:** `maven-central-proxy` đã được tạo nhưng chưa có `com.google.guava:guava:33.2.1-jre`. Nó là một **cache miss**.
2. **Client hỏi:** Maven gửi request tới `maven-public`; Nexus chuyển qua `maven-central-proxy` khi các thành viên khác không đáp ứng.
3. **Upstream trả dữ liệu:** proxy tải các asset cần thiết, ghi chúng vào blob store/metadata và chuyển kết quả cho client.
4. **Client khác hỏi cùng nội dung:** nếu dữ liệu cache còn hợp lệ theo chính sách, Nexus có thể phục vụ từ bộ nhớ lưu trữ cục bộ, tiết kiệm lưu lượng và giảm phụ thuộc network.
5. **TTL hết hạn:** Nexus có thể kiểm tra lại upstream để xác định có phiên bản/metadata thay đổi. Hết TTL **không đồng nghĩa tự xóa binary đã cache**.
6. **Cleanup:** artifact không còn được dùng có thể bị cleanup theo chính sách, làm cache nhỏ hơn; lần truy cập tiếp theo có thể cần tải lại.

Một repository proxy **không phải nguồn chân lý** (system of record) cho nội dung do upstream sở hữu. Nếu tổ chức trực tiếp xây và phát hành một gói nội bộ, **hosted** mới là nơi nhận xuất bản chính thức; proxy là cổng/cache cho nội dung từ bên khác.

## 3. So sánh proxy cache và bản sao đầy đủ

Trong công việc, từ “mirror” đôi khi được dùng không chặt chẽ: **Maven mirror** là quy tắc đổi URL client; **Nexus proxy** là cache có tính năng proxy; **full mirror** là một bản sao được duy trì theo mục tiêu bao phủ rõ ràng. Không dùng các thuật ngữ này như thể đồng nghĩa.

| Tiêu chí | Nexus proxy cache thông thường | Bản sao đầy đủ của upstream (full mirror) |
| --- | --- | --- |
| Cách nạp nội dung | Theo yêu cầu của client | Theo quy trình bulk sync/replication phù hợp với phạm vi toàn bộ nguồn |
| Nội dung lúc khởi tạo | Thường rỗng hoặc rất ít | Phải có bước sao chép toàn bộ phạm vi được cam kết |
| Bảo đảm mọi version có sẵn? | **Không**; chỉ những phần đã được tải/cache và chưa bị dọn | Chỉ có thể cam kết sau khi định nghĩa phạm vi, đồng bộ và kiểm tra completeness |
| Upstream có version mới | Thường chỉ được phát hiện khi client truy vấn hoặc metadata được làm mới | Cần cơ chế đồng bộ thay đổi và đánh giá độ trễ |
| Upstream mất kết nối | Một số nội dung đã cache có thể còn phục vụ được; nội dung mới chưa cache sẽ thiếu | Có thể đáp ứng toàn bộ phạm vi đã đồng bộ, nếu hệ thống bản sao và metadata vẫn hoạt động |
| Dung lượng và băng thông | Tăng theo nội dung thực tế được truy cập | Có thể rất lớn, gồm nhiều nội dung chưa bao giờ được dùng |
| Bản quyền và chính sách upstream | Tuân thủ điều khoản truy cập, rate limit, phân phối | Cần kiểm tra riêng quyền sao chép hàng loạt/redistribution |
| Vai trò trong DR | Cache có thể giảm tác động outage **giới hạn** | Bản sao toàn diện vẫn **không tự đồng nghĩa backup cấu hình/database và DR** |
| Đo sự đầy đủ | Kiểm tra từng tập artifact cần dùng | So manifest/số lượng/digest và xác định phạm vi version/snapshot/architecture |

Ví dụ: upstream có một triệu package, trong khi 30 pipeline của công ty chỉ dùng 850 package/version. Nexus proxy có thể lưu phần lớn **tập 850 mục đã truy cập**, không phải một triệu mục. Ngay cả trong 850 mục đó, metadata, classifier, kiến trúc hoặc layer chưa từng được client hỏi vẫn có thể thiếu. Các số lượng chỉ minh họa, **không phải giới hạn kỹ thuật Nexus**.

### 3.1. Hosted, group và proxy không thay thế nhau

| Loại repository | Ý nghĩa | Cách dùng phù hợp |
| --- | --- | --- |
| **Hosted** | Nexus là nơi tổ chức xuất bản/lưu artifact trực tiếp | `maven-releases`, `npm-hosted`, `docker-hosted` |
| **Proxy** | Nexus truy cập registry bên ngoài và cache khi được hỏi | `maven-central-proxy`, `npmjs-proxy`, `dockerhub-proxy` |
| **Group** | Endpoint đọc hợp nhất nhiều repository cùng format | `maven-public`, `npm-group`, `docker-group` |

Một group có proxy và hosted **không làm proxy thành full mirror**. Nếu một artifact chưa có ở cả hosted lẫn proxy cache, Nexus vẫn có thể phải liên lạc upstream. Group cũng không được coi là nơi sao lưu nội dung của các member.

## 4. TTL: nội dung có trong cache vẫn có thể cần upstream

Các trường cache trong cấu hình **proxy repository** ảnh hưởng tới thời điểm Nexus kiểm tra lại nguồn. Sonatype diễn giải theo **phút**, và thông số phải được xem trong đúng version/format đang dùng.

| Cấu hình | Cơ chế | Giá trị minh họa/giá trị mặc định được tài liệu nêu |
| --- | --- | --- |
| **Maximum Component Age** | Thời gian trước khi Nexus xem xét kiểm tra component đã cache có thay đổi trên remote hay không | Mặc định thường là **1440 phút (24 giờ)** |
| **Maximum Metadata Age** | Thời gian Nexus giữ metadata như danh sách phiên bản, chỉ mục trước khi kiểm tra cập nhật | Theo chính sách; thông số tính theo **phút** |
| **Negative Cache / Not Found Cache TTL** | Thời gian Nexus nhớ kết quả upstream nói “không có artifact” | Mặc định thường là **1440 phút (24 giờ)** |
| **Blocked** | Ngăn proxy gửi request outbound tới remote | Cache cũ có thể vẫn được đọc theo tình trạng/chính sách |
| **Auto Blocking Enabled** | Khi remote không sẵn sàng, Nexus tạm chặn request mới tới remote và định kỳ thử lại | Cache có sẵn vẫn có thể phục vụ; nội dung chưa có không tự xuất hiện |

Lưu ý đặc biệt: theo tài liệu Sonatype, với **component metadata**, Nexus xét giá trị **lớn hơn** giữa Maximum Component Age và Maximum Metadata Age khi quyết định kiểm tra lại. Do đó giảm một tham số đơn lẻ không luôn làm metadata được cập nhật ngay nếu tham số kia vẫn lớn.

### 4.1. Các giá trị 0 và -1 có nghĩa gì?

- Với **Maximum Component Age = 0**, Nexus kiểm tra khả năng thay đổi ở upstream cho mỗi request tương ứng. Cách này tăng lưu lượng và phụ thuộc upstream; **không** có nghĩa nó tự tải toàn bộ kho.
- Với **Maximum Component Age = -1**, tắt việc kiểm tra lại đối với component đã cache theo cơ chế này. Có thể hữu ích khi upstream thật sự bất biến, nhưng dễ giữ nội dung cũ nếu nguồn cho phép redeploy.
- Với **Maximum Metadata Age**, điều chỉnh cần theo hành vi định dạng và hướng dẫn version; không mặc định giá trị `-1` có cùng ý nghĩa ở mọi trường.
- Với **Negative Cache**, đặt TTL quá dài khiến version mới xuất hiện nhưng proxy tiếp tục trả 404 trong khoảng thời gian nhớ lỗi; tắt hoặc giảm quá sâu làm tăng request không cần thiết, dễ bị upstream rate-limit.

**TTL không đồng nghĩa retention.** TTL là thời điểm kiểm tra lại **độ mới**; cleanup/retention là chính sách **xóa nội dung**. Một file có tuổi cache vượt TTL có thể vẫn chiếm dung lượng. Ngược lại, một file vừa bị cleanup sẽ cần tải lại dù metadata cache chưa quá hạn.

### 4.2. Ví dụ negative cache dẫn đến lỗi 404 “đã publish mà chưa thấy”

1. 09:00, client hỏi `com.acme:pricing-core:2.0.0` qua một proxy trỏ tới upstream nội bộ; upstream chưa có, trả 404.
2. Proxy nhớ kết quả “Not Found” theo TTL 24 giờ.
3. 09:10, pipeline publish phiên bản `2.0.0` vào upstream hosted.
4. 09:15, client hỏi lại **qua proxy**, nhưng có thể vẫn nhận 404 từ negative cache, dù truy cập trực tiếp hosted đã thấy artifact.
5. Sau TTL hoặc thao tác **Invalidate Cache** hợp lệ, lần truy vấn sau mới kiểm tra lại upstream và lấy artifact.

Trong lab có thể giảm TTL từ trước để quan sát nhanh. Trên production, không nên giảm mọi negative cache xuống 0 chỉ để “sửa” một package: cần đánh giá tần suất publish, rate limit và hành vi upstream.

## 5. Invalidate Cache không phải tải lại toàn bộ hay xóa cache

Trong Nexus, thao tác **Invalidate Cache** của repository có chức năng hết hạn các giá trị cache age và xóa **negative cache**; trên lần yêu cầu tiếp theo, Nexus sẽ kiểm tra lại remote theo policy. Theo tài liệu Sonatype, thao tác này **không tự re-download mọi component và cũng không xóa toàn bộ dữ liệu component cache**.

| Thao tác | Làm gì? | Không làm gì? |
| --- | --- | --- |
| **Invalidate Cache** | Hết hạn metadata/component cache age, xóa Not Found cache; yêu cầu sau sẽ làm mới khi cần | Không tải trước toàn bộ upstream; không tự xóa binary đã cache |
| **Rebuild Index** | Đồng bộ nội dung repository với **search index** | Không tải toàn bộ artifact từ upstream; không phải khôi phục blob store |
| **Cleanup policy** | Chọn xóa component/asset theo điều kiện | Không bảo đảm cache đã bao phủ toàn bộ upstream |
| **Compact blob store** | Thu hồi một phần dung lượng đã soft delete theo backend/task hỗ trợ | Không tạo mirror hoặc cập nhật nội dung mới từ remote |
| **Content replication** | Với điều kiện bản quyền/kiến trúc, pre-fetch nội dung mới giữa các instance được cấu hình | Không sao chép mọi cấu hình/database hoặc tự tạo DR đầy đủ |

**Thứ tự xử lý lỗi metadata cũ:** xác minh artifact thực sự có trên upstream → kiểm tra proxy URL/negative cache và TTL → dùng Invalidate Cache ở đúng repo nếu có căn cứ → truy vấn lại qua client sạch → đối chiếu log. Không bấm **Rebuild Index** hoặc xóa component chỉ vì một client nhận `404`.

Lưu ý thao tác invalidate trên **group repository** có thể ảnh hưởng các repository thành viên; kiểm tra phạm vi trong tài liệu version và change policy. Nên chỉ thực hiện trên repository liên quan nếu có thể để tránh tạo lưu lượng outbound tăng đột biến.

## 6. Ví dụ Maven: dependency đã cache và dependency chưa từng yêu cầu

Giả sử Nexus có:

```text
maven-public           (group)
  |- maven-releases     (hosted, nội bộ)
  |- maven-central-proxy (proxy -> https://repo.maven.apache.org/maven2/)
```

Maven user/CI dùng `settings.xml` mirror tới `maven-public`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

Nếu Nexus yêu cầu login, thêm `<server><id>nexus-maven-public</id>` và credential **chỉ đọc** vào `<servers>` theo đúng mirror ID; dùng secret manager, không commit token vào mã nguồn.

### 6.1. Warm cache một dependency đã chọn

Trong lab có mạng tới upstream và đã cấu hình Maven/Nexus, dùng local cache **riêng** để ép Maven thực sự gửi request:

```bash
mvn -B -s ./ci-settings.xml \
  -Dmaven.repo.local=/tmp/maven-cache-probe-A \
  dependency:get \
  -Dartifact=org.slf4j:slf4j-api:2.0.16 \
  -Dtransitive=false
```

Kết quả kỳ vọng: Maven tải POM/JAR phù hợp qua Nexus; proxy `maven-central-proxy` có thể lưu những asset đã được yêu cầu. Đối chiếu **Nexus Browse/Repository** và request log hoặc metrics, không chỉ dựa vào build thành công.

Sau đó tạo một local cache khác và lặp lại để quan sát cache hit:

```bash
mvn -B -s ./ci-settings.xml \
  -Dmaven.repo.local=/tmp/maven-cache-probe-B \
  dependency:get \
  -Dartifact=org.slf4j:slf4j-api:2.0.16 \
  -Dtransitive=false
```

Trong trường hợp điều kiện cache cho phép, Nexus trả từ local cache; có thể vẫn phát sinh kiểm tra metadata/remote theo TTL. Lần thứ hai sử dụng **client cache khác** để tránh nhầm cache Maven trên runner với cache Nexus.

### 6.2. Kiểm tra nội dung chưa từng truy cập

Chọn một tọa độ Maven **thực sự tồn tại trên upstream nhưng chưa được tải qua proxy** trong môi trường lab (phải xác nhận trước trong kho nguồn bằng phương pháp phù hợp). Khi **ngắt kết nối upstream chỉ ở lab** hoặc bật `Blocked` cho proxy lab, thử tải tọa độ đó với cache Maven mới. Dù Nexus chứa rất nhiều artifact khác, tọa độ **chưa cache** sẽ không được bảo đảm tải thành công.

Đừng kết luận chỉ dựa vào lỗi bất kỳ: `401/403` có thể là RBAC; `404` có thể do tọa độ sai hoặc negative cache; `5xx` có thể do unavailable upstream/storage. Muốn chứng minh không phải full mirror, trước tiên phải xác nhận artifact thật sự tồn tại ở nguồn, đúng format, cùng version và endpoint.

### 6.3. Dynamic versions và SNAPSHOT càng phụ thuộc metadata

Đối với Maven `1.5.0-SNAPSHOT` hoặc version ranges, client cần metadata mới để biết snapshot build/version khả dụng. Proxy có thể cache POM/JAR cũ nhưng **không biết** snapshot mới nếu metadata chưa được làm mới hoặc upstream đang unavailable. Hãy pin release version khi phát hành production và ghi đầy đủ dependency manifest/lockfile; đừng dùng `LATEST`, version range rộng hoặc SNAPSHOT động rồi coi proxy cache là bảo đảm build tái lập.

## 7. npm: metadata, tarball và lockfile là ba điểm cần kiểm tra

Nexus npm proxy không nhất thiết có “mọi version của một package” chỉ vì một client đã chạy `npm view <package>`. Package metadata có thể được tải/cached, trong khi tarball của từng version chỉ được yêu cầu khi cài/đóng gói đúng phiên bản.

Ví dụ:

```bash
# Cần có npm group: npm-hosted + npmjs-proxy.
npm view lodash version \
  --registry=https://nexus.example.internal/repository/npm-group/

# Tải tarball phiên bản xác định qua Nexus.
npm pack lodash@4.17.21 \
  --registry=https://nexus.example.internal/repository/npm-group/ \
  --pack-destination /tmp
```

`npm view` thường kiểm tra metadata. `npm pack` tải tarball và nhờ đó có thể warm asset cần thiết, nhưng chỉ cho đúng gói/version được chỉ định. Nếu nhiều package transitives chưa từng được cài, `npm pack` một gói **không có nghĩa** đã tải đủ graph dependency để `npm ci` offline.

### Những điểm dễ sai

1. `package-lock.json` có trường `resolved` và `integrity`; URL `resolved` có thể trỏ registry cũ. Chỉ đổi `--registry` không luôn bảo đảm mọi tarball đều đến Nexus. Rà lockfile và client configuration.
2. npm metadata có thể được cache với TTL riêng; vừa publish một version mới vào upstream nhưng proxy chưa phản ánh có thể liên quan metadata/negative cache.
3. Một npm build thành công nhờ **npm client cache** không chứng minh Nexus đã cache tarball.
4. Phân biệt `npm-hosted` là nơi tổ chức publish package nội bộ và `npmjs-proxy` cache npm registry công cộng; `npm-group` chỉ hợp nhất truy vấn.
5. Nếu kho yêu cầu xác thực, cấp credential đúng endpoint của group/proxy; không in auth token từ `.npmrc` ra log.

**Kiểm tra offline có ý nghĩa:** tạo runner sạch, warm toàn bộ dependency tree từ một `package-lock.json` cố định qua Nexus, thử cài lại trên máy sạch khi chỉ **upstream** bị ngắt. Nếu pipeline vẫn cần một package/tarball chưa warm, thất bại là đúng giới hạn của cache, không phải hành vi bất thường.

## 8. Docker: cache một tag không có nghĩa đã mirror mọi image

Nexus Docker proxy có thể cache manifest và layer được truy cập qua Docker Registry API. Một tag như `busybox:1.36` có thể trỏ manifest list/image index và nhiều manifest/layer theo kiến trúc. Việc một node `amd64` pull thành công **không bảo đảm** đầy đủ các layer phục vụ `arm64` hoặc mọi tag/version khác.

```mermaid
flowchart TD
    CL["docker pull theo tag"] --> DP["Nexus Docker proxy"]
    DP --> IM["Manifest / image index"]
    IM --> AR["Manifest cho từng architecture"]
    AR --> L["Layer blobs được yêu cầu"]
    L --> C["Chỉ những bytes liên quan được cache"]
```

Đối với Nexus 3.83+ có **path-based routing** được cấu hình và chứng chỉ hợp lệ, ví dụ image reference có thể là:

```bash
docker login nexus.example.internal
docker pull nexus.example.internal/dockerhub-proxy/library/busybox:1.36

# Kiểm tra digest của image đã pull.
docker image inspect \
  nexus.example.internal/dockerhub-proxy/library/busybox:1.36 \
  --format '{{json .RepoDigests}}'
```

Ví dụ này **không tự hoạt động chỉ vì tạo Docker proxy**: cần cấu hình routing/TLS và mapping Docker Hub phù hợp. Ở mô hình connector port/subdomain, tên image có cú pháp khác. Không dùng path chuẩn Maven/npm `/repository/dockerhub-proxy/` làm Docker registry URL nếu chưa có cơ chế rewrite/routing phù hợp.

### Tag, digest và cache

| Đối tượng | Tính chất | Rủi ro khi chỉ dựa vào proxy |
| --- | --- | --- |
| Tag `busybox:1.36` | Tên tham chiếu có thể bị upstream cập nhật tùy policy | Tag cùng tên có thể trỏ digest khác theo thời gian |
| Manifest/image index digest | Định danh nội dung manifest/index bằng hash | Nếu chưa cache manifest/architecture cần dùng, offline pull có thể lỗi |
| Layer digest | Định danh một blob layer | Nexus chỉ lưu các layer thực sự được yêu cầu/tải |
| Multi-platform image | Tập manifest/layer theo kiến trúc | Warm `amd64` không đồng nghĩa warm `arm64` |

Với production, ghi digest đã được phê duyệt và ưu tiên deploy bằng `image@sha256:<digest>` khi policy cho phép. Khi test cache, kiểm tra các architecture cần dùng, không chỉ một tag ở một máy phát triển. Dọn artifact/image phải lưu ý các manifest/layer còn được runtime tham chiếu bằng digest.

## 9. Điều gì xảy ra nếu kho nguồn bị mất kết nối?

Đây là bài toán quan trọng nhất để phân biệt **cache** với **đồng bộ đầy đủ**.

| Tình huống | Proxy cache thông thường có thể làm gì? | Điều không được cam kết |
| --- | --- | --- |
| Upstream sẵn sàng; artifact chưa cache | Lấy từ remote, cache và trả cho client | Không bảo đảm độ trễ thấp như cache hit |
| Upstream sẵn sàng; artifact cache còn hợp lệ | Trả từ cache theo policy | Không bảo đảm đã cache toàn bộ dependency tree |
| Upstream down; artifact đã cache | Trong các điều kiện Nexus cho phép, vẫn có thể phục vụ bytes cache (đặc biệt khi auto-block/blocked) | Metadata hoặc yêu cầu kiểm tra mới không phải lúc nào cũng thành công |
| Upstream down; artifact chưa cache | Không thể lấy bytes từ remote | Không thể biến dữ liệu chưa tồn tại thành artifact |
| Upstream down; client cần snapshot/version mới | Có thể dùng bản đã cache nếu metadata/URL và policy cho phép | Không thể biết/tải các bản chưa từng nhận từ remote |
| Proxy vừa chạy cleanup hoặc restore thiếu dữ liệu | Có thể phải fetch lại | Không bảo đảm offline dù trước đây đã từng tải |
| Nexus/DB/blob store của chính công ty down | Client có thể còn local Maven/npm/Docker cache | Proxy không thể phục vụ nếu instance/endpoint bản thân không sẵn sàng |

**Auto Blocking Enabled** trong Nexus cho phép tạm ngừng gọi upstream khi remote không sẵn sàng; Sonatype mô tả rằng nội dung đã cache vẫn được phục vụ. Đây là tối ưu chống gọi lặp vào nguồn lỗi, **không phải công cụ biến proxy thành full replica**. Tính sẵn sàng của binary còn tùy state thực tế, backend storage, metadata và yêu cầu của client. Phải kiểm chứng bằng bài test outage trong lab với artifact cụ thể.

Nếu mục tiêu là “toàn bộ bộ dependency cần thiết cho 15 dịch vụ vẫn build được trong outage”, hãy phát biểu như vậy và kiểm thử **đúng danh sách dependency, plugin, runtime architecture và lockfiles**, thay vì nói “Maven Central được mirror đầy đủ”.

## 10. Content replication: chủ động làm ấm cache, vẫn khác full mirror và DR

Sonatype có tính năng **Content Replication** cho các Nexus Repository entitlement được cấp phép. Nó có thể yêu cầu **target proxy repository** chủ động tải nội dung **mới được publish** vào **source hosted repository** ở một Nexus instance khác, thay vì chờ client lần đầu yêu cầu. Thiết kế giúp phân phối artifact giữa các vùng địa lý có độ trễ thấp hơn.

Các điều kiện quan trọng Sonatype nêu:

- **Nguồn là hosted**, **đích là proxy**, đều ở các instance Nexus có license/phạm vi tính năng hỗ trợ.
- Hai instance cần chạy **cùng version Nexus Repository** và dùng **PostgreSQL**, theo hướng dẫn replication.
- Cần mạng đủ tốt, role/credential và hỗ trợ format, không chỉ bật một checkbox ở mọi proxy.
- Tính năng có thể giới hạn một phần nội dung bằng **Asset Name Matcher** và quản lý lịch tác vụ pre-fetch.
- **Nội dung đã tồn tại trước khi bật replication không tự được tải toàn bộ**, trừ khi có yêu cầu proxy thông thường.
- **Không thay thế disaster recovery:** replication chuyển nội dung phù hợp, không đồng bộ đầy đủ cấu hình và metadata nội bộ của Nexus; cần backup/restore hoặc kiến trúc DR riêng.

```mermaid
flowchart LR
    CI["CI publish release"] --> SH["Nexus A: hosted (source)"]
    SH --> RT["Replication task: liệt kê asset mới"]
    RT --> TP["Nexus B: proxy target"]
    TP --> C["Team ở vùng B"]
    C --> TP
```

**Phân biệt ba điều thường bị nhập làm một:**

1. **Nexus proxy thông thường:** client hỏi trước → target tải sau (lazy/on-demand).
2. **Content Replication:** source có nội dung mới → target pre-fetch theo task/điều kiện; không tự bảo đảm tất cả lịch sử hay đồng bộ cấu hình.
3. **Full mirror/DR:** phải có **định nghĩa phạm vi**, đồng bộ và đối chiếu dữ liệu, phương án phục hồi database/configuration/secrets, kiểm tra RPO/RTO, quyền truy cập và tính hợp pháp của dữ liệu.

Ngay cả Content Replication cũng cần dung lượng ở target, giám sát task và cleanup riêng; xóa ở source không nhất thiết được truyền như một thao tác xóa tương ứng ở proxy target. Không dùng Content Replication để khẳng định “có bản sao nguyên trạng” của nguồn.

## 11. Nếu cần chủ động bảo đảm dependency sẵn có, làm thế nào?

Nhiều tổ chức thực ra **không cần full mirror** của Maven Central/npmjs/Docker Hub; họ cần **tập artifact đã được phê duyệt và dùng trong build** luôn sẵn sàng. Thiết kế thực tế nên xuất phát từ manifest và SLO:

### 11.1. Quy trình cache warming theo tập phụ thuộc đã kiểm soát

1. **Xác định phạm vi:** lấy danh sách dịch vụ và version release, `pom.xml`/`settings.xml`, Gradle lockfiles, `package-lock.json` và Docker image digest cần cho deploy. Tính cả Maven plugins, build-time tools, npm transitive tarballs và các image architecture.
2. **Pin inputs:** dùng version cố định/checksum/digest và lưu build manifest. Tránh dynamic dependencies khiến lần warm hôm nay không bảo đảm build ngày mai.
3. **Đi qua Nexus:** tạo runner/container sạch, dùng **đúng endpoint group/proxy**, chạy build/download đầy đủ để cache server nhận các asset.
4. **Quan sát:** đo yêu cầu upstream và asset cache, ghi tình trạng warm từng module/image; đối chiếu checksum/digest với build record.
5. **Test không có upstream:** trong lab, ngắt kết nối **chỉ upstream**, giữ Nexus và blob store hoạt động, chạy lại từ client cache mới với cùng inputs. Bài kiểm thử thất bại ở artifact nào thì bổ sung phạm vi/cơ chế phù hợp.
6. **Vận hành định kỳ:** chạy warm sau khi đổi lockfile, phát hành mới hoặc thêm platform; giám sát cleanup để không vô tình loại bỏ những artifact cần offline.

**Cache warming có phạm vi hẹp** giúp sẵn sàng cho những pipeline đã định nghĩa, nhưng **không phải bản sao đầy đủ upstream**. Muốn cam kết mirror toàn kho, còn cần phương pháp bulk sync/replication chính thức, quyền hợp pháp, xác minh completeness và vận hành cập nhật thường xuyên.

### 11.2. Ước lượng kinh tế lưu trữ

Giả sử upstream có 5 TB dữ liệu nhưng công ty chỉ sử dụng 60 GB trong các bản release đang triển khai. Tạo full mirror có thể tốn nhiều không gian lưu trữ/băng thông hơn hẳn cache warm theo demand. Tuy nhiên 60 GB đó vẫn cần cộng metadata, Docker architecture/layer, checksum, bản rollback và mức tăng trưởng.

Hai số 5 TB và 60 GB ở đây **hoàn toàn là giả định minh họa**, không phải số liệu chính thức của một registry. Quyết định dựa trên inventory và kiểm tra dung lượng thực tế, không đánh giá bằng một số duy nhất.

## 12. Bảo mật và tính toàn vẹn không tự xuất hiện vì đã cache

Proxy giúp tập trung traffic, nhưng không tự bảo đảm các dependency upstream là an toàn, được cấp phép hoặc bất biến.

- **Nguồn có thể bị thay đổi:** nếu upstream cho phép ghi đè một tag/package và policy refresh, bytes nhận sau đó có thể khác. Pin digest/checksum và giữ release manifest nếu tính nguyên vẹn quan trọng.
- **Metadata thay đổi:** version lists, npm dist-tags hoặc Docker tags có thể cập nhật; TTL làm chậm việc nhìn thấy thay đổi, không bảo đảm thay đổi đó an toàn.
- **Dependency confusion:** nếu group chứa cả hosted nội bộ và proxy public, cần quy tắc namespace/scope/group ordering/role phù hợp để tránh lấy nhầm package cùng tên từ nguồn không tin cậy.
- **Malicious package:** cache có thể lưu cả package độc hại nếu được tải từ upstream. Phân tích lỗ hổng, chính sách license, quarantine và Repository Firewall (khi có edition/entitlement/tích hợp tương ứng) phải được thiết kế riêng.
- **TLS và upstream authentication:** cấu hình đúng truststore, token outbound và đường network; không bỏ kiểm tra SSL để chữa lỗi proxy `PKIX`.
- **Quyền:** consumer thường chỉ cần read qua group; CI publisher ghi vào hosted. Không cấp quyền quản trị proxy/blob hoặc dùng credential outbound của Nexus làm token download trên client.
- **Chính sách nguồn:** không tự bulk mirror một registry công cộng hoặc dữ liệu vendor nếu điều khoản dùng, rate limit và quyền phân phối không cho phép.

**Đừng nhầm cache với backup:** cần sao lưu nhất quán database và blob stores, kiểm tra restore, vì Nexus có thể chứa cả hosted nội bộ không thể lấy lại từ upstream. High availability và content replication cũng không thay thế bản backup được kiểm thử.

## 13. Quan sát và vận hành proxy cache

Để biết cache có đang hữu ích và có đáp ứng giới hạn nghiệp vụ hay không, theo dõi:

| Nhóm metric | Ý nghĩa vận hành | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Cache hit/miss theo endpoint và format | Tỷ lệ yêu cầu có thể phục vụ không cần tải mới | Miss tăng đột biến sau cleanup, đổi client URL hoặc khởi tạo node mới |
| Outbound request và băng thông | Sự phụ thuộc upstream | Spike sau invalidate cache; bị rate limit `429` |
| Latency client/build | Ảnh hưởng của network và cache | Build chậm với artifact mới hoặc metadata refresh |
| `404`/Negative Cache | Artifact chưa tồn tại hoặc 404 đang được nhớ | Version vừa publish nhưng proxy còn trả Not Found |
| `502/503/504`/Auto Block | Upstream, gateway hoặc Nexus không sẵn sàng | Remote Unavailable, retry liên tục, outage |
| Disk/blob store usage | Dung lượng binary và metadata cache | Tăng nhanh, soft quota warning hoặc gần hết filesystem |
| Cleanup/compact task | Vòng đời artifact và thu hồi dung lượng | Cached release quan trọng bị dọn, disk không giảm sau soft delete |
| Build reproducibility | Mức độ sẵn sàng thực tế của tập dependency | Build không vượt qua bài test upstream-offline |

Sonatype cung cấp thông tin metrics ở `/service/metrics/data` và request logs, nhưng cách tính tỷ lệ hit/miss có thể cần suy ra từ traffic incoming/outgoing và endpoint cụ thể. Không tự công bố tỷ lệ 100% cache hit chỉ từ số lượng component có trong UI.

### 13.1. Checklist giám sát cho production

- Xác nhận remote URL, trạng thái `Online/Auto Blocked/Blocked` và cách mạng kết nối upstream.
- Cảnh báo khi upstream error tăng, negative cache bất thường, cache miss tăng, dung lượng thấp và cleanup thất bại.
- Ghi thời điểm/tham số thay đổi `Maximum Component Age`, `Maximum Metadata Age` và `Not Found Cache TTL`.
- Khi cần invalidate, ghi rõ **repo nào, vì sao, thời điểm nào**, và kiểm tra áp lực upstream sau đó.
- Bảo vệ các binary/metadata thực sự cần rollback, lưu release manifest và thiết kế backup/restore có kiểm chứng.

## 14. Bảng xử lý sự cố điển hình

| Triệu chứng | Nguyên nhân khả dĩ | Hướng điều tra an toàn |
| --- | --- | --- |
| Vừa tạo proxy nhưng nhiều dependency tải chậm | Cache lạnh; mỗi yêu cầu đầu cần upstream | Warm tập cần dùng bằng runner sạch, đo outbound/latency |
| Upstream down, một dependency vẫn tải được nhưng dependency khác lỗi | Một mục đã cache, mục còn lại chưa có hoặc cần metadata mới | Xem Browse/log cho từng artifact và trạng thái proxy; không coi cache là full mirror |
| Version vừa publish upstream nhưng Nexus trả `404` | Negative cache đang nhớ Not Found; metadata chưa refresh | Xác minh upstream có version, kiểm tra TTL, invalidate đúng proxy nếu cần |
| Client liên tục nhận version cũ | TTL metadata/component quá dài hoặc tag mutable | So upstream, kiểm tra Maximum Metadata/Component Age và content digest |
| Search không hiện artifact dù tải được | Search index chưa cập nhật hoặc endpoint khác | Xem Browse/direct download, đừng nhầm Rebuild Index với fetch |
| `401` hoặc `403` khi tải | Client không có quyền read group hoặc proxy outbound credential sai | Phân biệt client→Nexus và Nexus→upstream, kiểm tra realm/role/secret |
| `5xx` hoặc timeout khi cache miss | Upstream unavailable, gateway/TLS/proxy hoặc blob store lỗi | Kiểm tra trạng thái auto-block, logs, upstream health và dung lượng |
| Proxy Docker có tag nhưng không pull trên một architecture | Chưa cache manifest/layer đúng platform hoặc routing sai | Kiểm tra digest/index/architecture và Docker routing |
| `npm ci` vẫn truy cập registry trực tiếp | Lockfile `resolved` trỏ upstream hoặc registry config không nhất quán | Rà lockfile/.npmrc, trace request từ runner và npm group |
| Sau cleanup, build offline thất bại | Cached asset đã bị dọn | Đánh giá cleanup policy, warm lại đúng version và cập nhật runbook |
| Invalidate Cache không làm disk giảm | Invalidate không xóa binary cache | Dùng cleanup/compact đúng quy trình nếu thật sự cần thu hồi |
| Vừa bật Content Replication nhưng thiếu lịch sử | Replication chủ yếu xử lý asset mới | Warm/prefetch lịch sử theo phương án có kiểm soát, không gọi là full sync |

**Thứ tự điều tra:** client cache/settings → group membership/privileges → proxy cache state/TTL → upstream URL/auth/network → blob store/cleanup → manifest/checksum. Không xóa cache hàng loạt, không vô hiệu hóa TLS và không cho phép anonymous read toàn bộ repository chỉ để “làm test chạy”.

## 15. Bài thực hành: chứng minh proxy cache không phải bản sao đầy đủ

**Môi trường lab:** Nexus Repository 3 đang hoạt động, một Maven proxy tới Maven Central và group chứa proxy, quyền quản trị lab, một runner có Maven, hai thư mục Maven cache khác nhau. Để kiểm thử **negative cache có tính quyết định**, có thể dùng một Nexus upstream *riêng trong lab* với hosted Maven mà bạn kiểm soát; không cần đụng vào các repository production.

### Thử nghiệm A — Cold cache và warm cache

1. Tạo proxy `maven-central-proxy-lab` và group `maven-public-lab` nếu chưa có; xác nhận Remote Storage URL và blob store.
2. Tạo `ci-settings.xml` mirror đến `maven-public-lab` và cấp quyền đọc nếu cần.
3. Dùng một tọa độ tồn tại trên Maven Central mà proxy **chưa cache**, chạy `mvn dependency:get` với local Maven cache A mới; ghi log và thời gian.
4. Chạy lại cùng tọa độ với local cache B mới; xem Nexus Browse, request log/metrics, outbound request. Kết quả mong đợi: server cache có thể phục vụ nội dung đã từng tải; nếu TTL yêu cầu kiểm tra lại, vẫn có thể có request điều kiện tới upstream.
5. Trong **lab**, chặn outbound chỉ từ proxy tới upstream (hoặc dùng `Blocked` trên repo lab), rồi thử tọa độ đã warm với local cache C mới.
6. Chọn tọa độ khác **tồn tại ở upstream nhưng chưa warm** và thử với local cache D mới khi upstream còn bị chặn. Không có lý do để kỳ vọng mục chưa cache có thể tải thành công.
7. Khôi phục upstream, xác minh một lần nữa. **Không dùng kết quả 401/403/404 do tọa độ sai** làm bằng chứng cache miss.

### Thử nghiệm B — Negative cache có TTL

1. Trên **upstream hosted Maven riêng của lab**, chọn GAV chưa tồn tại, ví dụ `com.acme.lab:cache-probe:0.1.0`.
2. Cho proxy lab trỏ upstream hosted đó; request GAV từ client, ghi nhận 404 và thời điểm. Kiểm tra negative cache bật và TTL (tạm đặt ngắn cho lab).
3. Publish chính GAV này vào upstream hosted bằng tài khoản publisher của lab.
4. Xác minh URL trực tiếp upstream trả artifact. Sau đó truy vấn lại qua proxy; nó **có thể tiếp tục trả 404** cho tới khi TTL hết hoặc cache được invalidate.
5. Dùng **Invalidate Cache đúng proxy lab** rồi truy vấn lại; xác minh artifact và checksum.
6. Ghi kết luận: “404 cache có thể cản việc nhìn thấy bản mới; invalidate không đồng nghĩa full mirror”.

### Thử nghiệm C — Đánh giá tính đầy đủ của một release

1. Lấy manifest dependency cố định của một ứng dụng Java, npm package lock và Docker image digests cần cho deploy trong lab.
2. Chạy build/pull qua Nexus với **client caches mới**, ghi những module và asset thực sự đi qua proxy.
3. Ngắt upstream chỉ ở lab, giữ Nexus hoạt động. Dùng các runner/node sạch để build/download lại đúng tập đầu vào.
4. Với Docker multi-arch, thử những architecture được yêu cầu; với Maven kiểm tra cả plugin; với npm kiểm tra toàn bộ transitive tarballs.
5. Ghi artifact nào không đủ và nguyên nhân, rồi lập kế hoạch cache warming hoặc lưu trong hosted có kiểm soát nếu nghiệp vụ/giấy phép cho phép.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| `PRX-01` | Giải thích đúng hosted/proxy/group/full mirror | Sơ đồ và bảng so sánh |
| `PRX-02` | Xác minh cold vs warm server cache | Hai client caches mới và Nexus log/metrics |
| `PRX-03` | Chứng minh artifact chưa warm không được bảo đảm offline | Kết quả lab chặn upstream, tọa độ đã kiểm chứng |
| `PRX-04` | Đọc đúng TTL, negative cache, auto-block | Screenshot/cấu hình lab và dòng thời gian |
| `PRX-05` | Invalidate Cache được dùng đúng mục đích | 404 trước/sau và truy vấn lại upstream; không xóa binary |
| `PRX-06` | Nhận biết hạn chế Maven/npm/Docker | Dependency/plugin, tarball/lockfile, manifest/layers |
| `PRX-07` | Nêu đúng giới hạn content replication và DR | Báo cáo phạm vi source/target, dữ liệu không được chép |
| `PRX-08` | Có kế hoạch lưu giữ/backup và theo dõi | Manifest, alert, cleanup policy và kết quả test offline |

### Câu hỏi tự kiểm tra

1. Tại sao tạo `maven-central-proxy` chưa làm công ty có một bản sao đầy đủ của Maven Central?
2. Vì sao build Maven thành công với `~/.m2/repository` cũ không chứng minh Nexus cache đã warm?
3. `Maximum Component Age`, `Maximum Metadata Age` và `Not Found Cache TTL` tác động khác nhau như thế nào?
4. Một GAV vừa được publish lên hosted upstream, vì sao proxy vẫn có thể trả 404?
5. `Invalidate Cache` có xóa mọi binary cache hoặc tải lại toàn bộ upstream không?
6. Tại sao Docker image đã pull trên `amd64` chưa bảo đảm pull offline trên `arm64`?
7. Content Replication của Sonatype khác proxy on-demand ở điểm nào, và tại sao vẫn chưa phải DR?
8. Nếu công ty chỉ cần 120 artifact để build 10 dịch vụ offline, cần kiểm chứng gì thay vì cố mirror toàn bộ registry công cộng?

**Tiêu chí hoàn thành:** người học có thể diễn giải giới hạn của proxy cache bằng bằng chứng lab, xác định chính xác tập artifact sẵn có khi upstream outage, và đề xuất cơ chế warm/cache/replication/backup phù hợp với mục tiêu vận hành.

## 16. Tài liệu tham khảo chính thức

- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): định nghĩa proxy, hosted, group và hành vi cache on-demand.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Maximum Component Age, Maximum Metadata Age, negative cache TTL, auto-blocking và remote configuration.
- [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache, Rebuild Index và phạm vi tác động lên group/member.
- [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html): trạng thái remote proxy và quyền quản trị.
- [Sonatype — Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): cache warming, proxy node cloning, request metrics và kiến trúc proxy.
- [Sonatype — Content Replication](https://help.sonatype.com/en/content-replication.html) và [Content Replication Pattern](https://help.sonatype.com/en/content-replication-pattern.html): pre-fetch nội dung mới, prerequisites, giới hạn history và DR.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html), [Blob Stores](https://help.sonatype.com/en/blob-stores.html), [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): retention, compact và bảo vệ dữ liệu.
- [Apache Maven — Using Mirrors](https://maven.apache.org/guides/mini/guide-mirror-settings.html): Maven mirror là lựa chọn endpoint, không phải cơ chế sao chép toàn bộ kho nguồn.
