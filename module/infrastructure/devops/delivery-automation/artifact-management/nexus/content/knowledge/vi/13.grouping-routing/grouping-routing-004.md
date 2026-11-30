# Thiết kế group dùng chung mà vẫn kiểm soát nguồn nội bộ trong Sonatype Nexus Repository

## 1. Bài toán: một URL thuận tiện không được làm mất kiểm soát nguồn artifact

Sonatype Nexus Repository giúp tập trung lưu trữ, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Một tổ chức thường có **hosted repository** lưu gói tự phát hành, **proxy repository** cache gói từ Maven Central hay registry bên ngoài, và **group repository** gom nhiều kho thành một endpoint mà Maven, npm, Docker hoặc các pipeline CI/CD có thể dùng.

Ví dụ ứng dụng Maven cần đồng thời:

- Thư viện nội bộ: `com.acme.platform:customer-sdk:2.3.0` từ `maven-releases`.
- Thư viện ngoài: `org.apache.commons:commons-lang3:3.14.0` từ Maven Central qua `maven-central-proxy`.
- Đôi khi cần snapshot nội bộ: `com.acme.platform:customer-sdk:2.4.0-SNAPSHOT` từ `maven-snapshots`.

Một group `maven-public` giúp client đọc qua một URL, nhưng cũng tạo rủi ro: nếu package nội bộ vắng mặt hoặc cùng tọa độ xuất hiện ở nhiều member, client có thể nhận **artifact khác nguồn dự kiến**. Trong trường hợp upstream công khai chứa một package trùng namespace nội bộ, đây có thể trở thành vấn đề **dependency confusion** hoặc tính toàn vẹn chuỗi cung ứng.

Mục tiêu của bài trong chương **Group và định tuyến**:

1. Phân biệt group aggregation, thứ tự member và cơ chế kiểm soát nguồn.
2. Thiết kế **group dùng chung** cho developer/CI nhưng tách luồng release, snapshot và publish.
3. Bảo vệ namespace artifact nội bộ khi một proxy có thể truy xuất kho công khai.
4. Hiểu vai trò khác nhau của **routing rule**, **content selector**, **RBAC** và **policy của repository**.
5. Xác minh group bằng phép thử nội dung và nguồn thực, không chỉ bằng HTTP 200.
6. Áp dụng tư duy tương tự cho npm và Docker/OCI mà không nhầm các giao thức.
7. Xây checklist vận hành, giám sát, xử lý sự cố và thay đổi cấu hình an toàn.

> **Phạm vi:** Các ví dụ minh họa Sonatype Nexus Repository 3, chủ yếu **Maven 2**. Các URL `nexus.example.org`, `com.acme` và repository là giả định. Tên trường UI, cú pháp/khả năng routing rule, content selector, hành vi resolve và đặc điểm group có thể khác theo phiên bản, edition hoặc format. Cần đối chiếu bản Nexus thực tế và thử trong sandbox trước khi đưa vào production.

## 2. Hiểu đúng hosted, proxy, group và đường đi của một request

### 2.1. Ba loại repository và trách nhiệm riêng

| Kiểu | Nhận artifact từ đâu? | Dùng làm gì? | Ví dụ |
| --- | --- | --- | --- |
| **Hosted** | Pipeline hoặc publisher có quyền ghi vào Nexus | Lưu gói nội bộ, release và snapshot | `maven-releases`, `maven-snapshots` |
| **Proxy** | Upstream như Maven Central hoặc vendor | Truy xuất theo yêu cầu và cache artifact/metadata | `maven-central-proxy`, `vendor-maven-proxy` |
| **Group** | Tập hợp các hosted/proxy repository thành viên | Một endpoint đọc cho client | `maven-public`, `maven-development` |

```mermaid
flowchart LR
    M["Maven / CI client"] --> G["maven-public (group)"]
    G --> H["maven-releases (hosted)"]
    G --> P["maven-central-proxy (proxy)"]
    P --> U["Maven Central"]
    H --> B[("Nexus blob store")]
    P --> B
    A["CI release publisher"] --> H
```

Sơ đồ giả định hai member dùng chung blob store; trên thực tế mỗi repository có thể dùng một blob store khác. **Group không phải kho vật lý thứ tư chứa bản sao độc lập của mọi asset** và thông thường không phải đích cho Maven `deploy`. Group cung cấp một endpoint tổng hợp; nội dung được quản lý ở các member.

### 2.2. Group là lớp điều phối, không phải bằng chứng xuất xứ

Một request như:

```text
GET https://nexus.example.org/repository/maven-public/com/acme/platform/customer-sdk/2.3.0/customer-sdk-2.3.0.pom
```

cho biết client đã gọi group `maven-public`, **chưa xác nhận** POM được lấy từ hosted nội bộ. Để kết luận về nguồn, phải xét group members, thứ tự lựa chọn, quyền, metadata, proxy cache và bằng chứng server/asset thực.

Một group có thể trả artifact từ hosted, proxy hoặc các member khác theo hành vi resolve của **format và Nexus version**. Với Maven, thứ tự member là yếu tố cần kiểm tra khi nhiều nguồn có cùng path, nhưng không nên mặc định mọi metadata/response đều được chọn đơn giản bằng quy tắc “member đầu tiên luôn thắng” trong mọi tình huống.

## 3. Thứ tự member: cần thiết nhưng không đủ để bảo vệ nội bộ

### 3.1. Ví dụ thứ tự được cân nhắc

Một group đọc dành cho developer:

```text
maven-development (maven2 group)
  1. maven-releases       (hosted nội bộ)
  2. maven-snapshots      (hosted nội bộ)
  3. vendor-maven-proxy   (proxy được phê duyệt)
  4. maven-central-proxy  (proxy công khai)
```

Lý do thường đặt hosted nội bộ lên trước proxy là **ưu tiên nguồn tổ chức quản lý** khi có cùng path. Tuy nhiên, cấu hình này **chỉ là lớp ưu tiên**, không ngăn proxy tìm kiếm một package trùng tên khi hosted không có asset đó.

Ví dụ:

