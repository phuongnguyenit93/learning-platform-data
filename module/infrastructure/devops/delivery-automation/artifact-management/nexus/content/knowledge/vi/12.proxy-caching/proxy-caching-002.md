# Hiểu thời hạn bộ nhớ đệm component và metadata trong Nexus Repository

## 1. Bối cảnh: vì sao artifact mới chưa xuất hiện?

**Sonatype Nexus Repository** thường được triển khai làm điểm truy cập duy nhất cho Maven, Gradle, npm, Docker và các hệ sinh thái artifact khác. Các **proxy repository** của Nexus tải và lưu bản sao nội dung từ một **remote repository** (upstream) để giảm độ trễ, băng thông và số request ra bên ngoài.

Lợi ích của cache cũng tạo ra những câu hỏi vận hành:

- Một phiên bản vừa được publish vào upstream, nhưng CI tải qua Nexus vẫn nhận `404 Not Found`.
- `maven-metadata.xml` hoặc danh sách version vẫn cũ, dù artifact mới đã tồn tại ở remote.
- Một Docker tag đã được cập nhật ở registry upstream, nhưng `docker pull` qua Nexus vẫn trả manifest cũ.
- Nexus còn phục vụ một JAR cũ dù upstream đã ghi đè cùng một version.
- Quản trị viên bấm **Invalidate Cache** nhưng dung lượng blob store không giảm.

Các hiện tượng trên có thể liên quan đến **hai thời hạn cache chính**: **Maximum component age** và **Maximum metadata age**. Để xử lý đầy đủ trường hợp không tìm thấy artifact, cần hiểu thêm **Negative Cache / Not Found Cache TTL**. Chúng là các thiết lập **trên từng proxy repository**, không phải cơ chế retention hay backup.

### Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Phân biệt *component*, *metadata* và *kết quả không tìm thấy* trong cache.
2. Giải thích được ý nghĩa của `-1`, `0` và các giá trị dương tính bằng **phút**.
3. Dự đoán khi nào Nexus phục vụ bản cache, khi nào revalidate hoặc hỏi lại remote.
4. Cấu hình thời hạn phù hợp cho Maven release, Maven snapshot, npm và Docker.
5. Chọn giữa **đợi hết TTL**, **Invalidate Cache**, chỉnh cấu hình hay điều tra client cache, thay vì xóa dữ liệu thủ công.

> **Phạm vi:** Bài tập trung vào **proxy repository của Nexus Repository 3**, trong phạm vi vận hành lưu trữ và phân phối artifact phục vụ CI/CD. Hành vi chính xác có thể phụ thuộc format, phiên bản Nexus, remote server, group repository và client. Các giá trị đề xuất là **điểm khởi đầu để đo lường**, không phải cấu hình tối ưu bắt buộc cho mọi tổ chức.

## 2. Sơ đồ đường đi của một request

```mermaid
flowchart LR
    C["Maven / Gradle / npm / Docker"] --> G["Nexus group<br/>ví dụ maven-public"]
    G --> H["Nexus hosted<br/>maven-releases"]
    G --> P["Nexus proxy<br/>maven-central"]
    P --> CACHE[("Cache: blobs, metadata,<br/>not-found records")]
    P -->|"Miss / cần revalidate"| U["Upstream registry"]
    U -->|"Component, metadata,<br/>404 hoặc lỗi"| P
```

Đối với một **proxy repository**:

1. Client gửi request đến Nexus (có thể qua group).
2. Nexus xem nội dung hoặc trạng thái tương ứng đã được cache hay chưa.
3. Nếu có cache hợp lệ theo thiết lập và điều kiện của format, Nexus có thể trả dữ liệu mà **không gửi request tới upstream**.
4. Nếu nội dung chưa được cache hoặc đã đến thời điểm phải kiểm tra lại, Nexus có thể liên hệ remote để lấy mới hoặc **revalidate** dữ liệu đang lưu.
5. Nexus phục vụ client từ cache khi thích hợp và cập nhật trạng thái cache.

**Một lần “hết hạn” không đồng nghĩa “tự động xóa file” hoặc “tự tải lại ngay”.** Thông thường revalidation diễn ra khi có request liên quan sau thời hạn; Nexus không nhất thiết chủ động quét và tải lại mọi artifact vào đúng thời điểm TTL kết thúc.

### Ba loại dữ liệu cần phân biệt

| Loại | Ví dụ | Câu hỏi cache trả lời |
|---|---|---|
| **Component / artifact content** | JAR/POM, npm tarball, Docker manifest hoặc layer (tùy cách format phân loại) | “Bản component đã lưu có cần hỏi remote xem nó đổi chưa?” |
| **Metadata** | Maven `maven-metadata.xml`, danh sách phiên bản npm, thông tin index/manifest theo format | “Danh sách version/thuộc tính package có cần làm mới không?” |
| **Negative result** | Remote trả `404` cho một tên phiên bản hoặc đường dẫn | “Có nên hỏi lại remote về thứ trước đó đã được xác nhận không tồn tại?” |

Không nên dựa vào phần mở rộng tệp để tự quyết định chắc chắn thành phần nào là component hoặc metadata của mọi format. Nexus có xử lý **đặc thù định dạng**, ví dụ Maven metadata có thể chịu tương tác của cả hai thiết lập tuổi cache. Khi cần chẩn đoán chính xác, đối chiếu request URL và tài liệu của format/release đang chạy.

## 3. Maximum Component Age

**Maximum component age** là số phút tối đa Nexus cho phép một **component đã được cache** tồn tại trước khi *cần kiểm tra xem upstream có phiên bản nội dung bị thay đổi hay không*, khi có request phù hợp.

Ví dụ: một proxy Maven đã lưu `com/acme/lib/1.2.0/lib-1.2.0.jar`. Nếu remote luôn phát hành release **bất biến**, kiểm tra lại nội dung JAR trong mọi lượt tải không đem lại nhiều giá trị, nhưng lại tăng chi phí HTTP và có thể gây rate limit.

### Giá trị đặc biệt

| Giá trị | Ý nghĩa | Khi nào cân nhắc |
|---|---|---|
| `-1` | **Không kiểm tra remote để tìm bản component đã cache bị redeploy**; ưu tiên phục vụ bản đã lưu | Release bất biến, artifact gắn digest/bất biến; chấp nhận rằng nội dung ghi đè bất thường sẽ không tự thấy |
| `0` | **Kiểm tra khả năng component thay đổi ở mỗi request phù hợp** | Điều tra ngắn hạn hoặc upstream cho phép redeploy; tạo thêm tải mạng |
| `60` | Sau khoảng 60 phút tuổi cache, request tiếp theo có thể kích hoạt kiểm tra remote | Kho nội bộ có khả năng ghi đè và cần độ mới cao |
| `1440` | Một ngày (24 giờ) | Mốc mặc định thường gặp cho proxy có nội dung thay đổi |