1. Pipeline nội bộ dự định phát hành `com.acme.platform:billing-api:1.8.0` nhưng chưa publish.
2. Một package có cùng tọa độ/path vô tình hoặc có chủ đích xuất hiện ở một upstream mà proxy truy cập.
3. Maven yêu cầu tọa độ qua group.
4. Nếu không có quy tắc chặn namespace hoặc kiểm soát nguồn thích hợp, **fallback sang proxy** có thể trả artifact không phải do tổ chức phát hành.

Đó là lý do cần thiết kế **fail-closed cho namespace nội bộ**: thiếu artifact trong hosted thì request phải thất bại theo chính sách, **không tự động lấy một bản trùng tọa độ từ nguồn công khai**.

### 3.2. Metadata cũng có thể tạo nhầm lẫn

Với Maven, client có thể tải:

- POM/JAR cụ thể, xác định bằng path.
- `maven-metadata.xml` ở cấp artifact hoặc snapshot.
- Parent POM, plugin và dependency bắc cầu.

Khi nhiều member có dữ liệu liên quan cùng groupId/artifactId, metadata và cách resolve của group có thể ảnh hưởng version Maven chọn. Không chỉ kiểm tra JAR; cần kiểm tra POM, metadata và các asset liên quan. Nếu tổ chức dùng **version ranges** hoặc `LATEST/RELEASE` trong môi trường Maven cũ, rủi ro chọn một version không chủ đích có thể tăng; ưu tiên pin version được phê duyệt.

### 3.3. Nhóm tiêu chí chọn thứ tự member

| Tiêu chí | Câu hỏi kiểm soát |
| --- | --- |
| Nguồn nội bộ | Hosted nào là nguồn chính thức cho groupId do tổ chức sở hữu? |
| Release/snapshot | Consumer này có được đọc snapshot động không? |
| Vendor | Có cần ưu tiên vendor repository riêng trước Central không? |
| Trùng tọa độ | Nếu hai member cùng chứa GAV, có chính sách phát hiện và xử lý không? |
| Proxy cache | Có cache nội dung cũ khiến kết quả khác upstream không? |
| Quyền đọc | User/CI có quyền truy cập endpoint group và nội dung được phép không? |
| Sẵn sàng | Member offline hoặc upstream lỗi có thể ảnh hưởng kết quả ra sao? |

**Không dùng thứ tự member như biện pháp bảo mật duy nhất**. Kết hợp routing rule, phân quyền, policy publishing và kiểm tra nguồn.

## 4. Thiết kế group dùng chung theo đối tượng sử dụng

Một group cho tất cả mọi người thường dễ khởi đầu nhưng khó bảo đảm chính sách khi dự án đã có release, snapshot, gói vendor hạn chế và môi trường production.

### 4.1. Tách ít nhất hai nhóm người dùng

| Người dùng/luồng | Group đề xuất | Thành viên minh họa | Quy tắc |
| --- | --- | --- | --- |
| Developer và CI phát triển | `maven-development` | Release hosted, snapshot hosted, vendor proxy, Central proxy | Có snapshot khi được phép, khóa nguồn nội bộ |
| CI release/production | `maven-approved` | Release hosted + các proxy/source đã phê duyệt | Không nhận snapshot động ngoài quy trình |
| Dự án được phép dùng SDK vendor | `maven-vendor-approved` | Release hosted + proxy vendor giới hạn + Central nếu cần | Chỉ nhóm có quyền/license thích hợp |
| Pipeline publisher | **Không dùng group làm đích deploy** | `maven-releases` hoặc `maven-snapshots` hosted | Tài khoản publish riêng, phiên bản/policy rõ |

Ví dụ sơ đồ:

```mermaid
flowchart TD
    DEV["Developer / CI build"] --> DG["maven-development"]
    PROD["Production / release consumer"] --> AG["maven-approved"]
    DG --> HR["maven-releases hosted"]
    DG --> HS["maven-snapshots hosted"]
    DG --> CP["maven-central-proxy"]
    AG --> HR
    AG --> CP
    CP --> MC["Maven Central"]
    PUBLISH["CI publish"] -->|Release| HR
    PUBLISH -->|Snapshot| HS
```

**Tên group và số lượng group chỉ mang tính thiết kế**. Có thể có ít hoặc nhiều group hơn tùy tổ chức. Quan trọng là mỗi endpoint có mục đích, tập member, chính sách quyền và phạm vi nguồn rõ ràng.

### 4.2. Vì sao group production nên tránh snapshot tùy tiện?

Maven dependency `com.acme:payment-sdk:2.4.0-SNAPSHOT` có thể trỏ tới các bản timestamped mới theo metadata. Một deployment cần rollback chính xác thường phải tham chiếu **release bất biến** hoặc artifact đã được kiểm chứng và giữ lại theo chính sách. Nếu production đọc snapshot mới nhất từ group chung, cùng một tọa độ có thể tạo byte khác theo thời điểm build.

Giữ group release-only cho đường production giúp hạn chế lỗi vô tình; tuy nhiên vẫn cần kiểm soát tag/version, Maven effective settings, dependency lock/checksum và quyền truy cập.

### 4.3. Đặt tên để thấy mục đích

Nên dùng tên và mô tả nhất quán như:

```text
maven-releases          Hosted - release nội bộ, không redeploy
maven-snapshots         Hosted - snapshot nội bộ
maven-central-proxy     Proxy - Maven Central, có routing rule
vendor-maven-proxy      Proxy - upstream vendor được phê duyệt
maven-development       Group - dev/CI, có snapshots
maven-approved          Group - release-only cho luồng đã duyệt
```

Tránh đặt tên khó phân biệt như `all`, `main2`, `repo-new` nếu không có tài liệu giải thích. URL repository thường xuất hiện trong Maven `settings.xml` và pipeline; đổi tên có thể làm nhiều client bị 404 hoặc 401.

## 5. Bảo vệ namespace nội bộ trước proxy công khai

### 5.1. Xác định namespace tổ chức sở hữu

Với Maven, một namespace thường được nhận diện qua `groupId`. Ví dụ tổ chức Acme quản lý:

```text
com.acme
com.acme.platform
com.acme.security
```

Maven path tương ứng:

```text
com/acme/...
com/acme/platform/...
com/acme/security/...
```

Một thư viện nội bộ `com.acme.platform:customer-sdk:2.3.0` tạo các asset có path bắt đầu từ:

```text
com/acme/platform/customer-sdk/2.3.0/
```

Đừng chỉ dựa vào tiền tố tên ngắn như `com/ac` vì có thể vô tình chặn package ngoài không thuộc tổ chức. Danh sách namespace nên được quản lý như **tài sản của tổ chức**, có người chịu trách nhiệm và được cập nhật khi thêm groupId mới.

### 5.2. Vai trò của routing rule trên proxy

Trong các phiên bản Nexus hỗ trợ, **routing rules** cho phép cấu hình hành vi **cho phép/chặn một số path đối với proxy repository**. Đây là công cụ quan trọng khi muốn ngăn một upstream công khai trở thành nguồn thay thế cho namespace nội bộ.

Ví dụ về mục tiêu rule:

> Trên `maven-central-proxy`, không lấy các đường dẫn Maven dưới `com/acme/` từ Maven Central. Các dependency dưới namespace đó chỉ được phục vụ từ hosted nội bộ hoặc nguồn được phê duyệt riêng.

Một biểu thức minh họa ở mức **ý tưởng regex path**:

```regex
^/?com/acme/.*
```

Ý nghĩa mong muốn: match path có thể có hoặc không có dấu `/` đầu tiên, tiếp theo là `com/acme/`. **Đây không phải mẫu được bảo đảm hoạt động nguyên văn trên mọi bản Nexus**. Phải xác minh cách UI kiểm tra path, dấu `/` đầu, case, URL encoding, regex syntax và cách engine áp dụng rule với format Maven đang dùng.

Có những kiểu rule thường thấy như **BLOCK** (chặn path khớp pattern) hoặc **ALLOW** (chỉ cho phép path khớp pattern), nhưng hành vi và tên chọn cần đối chiếu phiên bản sản phẩm. Với nhu cầu trên, sử dụng cơ chế chặn path nội bộ ở **proxy công khai**, rồi thử để bảo đảm path ngoài như `org/apache/commons/...` vẫn hoạt động.

**Routing rule không phải quy tắc “ưu tiên hosted trong group”.** Nó tác động việc proxy xử lý đường dẫn được cấu hình. Vì vậy, dù group có đổi thứ tự member, proxy công khai vẫn không nên trở thành nơi cung cấp nội dung thuộc namespace nội bộ đã bị chặn.

### 5.3. Một vài nguyên tắc đặt rule

| Trường hợp | Hướng xử lý |
| --- | --- |
| Namespace Maven nội bộ thuộc tổ chức | Chặn path đó ở proxy công khai; đọc từ hosted nội bộ |
| Nhà cung cấp ngoài có namespace riêng đã phê duyệt | Có thể dùng proxy vendor riêng và quyền/group tương ứng |
| Maven Central có thư viện công khai phổ biến | Giữ cho phép các path ngoài namespace nội bộ |
| Cùng namespace được nhiều nhóm nội bộ chia sẻ | Thống nhất hosted nguồn chính thức và quy trình publish |
| Tổ chức mua SDK vendor dùng groupId trùng namespace nội bộ | Giải quyết bằng thiết kế source-of-truth riêng, không tạo ngoại lệ rộng mơ hồ |
| Repo proxy nhiều format | Đánh giá path/protocol riêng; không copy regex Maven sang npm/Docker |

Với các thành viên group khác, chẳng hạn `vendor-maven-proxy`, cũng phải đánh giá khả năng một **nguồn ngoài thứ hai** trả package nội bộ. Chỉ chặn ở Maven Central proxy nhưng để proxy vendor thay thế nội dung cùng namespace có thể vẫn phá mục tiêu kiểm soát.

### 5.4. Tránh rule quá rộng hoặc quá hẹp

Một regex quá rộng có thể làm hỏng dependency hợp pháp; một regex quá hẹp có thể bỏ sót:

- Metadata cấp group/artifact như `com/acme/maven-metadata.xml`.
- Parent POM và Maven plugin nội bộ trong namespace tương tự.
- Path snapshot, classifier hoặc phần mở rộng POM/JAR khác.
- Biến thể path do repository format hoặc URL encoding.

Cần có **bộ path thử dương tính và âm tính** trước khi đưa rule vào production. Nếu version Nexus cung cấp nút kiểm tra rule/pattern trong UI, hãy dùng chức năng đó với đường dẫn tương ứng. Không sửa trực tiếp cấu hình database hoặc blob store để ép routing rule.

## 6. Routing rules, content selectors và RBAC không thay thế cho nhau

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Kiểm soát điều gì? | Dùng trong bài toán này ra sao? |
| --- | --- | --- |
| **Routing rule** | Path mà một **proxy** được phép hoặc không được phép truy xuất/phục vụ theo cơ chế hỗ trợ | Không cho proxy Central trở thành nguồn gói nội bộ `com/acme/...` |
| **Content selector** | Phạm vi nội dung/path để tạo **privilege truy cập** theo cơ chế Nexus hỗ trợ | Cho nhóm A đọc một vùng repository, hạn chế nhóm B đọc package nhạy cảm |
| **RBAC (role/privilege)** | User/service account có thể read/browse/add/edit/delete/admin ở đối tượng/phạm vi nào | Developer read; CI publish đúng hosted; admin thay cấu hình theo duyệt |

Một **content selector cấp quyền read** không nhất thiết ngăn Nexus proxy lấy nhầm gói từ upstream nếu các role khác còn quyền rộng hoặc rule không áp dụng đúng. Ngược lại, routing rule chặn path ở proxy **không thay user authentication hay quyền publish** trên hosted.

Ví dụ cấu hình an toàn cần đồng thời:

1. Hosted `maven-releases` chỉ cho release CI được phép publish; release không redeploy theo policy.
2. Developer/CI build có read trên group cần thiết và không có quyền sửa/xóa repository.
3. Proxy công khai có routing rule chặn namespace nội bộ.
4. Proxy vendor đặc biệt có rule/phạm vi riêng, không tự mặc định được tin cậy như hosted.
5. Thay đổi group membership/routing rule được phân quyền admin và audit.
6. Consumer release chỉ dùng những source được tổ chức phê duyệt.

**Quyền hiệu lực được cộng dồn từ các role**. Một role hạn chế theo selector không thu hồi quyền rộng mà user đã nhận từ role khác. Cần kiểm tra **effective permissions**, anonymous access và group endpoint thực mà client dùng.