**Chú ý:** `-1` không có nghĩa Nexus *không bao giờ tải component mới*. Khi client yêu cầu một **component chưa cache** và metadata/negative cache cho phép nhận diện nó, Nexus vẫn có thể tải component mới từ upstream. `-1` chỉ vô hiệu hóa việc kiểm tra lại **nội dung đã lưu** vì upstream có thể đã redeploy cùng tọa độ.

### Ví dụ theo dòng thời gian

Giả sử component tuổi tối đa **60 phút**:

```text
09:00  Client A tải app-1.0.jar lần đầu
       → Nexus lấy từ remote, lưu cache và trả client.

09:15  Client B tải lại cùng URL
       → Cache còn trong thời hạn, thường trả bản lưu.

09:35  Upstream ghi đè app-1.0.jar (không khuyến nghị với release).
       → Nexus không tự nhận biết ngay chỉ vì upstream thay đổi.

10:01  Client C tải cùng URL
       → Đã quá component age 60 phút; request có thể
         kích hoạt kiểm tra/revalidation với remote.
       → Nếu phát hiện thay đổi, Nexus có thể lấy bản mới.
```

Mốc thời gian ở trên minh họa điều kiện kiểm tra, **không cam kết** một request mạng phát sinh chính xác lúc 10:01. Remote có thể hỗ trợ hoặc không hỗ trợ conditional request, Nexus có thể gặp lỗi mạng, và một số loại metadata chịu quy tắc phối hợp khác.

### Nên đặt bao nhiêu?

Với **Maven release bất biến**, tài liệu Sonatype khuyến nghị `-1` để tránh yêu cầu kiểm tra nội dung đã cache. Với một upstream **cho phép redeploy**, cần chọn số phút dương hoặc `0` theo mức chấp nhận stale data và lượng request. Với **Docker tag có thể di chuyển**, việc giữ bản cache mãi mãi không phù hợp nếu người dùng phải luôn nhận nội dung mới theo cùng tag; ngược lại, image tham chiếu bằng digest thường phù hợp tư duy bất biến.