## 7. Thực hành: tạo Maven group có kiểm soát nguồn

### 7.1. Chuẩn bị

Giả định đã có:

```text
Nexus base URL:          https://nexus.example.org
Maven internal hosted:   maven-releases
Maven snapshot hosted:   maven-snapshots
Maven Central proxy:     maven-central-proxy
Controlled group:        maven-development
Internal namespace:      com.acme.*
```

Các thao tác cấu hình phải do account quản trị được ủy quyền thực hiện. Nếu các repository đã tồn tại, cần đọc lại membership và rule trước khi thay đổi; không tạo bản sao repository với tên mới vì có thể làm phân tán nguồn.

### 7.2. Bước 1: xác nhận hosted là nguồn nội bộ

Trong UI Nexus, kiểm tra **maven2 (hosted)**:

- `maven-releases` có **Version policy Release** và **Deployment policy Disable redeploy** theo quy trình phát hành.
- `maven-snapshots` có **Version policy Snapshot** và policy cập nhật phù hợp để Maven deploy snapshot timestamped/metadata.
- Cả hai dùng blob store đã được phê duyệt, online và có backup/retention phù hợp.
- Quyền publish chỉ cấp cho CI/service account cần thiết, không dùng account admin trong Maven settings.

Quy tắc nội bộ phải được bảo vệ cả khi người tiêu dùng không qua group (ví dụ gọi trực tiếp hosted URL).

### 7.3. Bước 2: áp dụng routing rule cho proxy bên ngoài

Ở khu vực quản trị **Routing Rules** của Nexus (tên menu tùy phiên bản):

1. Tạo rule có tên mô tả mục tiêu, ví dụ `block-acme-namespace-from-public-upstream`.
2. Chọn hành vi **chặn** path nội bộ bằng pattern tương ứng đã được kiểm thử trong UI.
3. Gán rule cho **maven-central-proxy**, là proxy truy cập upstream công khai.
4. Xác định proxy vendor khác có cần rule cùng mục tiêu hoặc rule chuyên biệt không.
5. Ghi lại mục đích, owner, version rule và bằng chứng các path thử.

**Không gắn rule nhầm vào hosted nội bộ** để “bảo vệ” namespace, bởi điều đó có thể làm client không đọc được chính artifact hợp pháp. Routing rules thường được sử dụng trên proxy; kiểm tra khả năng cụ thể của phiên bản trước khi thao tác.

Để tránh gián đoạn, nên thử rule trên **proxy/group sandbox**, sau đó triển khai production theo kế hoạch thay đổi và xác nhận health của client.

### 7.4. Bước 3: tạo group và chọn member

Từ **Administration → Repository → Repositories**, chọn **Create repository → maven2 (group)** hoặc chỉnh group hiện có. Ví dụ:

```text
Name: maven-development
Members (theo thiết kế):
  1. maven-releases
  2. maven-snapshots
  3. maven-central-proxy
```

Trước khi lưu, kiểm tra repository format tương thích; group Maven không dùng để gom trực tiếp npm/Docker repository. Kiểm tra thứ tự member và nguồn của các namespace có nguy cơ trùng. Thực hiện test sau lưu; **thứ tự chỉ là một phần của kiểm soát**, không thay thế routing rule.

Một group riêng cho production:

```text
Name: maven-approved
Members:
  1. maven-releases
  2. maven-central-proxy
```

Không phải mọi group cần có proxy vendor hay snapshot; chỉ thêm khi người dùng của group có nhu cầu và quyền sử dụng hợp lệ.

### 7.5. Bước 4: cấu hình Maven client qua group

Ví dụ `settings.xml` của developer/CI build:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-development</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-development/</url>
    </mirror>
  </mirrors>
</settings>
```

Nếu Nexus yêu cầu authentication, Maven `<servers>` phải chứa credential gắn với **mirror ID** `nexus-development` (không phải ID `central` nếu mirror đã được chọn). Cấp credential qua secret manager/CI, không commit password.

Có thể có settings khác cho release consumer chỉ trỏ `maven-approved`. Với `mirrorOf=*`, mọi Maven repository phù hợp đều được định hướng qua group. Nếu group thiếu upstream vendor/private, build sẽ lỗi khi lấy package đó; giải pháp là **thiết kế group/nguồn được phê duyệt đúng**, không mở một ngoại lệ direct Internet ngầm để bỏ qua kiểm soát.

**Publish không đi qua mirror.** Maven `<distributionManagement>` cần trỏ tới hosted `maven-releases`/`maven-snapshots` với tài khoản deploy riêng.

### 7.6. Bước 5: thiết kế phép thử trước khi production

Ba phép thử cốt lõi:

| Ca thử | Setup sandbox | Kết quả kỳ vọng |
| --- | --- | --- |
| **A. Internal-present** | Hosted chứa `com.acme:demo-lib:1.0.0` với checksum chuẩn; upstream thử có thể chứa GAV trùng | Group trả **checksum của hosted nội bộ** |
| **B. Internal-missing, upstream-collision** | Hosted không có một GAV nội bộ thử; upstream sandbox kiểm soát có file cùng path | Group **không trả file từ upstream**; kiểm tra routing rule đã chặn |
| **C. Public-external-allowed** | Proxy được truy cập package public ngoài namespace nội bộ | Group vẫn trả artifact ngoài đúng từ upstream được phép |

**Ca B quan trọng hơn việc chỉ nhìn thấy thứ tự member.** Nếu internal missing và upstream cũng không có package, HTTP 404 không chứng minh rule chống fallback hoạt động. Muốn kiểm chứng đầy đủ, cần **upstream thử nghiệm do tổ chức kiểm soát chứa đúng path trùng**, hoặc kiểm chứng rule match + request routing/log có thẩm quyền trong môi trường được phép. Không tự đưa package giả lên Maven Central hoặc nguồn công khai.

## 8. Kiểm tra nguồn artifact bằng checksum và log

### 8.1. Gọi trực tiếp endpoint group

Giả sử có một POM thử nghiệm trong hosted sandbox:

```bash
curl --fail --show-error --location \
  --output demo-lib-1.0.0.pom \
  --write-out 'HTTP %{http_code}\n' \
  'https://nexus.example.org/repository/maven-development/com/acme/demo-lib/1.0.0/demo-lib-1.0.0.pom'
```

Kiểm tra SHA-256 của nội dung vừa tải:

```bash
sha256sum demo-lib-1.0.0.pom
```

So sánh với **checksum đã ghi từ artifact hosted nội bộ được phê duyệt**, không so sánh mù với checksum của package có tên tương tự ở upstream. Trên môi trường không có `sha256sum`, dùng công cụ hash tương ứng.

Nếu Nexus yêu cầu Basic Auth và công cụ hỗ trợ, có thể dùng `curl --user USERNAME` rồi nhập mật khẩu tương tác. Không ghi mật khẩu vào URL/history/log. Dùng TLS với CA đáng tin; không bỏ qua xác thực certificate.

Một HTTP 200 và checksum phù hợp là bằng chứng mạnh hơn chỉ “download được”, nhưng muốn chứng minh **routing rule chống fallback**, vẫn cần ca internal-missing có upstream thử chứa path trùng như phần trước.

### 8.2. Kiểm tra Maven end-to-end với local cache cô lập

```bash
mvn -B -ntp -s ./settings.xml \
  -Dmaven.repo.local=./.m2-group-routing-test \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get \
  -Dartifact=com.acme:demo-lib:1.0.0 \
  -Dtransitive=false
```

Cần thay tọa độ bằng artifact sandbox có thật. Maven có thể tải chính Maven Dependency Plugin và các dependency của nó; chọn plugin version được tổ chức cho phép. Local repo thử nghiệm tránh bị ảnh hưởng từ cache developer.

Đối chiếu:

- Log Maven dùng endpoint `maven-development` chứ không gọi trực tiếp Central.
- Nexus group trả metadata/POM/JAR đúng; client có quyền read.
- Checksum artifact tải được đúng với hồ sơ phát hành nội bộ.
- Nếu direct proxy request tới namespace nội bộ bị chặn, đó là hành vi phù hợp theo rule; không tắt rule để làm cho một ca test chưa chuẩn “xanh”.
- Nếu offline/local cache đủ, Maven có thể không gửi request mới. Lệnh thử không chứng minh routing nếu chưa có request thực.

### 8.3. Ghi bằng chứng theo chiều truy xuất

| Bằng chứng | Chứng minh điều gì? | Giới hạn |
| --- | --- | --- |
| Maven log URL group | Client đã gọi endpoint mong muốn | Không xác nhận member đã trả asset |
| Nexus group membership | Các nguồn được cấu hình làm member | Không bảo đảm source thực trong mọi request |
| Routing rule + pattern test | Các path nội bộ dự định bị proxy chặn | Cần thử end-to-end và kiểm tra phiên bản |
| Hosted asset checksum | Byte chuẩn do tổ chức phát hành | Phải chắc cùng version/asset và hồ sơ đáng tin |
| Proxy/server log | Có thể cho thấy member/upstream và request | Mức chi tiết tùy cấu hình/edition, phải bảo vệ secret |
| Upstream sandbox collision | Kiểm chứng rủi ro fallback đã bị chặn | Chỉ thực hiện trong môi trường do tổ chức kiểm soát |
| CI provenance/SBOM | Liên hệ artifact với commit, build và dependency | Không tự thay thế việc kiểm chứng quyền/nguồn |

Nếu không quan sát được member bằng công cụ hỗ trợ, nói rõ **giới hạn bằng chứng** và bổ sung ca thử có thể khẳng định nguồn. Không suy đoán chỉ từ tên group.

## 9. Maven metadata, snapshot và sự cố trùng tọa độ

### 9.1. Metadata và version có thể ảnh hưởng kết quả resolve

Maven có thể request `maven-metadata.xml` để xem phiên bản hoặc xác định timestamped snapshot. Khi group chứa nhiều member, metadata và trạng thái cache có thể khiến một client nhìn thấy phiên bản khác với kỳ vọng nếu sources chồng lấn.

Ví dụ:

```text
Hosted internal:
  com/acme/demo-lib/1.0.0/demo-lib-1.0.0.jar
  com/acme/demo-lib/1.1.0/demo-lib-1.1.0.jar

External proxy:
  com/acme/demo-lib/2.0.0/demo-lib-2.0.0.jar