Nguồn: [How should I configure Proxy Repository Cache setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

## 4. Maximum Metadata Age

**Maximum metadata age** xác định khoảng thời gian, tính bằng **phút**, mà Nexus có thể sử dụng **metadata đã cache** trước khi hỏi upstream để cập nhật phiên bản/thông tin package, khi có request liên quan.

Metadata thường quyết định client **biết được version mới nào tồn tại**, trong khi component là dữ liệu phải tải cho version đó. Vì vậy có thể gặp trường hợp:

- Nexus có khả năng tải JAR mới khi biết URL, nhưng danh sách version trong `maven-metadata.xml` còn cũ.
- npm client chưa nhìn thấy dist-tag hoặc version mới vì metadata cache chưa được làm mới.
- Docker client chưa nhận ra manifest/tag mới theo cơ chế cache của proxy.

### Giá trị đặc biệt

| Giá trị | Ý nghĩa | Rủi ro/đánh đổi |
|---|---|---|
| `-1` | **Không tự kiểm tra metadata mới từ upstream** | Có thể không phát hiện version mới, nên hiếm khi phù hợp kho được cập nhật |
| `0` | Yêu cầu kiểm tra metadata theo mỗi request thích hợp | Độ mới cao nhưng tốn round-trip và dễ vượt hạn mức remote |
| `5`, `15` hoặc `60` | Cho phép metadata cũ trong khoảng phút tương ứng | Cân bằng độ mới với hiệu năng |
| `1440` | 24 giờ, cấu hình mặc định phổ biến | Ít request hơn nhưng có thể chậm thấy version mới tới khoảng một ngày |

**Khác biệt quan trọng:**

> Component age chủ yếu trả lời: **“Nội dung của version đã cache có thay đổi không?”**
>
> Metadata age trả lời: **“Có thông tin version/package mới hoặc thay đổi metadata nào trên upstream không?”**

Tài liệu Nexus nêu một ngoại lệ cần nhớ: **đối với component metadata, Nexus tôn trọng giá trị lớn hơn giữa Maximum component age và Maximum metadata age trước khi kiểm tra lại**. Vì vậy không nên suy đoán đặt metadata age = `0` luôn khiến **mọi URL metadata** được làm mới ở mỗi lượt đọc nếu component age vẫn cao. Hãy xem đường dẫn và format cụ thể, thử hành vi trên hệ thống đang dùng.

Ví dụ:

| Component age | Metadata age | Nhận xét |
|---|---|---|
| `-1` | `1440` | Phù hợp proxy release bất biến: không revalidate JAR cũ, vẫn định kỳ hỏi version mới |
| `-1` | `0` | Không revalidate component đã cache, nhưng kiểm tra metadata phiên bản mới rất thường xuyên |
| `1440` | `0` | Có thể chưa thấy component metadata cập nhật như mong đợi do quy tắc **lấy tuổi lớn hơn** |
| `60` | `60` | Hạn chế cửa sổ stale khoảng một giờ ở các nhánh cache liên quan |
| `0` | `0` | Tối đa độ mới bằng kiểm tra thường xuyên, nhưng nhiều request và tăng độ trễ |

Đây là mô hình để **lựa chọn và thử nghiệm**, không phải hàm tính thời gian thực một cách tuyệt đối: giá trị `-1` là sentinel (vô hiệu hóa component recheck), không phải một số tuổi âm dùng trực tiếp như phép toán thông thường.

### Ví dụ: phiên bản mới đã phát hành nhưng CI chưa thấy

Giả sử Maven proxy có metadata age = **1440 phút**:

```text
Thứ Hai 08:00  Nexus fetch danh sách version từ upstream: 1.0, 1.1.
Thứ Hai 09:30  Upstream publish version 1.2.
Thứ Hai 10:00  CI yêu cầu metadata qua Nexus.
                  Nexus có thể trả metadata còn hợp lệ (chưa có 1.2).
Thứ Ba 08:05  CI yêu cầu lại metadata qua Nexus.
                  Metadata đã quá tuổi → Nexus có thể revalidate.
                  Nếu upstream truy cập được, version 1.2 sẽ xuất hiện.
```

Không nên kết luận “repository hỏng” chỉ vì version mới chưa hiển thị trong một **cửa sổ metadata cache hợp lệ**. Nếu yêu cầu phát hành nội bộ đòi hỏi thấy ngay, hãy chọn TTL thấp hơn cho proxy nội bộ, hoặc **Invalidate Cache** trên đúng proxy khi cần xử lý một lần. Đồng thời kiểm tra **negative cache** nếu trước đó đã yêu cầu version 1.2 và nhận 404.

Nguồn: [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 5. Negative Cache: Not Found Cache Enabled và TTL

Cache không chỉ giữ artifact **tồn tại**. Khi upstream trả **404 Not Found** cho một đường dẫn hoặc component, Nexus có thể lưu một *negative cache entry*: kết luận “không tìm thấy tại thời điểm kiểm tra” và không hỏi lại remote cho các request tương ứng trong thời hạn cấu hình.

Các thiết lập thường có trong proxy repository:

- **Not Found Cache Enabled**: có bật lưu kết quả không tìm thấy hay không.
- **Not Found Cache TTL**: số phút giữ kết quả 404; **1440 phút (24 giờ)** là mặc định thường gặp.

### Ví dụ thực tế

```text
10:00  CI yêu cầu com.acme:lib:2.0.0 (chưa tồn tại upstream).
       Upstream trả 404; Nexus lưu negative cache.

10:05  Team release publish com.acme:lib:2.0.0 lên upstream.

10:10  CI thử lại chính path cũ.
       Nexus có thể tiếp tục trả 404 theo negative cache.

10:15  Operator Invalidate Cache đúng proxy.
       Negative cache bị xóa.

10:16  CI thử lại và Nexus có thể truy vấn upstream,
       lấy artifact nếu metadata/URL, quyền và upstream đều đúng.
```

Nếu negative TTL = 1440 và không chủ động invalidate, kết quả không tìm thấy có thể tồn tại tới khi TTL hết, **mặc dù artifact đã có trên upstream**.

### Không nhầm với component/metadata age

| Loại cache | Thứ đã biết | Khi nào kiểm tra lại? |
|---|---|---|
| Component | Nội dung **đã có** trong proxy | Theo component age; `-1` có thể không kiểm tra lại bản redeploy |
| Metadata | Thông tin phiên bản/index **đã có** | Theo metadata age và quy tắc format liên quan |
| Negative | Đường dẫn/component **trước đó không tìm thấy** | Theo Not Found Cache TTL hoặc khi invalidate |

**Một điểm quan trọng:** negative cache được thiết kế để giảm số request lặp lại đối với những thứ không tồn tại, giúp tránh rate limiting. Đừng tắt negative cache toàn bộ proxy chỉ để xử lý một version mới phát hành; hãy thử invalidate đúng repository hoặc chọn TTL nhỏ hơn khi upstream nội bộ thực sự cập nhật thường xuyên.

Không giả định mọi lỗi 401, 403, timeout hoặc 5xx đều được lưu như 404. Những lỗi này cần điều tra authentication, proxy networking hoặc trạng thái remote. Nếu Nexus đang **Blocked** hoặc **Auto-blocked**, khả năng lấy nội dung mới từ upstream cũng bị ảnh hưởng dù TTL đã hết.

Nguồn: [How should I configure Proxy Repository Cache setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

## 6. So sánh trong một bảng tổng hợp

| Thuộc tính | Maximum Component Age | Maximum Metadata Age | Not Found Cache TTL |
|---|---|---|---|
| Phạm vi | **Proxy repository** | **Proxy repository** | **Proxy repository** (khi negative cache bật) |
| Lưu điều gì? | Component đã từng tải về | Metadata/index/version list đã tải | Kết luận remote trả 404 |
| Đơn vị | Phút | Phút | Phút |
| Mặc định thường gặp | `1440` | `1440` | `1440` |
| `0` | Kiểm tra component đổi ở mỗi request thích hợp | Kiểm tra metadata thường xuyên | Cần đối chiếu UI/release; dùng disable/invalidate theo cách chính thức nếu cần bỏ negative cache |
| `-1` | Không revalidate component đã cache | Không revalidate metadata để biết version mới | Không giả định cùng ngữ nghĩa với hai trường kia |
| Khi quá tuổi | Revalidate khi có request liên quan | Hỏi lại upstream để cập nhật metadata khi có request liên quan | Cho phép hỏi lại đường dẫn từng 404 |
| Không đồng nghĩa | Xóa component khỏi blob store | Xóa metadata khỏi storage | Xóa artifact thật |
| Tác động nếu quá thấp | Nhiều request, latency, dễ gặp upstream rate limit | Tăng truy vấn upstream, tăng chi phí | Nhiều request 404 lặp lại |
| Tác động nếu quá cao | Chậm thấy bản redeploy cùng version/tag | Chậm thấy version mới | Chậm thấy asset mới từng nhận 404 |

### Quy tắc vận hành

1. **Không dùng cache age làm cleanup policy.** Các trường này quản lý độ mới của dữ liệu proxy, không đặt lịch thu hồi dung lượng.
2. **Không chỉnh cùng lúc cả ba TTL mà không đo baseline.** Khi thay đồng thời, khó xác định nguyên nhân nếu rate limit hoặc độ trễ tăng.
3. **Không dùng `0` cho mọi repository theo mặc định.** Hiệu năng của Nexus phụ thuộc mạnh vào việc giảm request tới upstream.
4. **Không dùng `-1` cho metadata thường xuyên xuất hiện phiên bản mới**, trừ khi đó là nhu cầu cố ý và có cơ chế refresh khác.
5. **Luôn kiểm tra cache ở client và group.** Ngay cả khi Nexus đã refresh, Maven/Gradle/npm/Docker client hoặc group metadata có thể tạo thêm độ trễ quan sát.

## 7. Tác động lên Maven, npm và Docker

### 7.1. Maven và Gradle: release so với snapshot

Với Maven release bất biến (ví dụ `com.acme:orders-sdk:3.2.0`), việc lấy lại cùng JAR chỉ để kiểm tra upstream có ghi đè hay không thường lãng phí. Trong khi đó Maven metadata cho biết **version mới 3.3.0** đã xuất hiện hay chưa.

Một mẫu cấu hình thường phù hợp cho **Maven Central hoặc upstream release bất biến**:

```text
Maximum Component Age = -1
Maximum Metadata Age  = 1440
Not Found Cache TTL   = 1440 (nếu phù hợp)
```

Điều này **không** đồng nghĩa release mới chỉ được xuất hiện đúng mỗi 24 giờ: TTL quyết định tính hợp lệ của dữ liệu cache đã có; nếu một đường dẫn chưa từng được cache và không bị negative cache, request có thể vẫn lấy mới.

Với **Maven snapshot** trên upstream nội bộ thay đổi thường xuyên, metadata age có thể ngắn hơn, chẳng hạn 5–15 phút hoặc `0` trong môi trường nhanh và đủ năng lực. Snapshot có metadata dạng `maven-metadata.xml` ánh xạ version logic `1.0-SNAPSHOT` sang timestamp/build number. Nếu metadata cũ, client có thể tiếp tục sử dụng bản cũ dù bản mới đã được publish.

Nhưng cần tách **hai lớp cache**:

- **Nexus proxy** quyết định revalidate upstream theo cache age.
- **Maven client** có update policy / local repository cache; `mvn -U` giúp kiểm tra lại snapshot và release đang thiếu theo cơ chế Maven, nhưng không bắt Nexus bỏ qua TTL proxy.
- **Gradle client** có cache changing modules; Gradle thường cache các changing dependencies tối đa 24 giờ theo mặc định; `--refresh-dependencies` giúp yêu cầu kiểm tra lại nhưng không ép upstream bỏ qua policy của Nexus.

Ví dụ khi cần xác minh sau khi điều chỉnh Nexus:

```bash
# Maven: kiểm tra lại snapshot/metadata phía client.
mvn -U -B dependency:resolve

# Gradle: yêu cầu làm mới dependency metadata phía client.
./gradlew --refresh-dependencies dependencies \
  --configuration runtimeClasspath
```

Không dùng các lệnh này để chữa lỗi sai URL, thiếu quyền đọc, kho proxy bị Blocked hoặc Nexus negative cache chưa hết hạn. Nếu bạn quản lý client build, đừng bắt tất cả pipeline chạy `-U` hoặc `--refresh-dependencies` vô điều kiện; chúng có thể làm giảm hiệu năng và tăng request.

Nguồn: [Gradle Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html), [Maven Settings Reference](https://maven.apache.org/settings.html).

### 7.2. npm: package metadata và tarball

Trong npm, cần phân biệt:

- Metadata của một package có thể chứa version list và `dist-tags`, như `latest`.
- Nội dung tarball của một version cụ thể có thể được lưu cache như component.

Ví dụ `@acme/ui-kit@2.3.0` đã tồn tại trong tarball cache, nhưng upstream publish `2.4.0` và chuyển `latest` sang `2.4.0`. Nếu metadata age còn hợp lệ, một client hỏi `npm view @acme/ui-kit version` qua Nexus có thể chưa thấy `2.4.0`. Hạ **metadata age** giúp thấy thông tin version mới nhanh hơn; giảm component age trên mọi tarball là một thay đổi khác, thường không cần nếu version là bất biến.

Để thử đường đọc qua repository proxy/group:

```bash
npm view @acme/ui-kit version \
  --registry=https://nexus.example.com/repository/npm-group/

npm view @acme/ui-kit dist-tags \
  --registry=https://nexus.example.com/repository/npm-group/
```

Các lệnh chỉ là minh họa: package `@acme/ui-kit` có thể không tồn tại; lệnh yêu cầu endpoint, quyền và package thực tế. npm client cũng có cơ chế cache riêng, vì vậy khi kết quả không đổi cần phân biệt client/cache CDN, metadata cache ở Nexus và upstream.

**Đừng đổi remote URL của một npm proxy repository đã chạy lâu chỉ để “reset cache”.** Sonatype cảnh báo thay remote URL sau khi tạo có thể dẫn tới 404 khó chẩn đoán; nếu thực sự cần đổi upstream, lập kế hoạch tạo proxy mới và chỉnh group/client theo quy trình phù hợp.

### 7.3. Docker: tag có thể đổi, digest bất biến

Với Docker, một **tag** (ví dụ `myteam/api:latest`) có thể trỏ sang manifest mới; một **digest** xác định nội dung cụ thể. Nếu dự án dùng tag động và cần thấy image mới nhanh, cần lựa chọn thời hạn phù hợp cho các request manifest/metadata của Docker proxy.

```text
Upstream Docker Registry
    app:latest   -> sha256:AAA (09:00)
    app:latest   -> sha256:BBB (10:00)

Nexus Docker proxy
    cache của tag/manifest có thể còn trả AAA
    cho tới lúc có request cần revalidate.
```

Nếu đặt metadata age quá thấp, Nexus có thể gửi nhiều GET tới Docker Hub và bị **HTTP 429 rate limit**, đặc biệt khi nhiều CI runner đồng loạt pull image. Sonatype có hướng dẫn dùng metadata age khoảng `1440` và component age `-1` trong trường hợp cần giảm request tới Docker Hub; cấu hình này phù hợp hơn khi **ưu tiên giới hạn traffic** và sử dụng image/tag ít thay đổi, không phải khi kỳ vọng mọi tag động cập nhật ngay.

Với môi trường production, ưu tiên **pin image bằng digest** để tránh triển khai sai bản do tag thay đổi. Độ mới của tag và khả năng nhận digest mới cần được thử trên chính Docker proxy và client sử dụng.

**Không coi Docker như Maven URL thông thường:** Docker client nói chuyện với Registry API `/v2/` qua hostname/port hoặc path routing được Nexus hỗ trợ, không thể suy từ URL Raw/Maven rồi ghép tên image tùy ý.

Nguồn: [DockerHub and Quay.io returning 429 due to rate limits](https://support.sonatype.com/hc/en-us/articles/32093607704723-DockerHub-and-Quay-io-returning-429-due-to-rate-limits), [Handling request rate limiting from Docker Hub](https://support.sonatype.com/hc/en-us/articles/33993902899731-Handling-request-rate-limiting-from-Docker-Hub).

## 8. Cấu hình và kiểm tra cache trên giao diện Nexus

### 8.1. Thay TTL trong proxy repository

Quy trình tổng quát trên Nexus Repository 3:

1. Truy cập khu vực quản trị **Settings / Repositories** hoặc **Administration → Repositories**, tùy giao diện Classic UI / Nexus One UI và phiên bản.
2. Mở **proxy repository** thực sự truy cập upstream cần kiểm tra, ví dụ `maven-central`. Không sửa `maven-public` group rồi mong TTL của member proxy tự thay đổi.
3. Xem phần **Storage / Cache** (tên mục tùy UI). Tìm **Maximum component age**, **Maximum metadata age**, **Not found cache enabled** và **Not found cache TTL**.
4. Ghi lại giá trị trước thay đổi, remote URL, repository format, trạng thái **Online**, **Blocked / Auto Blocking** nếu có, và danh sách group chứa repository.
5. Chọn giá trị phù hợp, lưu và kiểm tra rằng cấu hình thực tế phản ánh thay đổi.
6. Đo hành vi client và upstream sau thay đổi; không chỉ kiểm tra một ảnh chụp UI.

**Cách chọn nơi sửa:**

- Nếu chỉ Maven Central thiếu version mới: chỉnh **Maven proxy** tương ứng.
- Nếu chỉ npm upstream bị stale metadata: chỉnh **npm proxy** tương ứng.
- Nếu nhiều proxy đồng loạt lỗi kết nối: ngoài TTL, kiểm tra **HTTP outbound proxy toàn instance**, DNS, TLS, authentication và upstream.
- Nếu lỗi chỉ xuất hiện khi đi qua một **group repository**, kiểm tra group member order, quyền, metadata tổng hợp và cache của các member; không mặc định nguyên nhân ở một proxy.

### 8.2. Invalidate Cache: hết hạn hiệu lực, không xóa artifact

Nexus cung cấp action **Invalidate Cache** cho repository. Theo Sonatype, thao tác này:

- Làm **hết hiệu lực** các giá trị tuổi cache của component và metadata, để request thích hợp **kiểm tra lại remote**.
- Xóa **not-found cache entries** được lưu cho repository liên quan.
- **Không xóa binary component đã tải**, và không có nghĩa Nexus tải lại mọi file ngay sau khi bấm nút.
- Với **group repository**, tác động tới các member liên quan và cache metadata tổng hợp của group; do đó bán kính thay đổi rộng hơn invalidate một proxy đơn lẻ.

```mermaid
flowchart TD
    A["Version mới chưa hiện qua Nexus"] --> B{"Upstream thật sự đã có version?"}
    B -->|"Chưa / chưa xác minh"| U["Xác minh upstream, URL và quyền"]
    B -->|"Có"| C{"Từng có 404 cho version/path?"}
    C -->|"Có"| N["Kiểm tra negative cache TTL;<br/>invalidate đúng proxy nếu cần"]
    C -->|"Không / chưa rõ"| M["Kiểm tra metadata age,<br/>component age và trạng thái proxy"]
    N --> E["Thử lại qua Nexus"]
    M --> E
    E --> F{"Kết quả cập nhật?"}
    F -->|"Có"| OK["Kiểm tra client cache và ghi nhận"]
    F -->|"Không"| G["Kiểm tra group, mạng,<br/>auth, blocked, cache phía client"]
```

**Đánh đổi vận hành:** Invalidate Cache có thể khiến những lượt truy cập tiếp theo phải kiểm tra lại upstream, tạo tăng đột biến request và độ trễ. Với Docker Hub hoặc registry công cộng có rate limit, tránh invalidate group lớn hoặc nhiều proxy đồng thời chỉ vì một package. Ưu tiên **đúng proxy bị ảnh hưởng**, ngoài giờ build cao điểm nếu có tác động lớn.

### 8.3. Khi nào không nên Invalidate Cache?

| Tình huống | Invalidate có phù hợp không? | Vì sao |
|---|---|---|
| Upstream vừa publish version mới, proxy còn metadata cũ | **Có thể phù hợp** sau khi xác minh upstream | Ép cache age hết hiệu lực cho lần yêu cầu tiếp theo |
| Request phiên bản mới nhận 404 do negative cache | **Có thể phù hợp** | Xóa bản ghi not-found đã lưu |
| Artifact JAR cũ cần thu hồi dung lượng blob store | **Không** | Cần cleanup policy/tác vụ và compaction theo quy trình |
| CI sai credential, nhận 401/403 | **Không** | TTL không cấp thêm quyền |
| Host upstream không truy cập được, proxy auto-blocked | **Không giải quyết gốc rễ** | Phải xử lý connectivity, TLS, remote health |
| Docker Hub đang trả 429 do rate limit | **Thường không nên** | Có thể làm tăng request và kéo dài sự cố |
| Client tải từ Maven local cache mà không hỏi Nexus | **Không đủ** | Phải kiểm tra client cache/update policy |

Nguồn: [Repository Actions](https://help.sonatype.com/en/repository-actions.html), [How should I configure Proxy Repository Cache setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting).

## 9. Một bài thực hành đo ảnh hưởng của TTL

### 9.1. Điều kiện của lab

Thử trên **một proxy repository kiểm thử**, không tự ý chỉnh proxy production đang phục vụ toàn doanh nghiệp. Cần:

- Nexus Repository 3 và proxy repository tới một upstream mà bạn được phép dùng để tạo version mới, ví dụ hosted Maven nội bộ hoặc test registry.
- Quyền xem/chỉnh cache của proxy và xem log/metrics cần thiết.
- Một component có version có thể kiểm soát, ví dụ `vn.example.lab:cache-demo:1.0.0` và một version mới `1.1.0`.
- Máy thử nghiệm có `curl`; Maven hoặc Gradle nếu muốn xác minh resolution.
- Một **baseline** gồm giá trị TTL, thời gian request, số request tới upstream (nếu có telemetry) và HTTP status trước thay đổi.

**Không dùng Maven Central hoặc Docker Hub làm upstream để thực hành publish version mới.** Các hệ thống công cộng có chính sách riêng và không thuộc quyền quản trị của bạn. Với production, chỉ đo các artifact được phép truy cập và không thử request vô hạn để tạo tải.

### 9.2. Thiết kế thí nghiệm

Giả sử **`cache-demo:1.0.0`** đã có trong proxy cache và bạn điều khiển một upstream riêng:

| Giai đoạn | Component age | Metadata age | Not Found TTL | Thao tác dự kiến |
|---|---|---|---|---|
| A: baseline | `-1` | `1440` | `1440` | Tải component cũ, quan sát cache hit và version list |
| B: version mới | `-1` | `1440` | `1440` | Publish `1.1.0` lên upstream, quan sát client trước khi TTL hết |
| C: metadata refresh | `-1` | `0` | `1440` | Kiểm tra lại version list theo request; ghi số upstream requests |
| D: negative cache | `-1` | `0` | `1440` | Yêu cầu version chưa tồn tại, sau đó publish version đó và quan sát 404 |
| E: invalidate | Giữ nguyên | Giữ nguyên | Giữ nguyên | Invalidate đúng proxy, thử request 404 cũ và metadata |
| F: restore | Giá trị ban đầu | Giá trị ban đầu | Giá trị ban đầu | Đưa cấu hình về baseline và lưu kết quả |

**Lưu ý về phép thử C:** metadata age `0` không bảo đảm mọi asset metadata làm mới ngay trong mọi format, do tương tác với component age đã mô tả. Thử đúng request liên quan và điều chỉnh giả thuyết theo dữ liệu thực. Không coi bảng này là dự báo HTTP request tuyệt đối.

### 9.3. Quan sát trực tiếp một Maven metadata URL

Giả sử remote của proxy đã được cấu hình và Nexus cho đọc URL:

```text
https://nexus.example.com/repository/maven-lab-proxy/vn/example/lab/cache-demo/maven-metadata.xml
```

Tạo các biến thử nghiệm trên Bash:

```bash
export NEXUS_BASE='https://nexus.example.com'
export REPO_NAME='maven-lab-proxy'
export METADATA_PATH='vn/example/lab/cache-demo/maven-metadata.xml'

METADATA_URL="${NEXUS_BASE%/}/repository/${REPO_NAME}/${METADATA_PATH}"

# Với anonymous read, bỏ --user.
# Với private repository, NEXUS_USER và NEXUS_TOKEN phải được cấp từ secret.
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --output /tmp/maven-metadata-from-nexus.xml \
  --write-out 'http=%{http_code} total_time=%{time_total}s\n' \
  "$METADATA_URL"
```

Mở tệp XML vừa lấy và kiểm tra danh sách version hiện có:

```xml
<!-- Đoạn minh họa bên trong maven-metadata.xml, không phải file hoàn chỉnh -->
<versioning>
  <versions>
    <version>1.0.0</version>
    <version>1.1.0</version>
  </versions>
</versioning>
```

**Cách dùng kết quả:**

1. Lần đầu GET có thể khiến Nexus fetch từ upstream và trả lại metadata.
2. Lần thứ hai trong khoảng TTL có thể dùng cache; **thời gian phản hồi ngắn hơn không tự chứng minh cache hit**, vì network, JVM, CDN hoặc upstream khác nhau.
3. Sau khi upstream publish version mới, thử lại và ghi thời gian/vị trí version xuất hiện.
4. Sau Invalidate Cache, thử lại cùng URL và so XML; nếu vẫn cũ, xem cache khác hoặc nguyên nhân upstream.
5. Muốn chứng minh Nexus đã liên hệ upstream, dùng **outbound request log/metrics** hoặc log của upstream do bạn quản lý (đảm bảo không lưu credential vào báo cáo). Không chỉ dựa vào HTTP status client.

Không dùng lệnh trên với metadata path không tồn tại, vì nó sẽ tạo negative cache và làm thay đổi kết quả thí nghiệm. Phải có upstream và artifact phù hợp trước khi thử.

### 9.4. Thí nghiệm với negative cache

1. Chọn tọa độ chưa tồn tại thật ở upstream, ví dụ `cache-demo:1.2.0`.
2. Gửi một request từ client qua Nexus, xác nhận upstream trả 404 (nếu có log).
3. Publish `1.2.0` lên upstream, **không đổi repository URL**.
4. Gửi lại request chính xác và ghi HTTP status: nếu còn 404, xác minh Not Found Cache TTL và cache metadata.
5. Bấm **Invalidate Cache** trên proxy kiểm thử; lặp lại request. Nếu Nexus lấy được nội dung mới, ghi nhận thay đổi.
6. Khôi phục TTL ban đầu và dọn những artifact thử nghiệm bằng cơ chế cleanup được hỗ trợ, không xóa trực tiếp blob files.

Không nên cố tạo 404 ở hàng loạt package có thật trong giờ cao điểm, vì thí nghiệm đó có thể tăng request và gây nhiễu cho phép đo.

## 10. Chọn TTL theo mục tiêu kinh doanh và mức tải

Không có một bộ giá trị đúng cho tất cả proxy. Hãy xác định **SLO độ mới** (cần nhận version mới trong bao lâu), **tính bất biến của upstream**, **độ trễ mạng** và **giới hạn truy vấn**.

| Tình huống | Component age | Metadata age | Negative TTL | Lý do |
|---|---:|---:|---:|---|
| Maven release bất biến qua Internet | `-1` | `1440` | `1440` | Tối ưu lưu lượng; chấp nhận chậm thấy version mới theo metadata |
| Maven release nội bộ, có bản mới vài lần/giờ | `-1` | `5`–`15` hoặc `0` | `5`–`15` tùy tần suất | Nội dung version không đổi, metadata cần cập nhật nhanh |
| Proxy tới snapshot nội bộ thay đổi thường xuyên | Thử `5`–`60` | Thử `5`–`15` | Thử `5`–`15` | Cần thử thực tế metadata timestamp và client cache |
| npm packages bất biến nhưng dist-tags cập nhật | `-1` hoặc TTL dài | Thử `15`–`60` | Theo thời gian xuất bản | Tarball không đổi nhưng thông tin version/tag có thể đổi |
| Docker Hub ở môi trường nhiều CI runner | `-1` cho cached content bất biến | Khoảng `1440` theo hướng dẫn chống rate limit | Cân nhắc `1440` | Giảm request; ưu tiên dùng image digest |
| Lab cần thấy version mới tức thì | `0` nếu có redeploy, hoặc `-1` nếu immutable | `0` | TTL ngắn hoặc invalidate | Có thể tăng traffic, không bê nguyên vào production |

Các giá trị trong bảng là **ví dụ khởi điểm**, không phải mặc định của tất cả repository hoặc cấu hình Sonatype bắt buộc. Đặc biệt Docker tag động, npm metadata và NuGet query cache có thể có cách phân loại/chỉ số TTL bổ sung theo format. Hãy đối chiếu tài liệu và logs của release đang dùng, kiểm thử với workload thật trước khi áp dụng.

### Đánh đổi độ mới và chi phí

Giả sử 100 runner yêu cầu cùng metadata mỗi phút:

```text
Nếu mỗi request buộc phải revalidate (TTL = 0):
  Có thể tạo nhiều upstream requests/round-trips.

Nếu metadata age = 60 phút:
  Nexus có thể phục vụ nhiều request từ cache còn hợp lệ.

Nếu upstream rate limit nghiêm ngặt:
  TTL quá ngắn làm tăng nguy cơ HTTP 429.

Nếu dự án cần phát hành nội bộ tức thì:
  TTL quá dài làm chậm khả năng thấy version mới.
```

Số lượng request thực tế còn tùy tính năng revalidation, concurrent request coalescing, cache theo URL/format, client và remote. Đây chỉ là ví dụ **định tính**, không phải công thức “100 runner = đúng 100 request upstream”.

### Một quy trình quyết định ngắn

```mermaid
flowchart TD
    A["Chọn chính sách cache proxy"] --> B{"Component đã có<br/>có thể bị ghi đè?"}
    B -->|"Không"| C["Component age = -1"]
    B -->|"Có"| D["Component age dương phù hợp<br/>hoặc 0 khi cần kiểm tra liên tục"]
    C --> E{"Cần thấy version mới<br/>trong bao lâu?"}
    D --> E
    E -->|"Ngay / vài phút"| F["Metadata age ngắn hoặc 0<br/>và đo request"]
    E -->|"Độ trễ 1 ngày chấp nhận"| G["Metadata age khoảng 1440"]
    F --> H{"Có nguy cơ negative cache 404?"}
    G --> H
    H -->|"Có"| I["Đặt Not Found TTL theo tốc độ publish<br/>hoặc invalidate đúng proxy khi cần"]
    H -->|"Ít"| J["Giữ negative cache để bảo vệ upstream"]
    I --> K["Đo workload, log, rate limit;<br/>khôi phục nếu bất lợi"]
    J --> K
```

Nếu chưa có dữ liệu về upstream, **giữ cấu hình mặc định, đo hành vi trước** rồi mới chọn TTL. Chỉnh cache theo một sự cố cá biệt mà không quan sát có thể làm tăng chi phí vận hành đáng kể.

## 11. Checklist xử lý sự cố theo triệu chứng

| Triệu chứng | Giả thuyết cần kiểm tra | Hành động phù hợp |
|---|---|---|
| Version mới chưa xuất hiện trong Maven metadata | Metadata age còn hiệu lực, group metadata hoặc upstream chưa publish | Xác minh upstream, metadata cache, group; invalidate đúng proxy nếu cần |
| Component cũ dù upstream đã ghi đè cùng version | Component age `-1` hoặc TTL dài | Xác minh chính sách immutable; nếu redeploy được cho phép, điều chỉnh TTL có kiểm soát |
| Tiếp tục nhận 404 sau khi artifact được publish | Negative cache TTL hoặc URL/permission sai | Kiểm tra path và upstream thật; invalidate đúng proxy khi đã xác minh |
| Build Maven dùng snapshot cũ | Maven local cache, proxy metadata, group, snapshot metadata | Thử `mvn -U`, kiểm tra Nexus Browse và cache proxy |
| Gradle không thấy snapshot mới | Changing dependency cache ở Gradle + proxy metadata | `--refresh-dependencies` để thử client; xem metadata trên Nexus |
| npm `latest` chưa đổi | npm packument/dist-tag metadata còn cache | Xem npm proxy metadata age và registry URL/client cache |
| Docker `latest` vẫn cũ | Tag/manifest caching ở Docker proxy hoặc client | Kiểm tra digest, metadata/component age; dùng digest để pin |
| Docker Hub trả `429 Too Many Requests` | Metadata age quá ngắn, quá nhiều revalidation, không xác thực upstream | Tăng TTL hợp lý, dùng upstream credentials, kiểm tra request rate |
| Proxy `Blocked` hoặc auto-blocked | Remote không truy cập được hoặc health check thất bại | Xử lý mạng/TLS/remote; cached data vẫn có thể được phục vụ |
| GET trả 401/403 | Credential/privilege sai | Xử lý authentication/authorization, không đổi TTL |
| Invalidate xong dung lượng blob store không giảm | Invalidate không xóa content | Dùng cleanup/compaction theo runbook storage |
| Chỉ gặp lỗi qua group | Member order, group metadata, upstream member | Kiểm tra từng member proxy, hosted và group cache |
| Hết TTL nhưng metadata vẫn cũ | Client chưa hỏi Nexus, remote trả dữ liệu cũ, format rule hoặc cache khác | Đo request tới Nexus/upstream, xem CDN và policy đặc thù |

### Quy trình phân tầng để tránh chẩn đoán sai

1. **Client:** URL thực sự gọi vào đâu? Có dùng cache local hoặc lockfile cố định version không? Maven/Gradle/npm/Docker đang yêu cầu **version/digest nào**?
2. **Group:** Có chứa proxy phù hợp không? Hosted được ưu tiên trước proxy? Metadata group có thể chưa được làm mới?
3. **Proxy:** Kiểm tra cấu hình component age, metadata age, negative cache, online/blocked, remote URL và quyền đọc.
4. **Upstream:** Package/version có thật, metadata cập nhật chưa, có trả `404`/`429`/`5xx` hoặc yêu cầu credential không?
5. **Network:** DNS, TLS, corporate HTTP proxy, timeout và các lớp CDN/reverse proxy có tạo cache riêng không?
6. **Bằng chứng:** So kết quả qua client, Nexus proxy và upstream (nếu được phép), đối chiếu request timestamp và outbound request log trước khi quyết định invalidate.

Một lỗi “thấy package cũ” **không tự chứng minh** Maximum metadata age phải giảm. Có thể nguyên nhân là đang dùng khóa version trong lockfile, remote vừa publish nhầm registry, Maven client chưa cập nhật metadata, hoặc Docker tag cố tình giữ nguyên digest.

## 12. Những nhầm lẫn cần tránh

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Component age = -1 sẽ không tải version mới.” | Nó chủ yếu ngăn kiểm tra **component đã cache** có bị redeploy; metadata vẫn có thể cập nhật và version chưa lưu vẫn được tải. |
| “Metadata age = 0 thì chắc chắn mọi metadata cập nhật mỗi lần.” | Nexus có quy tắc metadata theo format và tương tác với component age; cần kiểm chứng URL cụ thể. |
| “Hết TTL là file bị xóa khỏi blob store.” | TTL chỉ tác động điều kiện revalidate, không phải cleanup. |
| “Invalidate Cache xóa mọi JAR/image nên nguy hiểm cho dữ liệu.” | Invalidate chỉ làm cache age hết hiệu lực và xóa not-found cache, không xóa binary đã lưu. |
| “Invalidate group chỉ ảnh hưởng màn hình group.” | Có thể làm mới cache của member proxy và metadata group; bán kính ảnh hưởng rộng. |
| “404 sau khi publish tức là Nexus không có quyền đọc.” | Có thể là negative cache, URL sai, metadata cũ; phải kiểm tra HTTP và quyền riêng. |
| “Muốn thấy bản mới chỉ cần chạy `mvn -U`.” | `-U` tác động Maven client; Nexus proxy và upstream vẫn có cache policy riêng. |
| “Cache càng ngắn thì càng tốt.” | TTL ngắn có thể tăng latency, băng thông, upstream throttling/429. |
| “Docker tag và image digest là một.” | Tag có thể trỏ tới manifest khác; digest định danh nội dung cụ thể. |
| “Đổi TTL trên group sẽ đổi TTL trên proxy member.” | Các trường cache age thuộc từng proxy repository, không phải lựa chọn thay thế của group. |

## 13. Bài tập củng cố

### Tình huống A — Maven release bất biến

Một Maven proxy tới repository công cộng phục vụ 500 CI jobs/ngày. Mỗi release không được redeploy, nhưng upstream phát hành version mới vài lần một ngày. Bạn muốn giảm request kiểm tra JAR cũ mà vẫn cập nhật metadata ít nhất mỗi ngày.

**Hướng trả lời:** Cân nhắc component age = `-1`, metadata age = `1440`; giữ negative cache hợp lý. Thử verify version list và so lượng request trước/sau.

### Tình huống B — Internal snapshot phải thấy trong 5 phút

Một hosted Maven nội bộ phía upstream thường xuyên publish snapshot. Nexus proxy trên mạng nội bộ đang để metadata age = `1440`, CI downstream muốn lấy snapshot mới trong vòng 5 phút.

**Hướng trả lời:** Kiểm tra metadata cache ở Nexus, Maven/Gradle client update policy và negative cache. Đo thử metadata age = `5` hoặc nhỏ hơn tùy hiệu năng; kết quả cần được kiểm chứng trên đúng format và task.

### Tình huống C — Gửi request 404 rồi mới publish

Lúc 09:00 proxy đã cache 404 cho version `2.0.0` với Not Found TTL = `1440`. Lúc 09:05 upstream publish version này; 09:10 CI vẫn lỗi 404.

**Hướng trả lời:** Có thể do **negative cache**. Xác minh upstream thật sự có version và endpoint đúng, sau đó invalidate đúng proxy hoặc chờ TTL; không cần xóa toàn bộ blob store.

### Tình huống D — Docker Hub bắt đầu trả 429

Một nhóm chạy hàng trăm Docker build mỗi ngày, Docker proxy metadata age đang để `0` và đội vận hành liên tục invalidate group vì image tag trễ cập nhật.

**Hướng trả lời:** Giảm revalidation quá mức; tăng metadata TTL phù hợp, dùng credentials hợp lệ cho upstream, pin image bằng digest và chỉ invalidate có mục đích. Đo số request/outbound errors thay vì tiếp tục hạ TTL.

### Tình huống E — Cache hết hạn nhưng file không biến mất

Quản trị viên đặt component age từ 1440 thành 5 phút, sau một giờ dung lượng blob store không giảm.

**Hướng trả lời:** Đúng theo thiết kế; component age không phải chính sách xóa/compact. Muốn giải phóng dung lượng phải dùng cleanup policies và tác vụ storage phù hợp.

### Tình huống F — Snapshot đúng trên proxy nhưng sai trên client

Qua Nexus Browse và HTTP GET đã thấy metadata mới, nhưng Gradle consumer vẫn build với bản snapshot cũ.

**Hướng trả lời:** Kiểm tra Gradle changing dependency cache, dependency locking và configuration resolution; dùng `--refresh-dependencies` cho kiểm thử, không vội thay TTL của Nexus.

## 14. Checklist áp dụng thực tế

### Trước thay đổi

- [ ] Xác định repository **proxy** chính xác và các group đang sử dụng nó.
- [ ] Ghi lại remote URL, repository format, trạng thái Blocked/Online và cấu hình cache hiện tại.
- [ ] Xác minh upstream có component/version/metadata thật; không suy từ kết quả client cũ.
- [ ] Xác định mục tiêu độ mới: metadata mới sau 5 phút, 1 giờ hay 24 giờ.
- [ ] Xác định immutable/redeploy policy và độ nhạy rate limit của upstream.
- [ ] Kiểm tra cache phía client và nguy cơ negative cache 404.

### Khi thay đổi

- [ ] Sửa từng TTL có mục đích, ghi lại trước/sau.
- [ ] Tránh dùng `0`/vô hiệu hóa negative cache toàn hệ thống chỉ vì sự cố nhỏ.
- [ ] Nếu cần invalidate, chọn **đúng proxy**, cân nhắc ảnh hưởng group.
- [ ] Theo dõi HTTP status, độ trễ, request outbound, lỗi 429 và số build thất bại.

### Sau thay đổi

- [ ] Thử resolve/version metadata và tải artifact qua Nexus proxy/group.
- [ ] Xác minh component cũ vẫn đọc được; component mới lấy đúng từ remote.
- [ ] Kiểm tra hiệu quả đối với Maven/Gradle/npm/Docker client tương ứng.
- [ ] Đo request upstream, response time và rate limit trước/sau.
- [ ] Khôi phục cấu hình nếu độ trễ hoặc tải upstream tăng không chấp nhận được.
- [ ] Lưu số đo và quyết định TTL vào runbook của đội vận hành.

### Ghi nhớ cuối bài

**Maximum Component Age** quyết định khi nào cần kiểm tra lại **nội dung đã cache**; **Maximum Metadata Age** quyết định khi nào làm mới **thông tin package/version**; **Negative Cache TTL** xác định thời gian giữ kết luận **không tìm thấy**. Trong Nexus Repository, cache-age expiration và **Invalidate Cache** không phải cơ chế xóa artifact. Hãy chọn TTL theo tính bất biến, nhu cầu độ mới, quy mô CI và hạn mức upstream; điều tra lần lượt client → group → proxy → upstream trước khi can thiệp.

### Tài liệu tham khảo

1. [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): trường Maximum component age, Maximum metadata age, Negative Cache và HTTP settings.
2. [Sonatype Support – How should I configure Proxy Repository Cache setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting): ý nghĩa TTL, giá trị `-1`/`0` và ví dụ theo tính bất biến.
3. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): cơ chế proxy cache và vai trò hosted/group.
4. [Sonatype – Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache, nhóm thành viên và tác động lên binary cache.
5. [Sonatype – Repository Management](https://help.sonatype.com/en/repository-management.html): quản lý repository và member order.
6. [Sonatype Support – Handling request rate limiting from Docker Hub](https://support.sonatype.com/hc/en-us/articles/33993902899731-Handling-request-rate-limiting-from-Docker-Hub): cân nhắc TTL khi Docker upstream trả 429.
7. [Gradle – Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): cache client và changing dependencies.
8. [Apache Maven – Settings Reference](https://maven.apache.org/settings.html): update policy và cấu hình client Maven.