```

Nếu `com/acme/...` là namespace chỉ thuộc nội bộ, không nên cho Maven nhận version 2.0.0 từ external, kể cả khi group member hosted được đặt trước proxy. Cần chặn external path bằng routing rule thích hợp và kiểm soát phát hành nội bộ.

### 9.2. Snapshot cần group riêng cho môi trường chấp nhận thay đổi

`1.2.0-SNAPSHOT` có thể trỏ nhiều timestamped builds theo `maven-metadata.xml`. Đối với CI phát triển, điều đó có thể hợp lý; đối với production, phụ thuộc vào alias snapshot động dễ gây khó tái lập.

Hướng vận hành:

- Hosted snapshots chỉ nhận CI có quyền publish snapshot.
- Group developer có snapshot nếu cần.
- Group production/release không dùng snapshot tùy ý.
- Maven client kiểm tra effective settings/profile và snapshot updatePolicy; `mvn -U` chỉ tác động cơ chế cập nhật của Maven, không xóa negative cache của Nexus proxy.
- Với upstream snapshot proxy, còn cần kiểm soát **Maximum metadata age**, negative cache và trạng thái publish phía nguồn.

### 9.3. Không dùng invalidate cache làm biện pháp chống dependency confusion

Invalidate cache có thể khiến Nexus proxy kiểm tra lại upstream, nhưng **không quyết định upstream đó có được tin cậy cho namespace nội bộ hay không**. Nếu thiếu routing rule và chính sách group, refresh cache có thể làm một package trùng namespace công khai hiện ra nhanh hơn.

Bảo vệ nguồn cần thiết kế **trước** khi tối ưu freshness, không phải xử lý qua TTL khi sự cố đã xảy ra.

## 10. Phân quyền khi dùng group chung

### 10.1. Tách ba loại tài khoản

| Đối tượng | Endpoint | Quyền điển hình |
| --- | --- | --- |
| Developer/CI build | `maven-development` hoặc `maven-approved` | Read (browse nếu cần UI), không add/edit/delete |
| Release publisher | `maven-releases` hosted | Quyền publish cần thiết, không phải admin |
| Snapshot publisher | `maven-snapshots` hosted | Quyền publish snapshot cần thiết |
| Người quản trị Nexus | UI/config của repository, group và routing rule | Quyền quản trị theo phân công/duyệt |
| Client production | Group release-only | Read và quyền hạn chế phù hợp |

Các privilege trong Nexus có thể phân theo repository, format và action. Không gán `nx-all` hoặc tài khoản `admin` cho mọi CI runner. Với content selectors, cần kiểm tra selector đúng path/format và cả **role hiệu lực**; selector không thu hồi quyền từ role rộng khác.

### 10.2. Anonymous access và quyền trên group

Nếu group được cấu hình cho anonymous read, một người không có tài khoản cũng có thể tải package thông qua quyền anonymous, tùy policy. Khi kiểm chứng quyền của user demo, cần so sánh request có và không có authentication. HTTP 200 không chứng minh role được gán đã quyết định truy cập nếu anonymous cũng được phép.

Đặc biệt với vendor package có giấy phép, không nên thêm proxy vendor vào group anonymous rộng nếu điều khoản cấp quyền không cho phép. Có thể tạo group riêng có auth và content selector theo đúng cách phiên bản Nexus hỗ trợ.

### 10.3. Phân quyền không giải quyết được xung đột nguồn

Một user được cấp read trên group chưa đủ để bảo đảm artifact đến từ hosted. Khi group đã cho phép tìm package ở upstream sai, user có thể tải package đó theo quyền được cấp. Vì vậy phải kết hợp **RBAC + routing rule + thiết kế group + kiểm chứng checksum/source**.

## 11. Cân nhắc áp dụng cho npm group

npm cũng có mô hình **hosted, proxy và group** trong các phiên bản Nexus hỗ trợ. Consumer có thể cấu hình npm registry:

```bash
npm config set registry https://nexus.example.org/repository/npm-public/
```

Nếu registry yêu cầu auth, cần dùng cơ chế token/credential của npm phù hợp, không chèn password vào URL hoặc commit `.npmrc` chứa secret.

### 11.1. Nguồn nội bộ và namespace npm

Một package nội bộ có thể dùng npm scope:

```text
@acme/design-system
@acme/platform-cli
```

Scope giúp nhận diện namespace quản lý, nhưng vẫn phải kiểm tra repository upstream và quy tắc tổ chức. Nếu npm group tổng hợp `npm-hosted` và `npmjs-proxy`, việc package trùng tên xuất hiện ở cả hai có thể gây khó xác định nguồn khi hosted thiếu/metadata thay đổi.

Một số biện pháp:

- Dùng scope nội bộ thuộc quyền quản lý của tổ chức.
- Đảm bảo CI publish vào **npm hosted**, không publish vào group.
- Đánh giá **routing rule hoặc cơ chế kiểm soát namespace tương thích npm** để tránh upstream công khai cung cấp package nội bộ khi hosted thiếu.
- Kiểm tra npm registry URL, auth, cache, `package-lock.json` và scope mapping của `.npmrc`.
- So sánh package version, integrity/hash và nguồn đã được phê duyệt.

**Không copy nguyên regex Maven `com/acme/.*` sang npm**: giao thức npm có đường dẫn scope/package, URL encoding và metadata đặc thù. Cần quan sát request thực và kiểm thử pattern đúng format trên bản Nexus đang dùng.

### 11.2. npm dist-tag là nhãn động

Package version `@acme/design-system@2.1.0` khác với nhãn `latest` hoặc `next`. Dist-tag có thể đổi đích qua thời gian. Một group dùng chung không tự biến nhãn động thành release bất biến. Nếu CI/production yêu cầu tái lập, nên ghi exact version và integrity/lockfile theo chính sách.

## 12. Cân nhắc áp dụng cho Docker/OCI group

Docker registry cũng có hosted, proxy và group theo khả năng của phiên bản Nexus. Client thường gọi **registry endpoint** với hostname/port hoặc reverse proxy phù hợp, không nhất thiết dùng URL Maven style.

Ví dụ minh họa (chỉ áp dụng khi DNS, TLS, connector và registry path đã được cấu hình):

```bash
docker login registry.example.org
docker pull registry.example.org/acme/base-runtime:1.4.0
```

Nếu Nexus Docker group gom hosted nội bộ và proxy bên ngoài, cần kiểm soát namespace/repository name để tránh lấy nhầm image, đồng thời cấu hình Docker Bearer Token Realm/registry auth và reverse proxy theo bản Nexus thực tế.

### 12.1. Tag và digest không giống Maven GAV

- Maven release thường định danh bằng `groupId:artifactId:version` cùng tập POM/JAR.
- Docker tag `base-runtime:stable` có thể thay đổi manifest mà nó trỏ tới.
- Một Docker image manifest digest như `sha256:...` giúp nhận diện nội dung manifest cụ thể.

Một group có nhiều nguồn cùng namespace/image name có thể trả kết quả không mong muốn nếu không có chính sách nguồn rõ. Để sản xuất tái lập, ưu tiên pin digest đã duyệt và đối chiếu provenance; **thứ tự group member không phải cơ chế xác minh chữ ký hay digest**.

### 12.2. Routing rules phải theo đường dẫn và semantics Docker

Docker registry request gồm các endpoint như `/v2/.../manifests/...`, `/v2/.../blobs/...` và token/auth flows. Không sử dụng regex Maven như `^/?com/acme/.*` để suy ra đang bảo vệ Docker namespace. Cần xác minh sản phẩm hỗ trợ routing rule cho Docker proxy/phiên bản hiện tại, kiểm tra chính xác request path và tác động tới manifest/layer. Docker blob có thể được chia sẻ theo digest giữa image; các policy cần thiết kế theo giao thức, không theo tên thư mục tưởng tượng.

## 13. Runbook khi group trả sai package hoặc nguồn

| Triệu chứng | Giả thuyết ban đầu | Hướng kiểm tra |
| --- | --- | --- |
| Maven nhận JAR sai checksum dù GAV đúng | Trùng tọa độ hoặc source bị thay đổi | Group member, direct hosted/proxy URLs, checksum, log và provenance |
| Hosted không có nội bộ nhưng group vẫn trả artifact | Proxy fallback vào upstream trùng namespace | Routing rules trên **tất cả proxy ngoài**, namespace, request log |
| Group cho developer dùng được nhưng production không | Group production cố ý không có snapshot/vendor | So sánh cấu hình và yêu cầu; không tự mở rộng group production |
| Vừa thêm proxy vào group, version resolution đổi | Trùng metadata/path, thứ tự member hoặc cache | Kiểm tra danh sách member, version pin, cache/metadata |
| Maven báo 404 cho package ngoài hợp lệ | Routing rule quá rộng, repo proxy offline hoặc group thiếu member | Pattern match, direct proxy, policy, upstream |
| Maven báo 401/403 | Credential hoặc RBAC/group quyền không đúng | Mirror/server IDs, anonymous, role và content selector |
| Maven plugin resolve lỗi nhưng dependency OK | PluginRepositories hoặc mirror không đúng | Effective POM/settings, group plugin source |
| npm trả package khác khi scope nội bộ vắng | npm group/registry scope mapping, proxy fallback | npm registry URL, group member, path rule phù hợp format |
| Docker pull nhầm image/tag | Registry endpoint/group/namespace không được kiểm soát | Hostname/connector, tag/digest, auth và image provenance |
| Proxy cache mới mà group vẫn trả nội dung cũ | Member khác hoặc client local cache | Kiểm tra direct group/member, Maven/npm/Docker cache |
| Upstream hỏng, nhiều build đồng thời lỗi | Dependency chưa cache hoặc proxy timeout | Log Nexus, upstream health, retry/timeout, chính sách cache |
| Đã cleanup nhưng disk chưa giảm | Blob store maintenance/compaction | Theo dõi task và backend; không xóa blob trực tiếp |

### 13.1. Quy trình điều tra theo lớp

```mermaid
flowchart TD
    A["Client nhận artifact không mong muốn"] --> B["Ghi URL, GAV/package/image, checksum/digest"]
    B --> C{"Đúng group/registry endpoint?"}
    C -- Không --> D["Sửa settings/registry/CI config"]
    C -- Có --> E["Xem group members và thứ tự"]
    E --> F{"Hosted nội bộ có đúng artifact?"}
    F -- Có --> G["So sánh nội dung direct hosted và group, log"]
    F -- Không --> H{"Proxy ngoài có thể trả path nội bộ?"}
    H -- Có --> I["Kiểm tra routing rule, namespace, policy"]
    H -- Không --> J["Kiểm tra local/metadata cache, quyền, 404"]
    G --> K["Thử lại ở sandbox; kiểm tra checksum/provenance"]
    I --> K
    J --> K
```

Đừng xóa cache hoặc đổi thứ tự group ngay khi thấy sai byte. Trước tiên **lưu bằng chứng**; thay đổi cache và group có thể làm triệu chứng biến mất nhưng che khuất nguyên nhân.

### 13.2. Mẫu thông tin incident

```text
Incident ID / thời điểm:
Client + Maven/npm/Docker version:
Endpoint group/registry được gọi:
Coordinates, namespace, path, version/tag/digest:
Expected hosted source và checksum:
Actual bytes/checksum nhận được:
Group members và thứ tự:
Routing rules đang gắn lên từng proxy:
Proxy upstream URL:
Client auth và quyền (không lưu secret):
Log/request IDs, cache state, metadata timestamp:
Đánh giá ảnh hưởng pipeline:
Hành động, kiểm chứng và quyết định rollback:
```

Với sự cố nghi ngờ dependency confusion, lưu các bằng chứng checksum, metadata, log, Git commit và CI run trong hệ thống phù hợp, không đưa token hay artifact nội bộ ra kênh công khai.

## 14. Quản lý thay đổi, backup và kiểm toán

### 14.1. Group membership là cấu hình quan trọng với chuỗi cung ứng

Thêm một proxy mới vào group có thể mở **nguồn tải mới** cho rất nhiều dự án chỉ sau một lần thay đổi. Vì vậy một thay đổi group cần có:

1. Mô tả mục đích và danh sách consumer bị ảnh hưởng.
2. Danh sách repository member cũ/mới và thứ tự.
3. Phân tích namespace có nguy cơ trùng và routing rules đi kèm.
4. Kiểm tra quyền, anonymous access, licensing và upstream TLS/credentials.
5. Bộ kiểm thử positive/negative cases như phần 7.
6. Kế hoạch triển khai, rollback cấu hình và theo dõi metrics.
7. Người phê duyệt/owner và hồ sơ thay đổi.

Không đổi group production cùng lúc với thay routing rule, secret proxy và retention nếu không có lý do; chia nhỏ giúp xác định nguyên nhân khi thất bại.

### 14.2. Bất biến release và retention cũng là bảo vệ nguồn

- Hosted release nên dùng **Disable redeploy** và quyền publish giới hạn để bảo vệ danh tính version.
- Hosted snapshot có thể dùng policy cập nhật, nhưng chỉ nhóm phát triển được phép và phải có retention rõ.
- Proxy cache có thể được dọn theo policy; dọn cache không thay thế việc bảo vệ namespace.
- Backup cần gồm metadata/database, blob store và cấu hình liên quan **ở trạng thái nhất quán**; thử restore định kỳ.
- Không sửa file blob hoặc database Nexus để “sửa route” hoặc “điền package còn thiếu”.

Khi phải rollback sau thay đổi group, có thể khôi phục cấu hình member/routing rule trước đó theo quy trình, nhưng phải kiểm tra các artifact/caches đã được lấy trong thời gian cấu hình sai. **Rollback cấu hình không tự xóa package đã nằm trong local cache hoặc dependency lockfile của client.**

### 14.3. Theo dõi chỉ số

| Nhóm | Chỉ số hoặc bằng chứng |
| --- | --- |
| Tính đúng nguồn | Tỷ lệ checksum/provenance hợp lệ ở các artifact nội bộ đã kiểm tra |
| Lỗi namespace | Các request nội bộ vào proxy công khai bị chặn theo rule |
| Group resolution | Lỗi 404/401/403, nhóm repo liên quan, độ trễ Maven/npm/Docker |
| Cache | Metadata age, negative cache, cache hit/miss nếu metrics khả dụng |
| Upstream | Timeout, TLS, 5xx, rate-limit và mức dùng băng thông |
| Security | Thay đổi routing rules, membership, role, credentials và audit events |
| CI/CD | Reproducibility, version pin, checksum/digest, số sự cố dependency confusion |

Không tự suy rằng Nexus có sẵn mọi metric này trong mọi edition. Khi không có metric trực tiếp, tạo **bài kiểm tra định kỳ an toàn** hoặc quan sát log được sản phẩm hỗ trợ để theo dõi đúng rủi ro.

## 15. Bài tập tình huống có đáp án

**Tình huống A.** `maven-public` có member theo thứ tự `maven-releases` rồi `maven-central-proxy`. Hosted chưa publish `com.acme:auth-client:1.3.0`. Proxy Central trả được gói cùng tọa độ. Đặt hosted đầu tiên đã đủ chưa?

**Đáp án:** Chưa. Khi hosted thiếu, group có thể fallback sang proxy. Cần chặn namespace nội bộ tại proxy công khai bằng routing rule/kiểm soát nguồn được hỗ trợ, và thử ca upstream-collision trong sandbox.

**Tình huống B.** Một rule chặn Maven path `com/acme/.*` đã gắn cho `maven-central-proxy`. Group còn có `vendor-maven-proxy` không bị giới hạn, cũng trả được `com.acme:auth-client`.

**Đáp án:** Chính sách vẫn chưa khép kín. Cần đánh giá **tất cả nguồn bên ngoài có thể trả namespace nội bộ**, kể cả proxy vendor và nhóm khác. Kiểm tra rule và member mà client thực dùng.

**Tình huống C.** Công ty muốn production tải Maven release và npm package từ một group Maven duy nhất.

**Đáp án:** Không. Group repository được tạo cho **format/giao thức tương thích**; Maven group không gom trực tiếp npm repository theo giao thức npm. Thiết kế endpoint Maven và npm riêng, mỗi nhóm có chính sách nguồn tương ứng.

**Tình huống D.** Một developer có role read trên group giới hạn, đồng thời có role khác chứa quyền read rộng trên mọi repo. Content selector ở role giới hạn có khóa được quyền rộng không?

**Đáp án:** Không. Quyền hiệu lực có thể cộng dồn. Phải kiểm tra và bỏ quyền rộng không cần thiết; content selector không phải cơ chế phủ định privilege đã được role khác cấp.

**Tình huống E.** Maven build thành công qua group nhưng checksum JAR khác hồ sơ release nội bộ.

**Đáp án:** Đây là dấu hiệu cần điều tra nguồn hoặc tính toàn vẹn. Tạm dừng promote/deploy khi phù hợp, so sánh direct hosted và group, logs, group member/proxy, Maven cache và checksum; không chỉ invalidate cache để bỏ triệu chứng.

**Tình huống F.** Một proxy rule mới chặn nhầm `org/apache/commons/...` khiến nhiều build Maven lỗi 404.

**Đáp án:** Pattern quá rộng hoặc áp dụng sai scope. Rollback rule theo quy trình, kiểm tra path matcher và thử ca public-external-allowed; không thay tất cả POM hoặc xóa blob để sửa 404.

**Tình huống G.** CI `mvn deploy` vào `maven-public` bị lỗi quyền.

**Đáp án:** Group là endpoint đọc; CI phải deploy vào hosted phù hợp qua `distributionManagement` với tài khoản publish tối thiểu. Không cấp quyền ghi vào group/proxy để “sửa nhanh”.

**Tình huống H.** Docker `base-runtime:stable` qua group trỏ manifest mới, nhưng deployment cần tái lập bản trước.

**Đáp án:** Tag là tham chiếu động theo registry policy. Ghi/pin manifest digest hoặc version bất biến đã duyệt, kiểm tra image provenance và môi trường deploy; không kỳ vọng member order thay thế việc pin digest.

## 16. Checklist nghiệm thu thiết kế group

- [ ] Xác định rõ owner, mục tiêu và người dùng của từng group; không gom mọi nguồn vào một endpoint vô hạn.
- [ ] Danh sách member và thứ tự được ghi nhận; hosted nội bộ là nguồn chính thức cho namespace tổ chức.
- [ ] Đã phân tích nguy cơ trùng GAV/package/image name, cả khi hosted **chưa có** artifact.
- [ ] Các proxy bên ngoài có rule/chính sách ngăn fallback vào namespace nội bộ theo format và phiên bản hỗ trợ.
- [ ] Có phép thử **internal-present**, **internal-missing/upstream-collision** và **external-allowed** trên sandbox hoặc bằng chứng tương đương.
- [ ] Maven group dùng cho đọc; CI publish vào hosted release/snapshot riêng, với quyền tối thiểu.
- [ ] Group production không lấy snapshot hoặc vendor package ngoài chính sách.
- [ ] Maven client dùng mirror/settings đúng URL, credential theo mirror ID; đã thử với local cache cô lập.
- [ ] Content selectors, RBAC và anonymous access được kiểm tra tách biệt routing rules.
- [ ] Cache/metadata không bị dùng để che giấu sự cố nguồn; checksum/provenance được lưu.
- [ ] npm scope và Docker tag/digest được xử lý theo giao thức, không dùng mù regex/policy Maven.
- [ ] Thay đổi membership/routing rules có duyệt, test, audit và kế hoạch rollback.
- [ ] Có runbook sự cố trùng nguồn, 401/403, 404, upstream lỗi và rollback cấu hình.

## 17. Tổng kết

**Group repository** giúp developer và CI/CD dùng một URL đọc ổn định, nhưng **group không tự bảo đảm artifact đến từ nguồn nội bộ đúng mong đợi**. Thứ tự member hỗ trợ ưu tiên; muốn tránh fallback sang một gói trùng tên ngoài tổ chức phải bảo vệ namespace bằng routing rules/chính sách proxy phù hợp, kết hợp RBAC, group riêng theo mục đích và quy trình publish bất biến.

Một thiết kế có thể nghiệm thu khi chứng minh được cả ba điều: **artifact nội bộ hiện có được trả từ nguồn chính thức; artifact nội bộ còn thiếu không bị thay bằng upstream công khai; và artifact bên ngoài được phê duyệt vẫn resolve bình thường**. Kiểm chứng bằng checksum, nguồn và request thực tế giúp group dùng chung vừa thuận tiện vừa đáng tin cậy cho Maven, npm, Docker và chuỗi phát hành của tổ chức.

