# Chẩn đoán Maven metadata hoặc checksum không khớp

Khi Maven không tìm thấy phiên bản mới, chọn sai bản SNAPSHOT hoặc dừng build với thông báo checksum mismatch, nguyên nhân có thể nằm ở metadata, artifact, checksum đi kèm hoặc cache trên đường đi. Trong Sonatype Nexus Repository, cần phân biệt dữ liệu được lưu trong hosted repository, dữ liệu lấy từ upstream qua proxy, metadata được tổng hợp ở group và cache cục bộ của Maven.

Bài học này hướng dẫn cách xác định chính xác tệp bị sai lệch, so sánh nội dung và checksum qua từng endpoint, làm mới cache đúng chỗ và chọn tác vụ sửa chữa phù hợp. Các ví dụ dùng Maven Repository Format của Nexus Repository 3.

Sau bài học, người học có thể:

- Giải thích vai trò của G-level, A-level và V-level metadata trong Maven.
- Phân biệt checksum của metadata với checksum của artifact và nhận biết trường hợp thiếu checksum.
- So sánh tệp được trả về từ Maven client, Nexus group, proxy và upstream.
- Xử lý metadata cũ trong proxy cache, local repository và Maven hosted repository.
- Chọn cách khôi phục phù hợp mà không che giấu lỗi toàn vẹn hoặc làm thay đổi artifact release đã phát hành.

## 1. Metadata và checksum trong Maven

### 1.1. Maven metadata là gì?

Maven sử dụng các tệp XML tên là **maven-metadata.xml** để hỗ trợ khám phá phiên bản và phân giải artifact. Maven tự động tải và xử lý những tệp này; người dùng thường không khai báo chúng như dependency trực tiếp. Một metadata có thể chứa thông tin ở nhiều cấp tọa độ GAV:

| Cấp metadata | Vị trí điển hình | Vai trò |
|---|---|---|
| G-level | Thư mục tương ứng với groupId | Ánh xạ plugin prefix sang artifactId, chủ yếu phục vụ Maven plugin. |
| A-level | Thư mục artifactId | Liệt kê các phiên bản của artifact, cùng thông tin latest, release và lastUpdated. |
| V-level | Thư mục của phiên bản SNAPSHOT cơ sở | Ánh xạ SNAPSHOT sang các tệp có timestamp và build number cụ thể. |

Ví dụ, với tọa độ **com.acme:payment-api:2.4.0**, A-level metadata thường nằm ở:

~~~text
com/acme/payment-api/maven-metadata.xml
~~~

Với phiên bản **2.5-SNAPSHOT**, V-level metadata thường nằm ở:

~~~text
com/acme/payment-api/2.5-SNAPSHOT/maven-metadata.xml
~~~

Maven dùng V-level metadata để tìm tệp có tên dạng timestamp, chẳng hạn **payment-api-2.5-20261130.103015-4.jar**. Nếu metadata trỏ tới build number hoặc timestamp không còn tồn tại, Maven có thể báo thiếu artifact dù thư mục SNAPSHOT vẫn có các tệp khác.

G-level metadata nằm ở đường dẫn groupId và thường liên quan đến việc tìm Maven plugin theo prefix. Khi gặp lỗi không tìm thấy plugin prefix, cần kiểm tra đúng metadata cấp G thay vì chỉ xem danh sách phiên bản ở cấp artifact.

### 1.2. Checksum dùng để làm gì?

Checksum là giá trị băm tính từ byte của một tệp. Maven Resolver có thể lấy checksum từ tệp sidecar nằm cạnh nội dung trong repository, ví dụ:

~~~text
maven-metadata.xml
maven-metadata.xml.sha1
maven-metadata.xml.md5

payment-api-2.4.0.jar
payment-api-2.4.0.jar.sha1
payment-api-2.4.0.jar.md5
~~~

Maven tính lại checksum từ tệp tải về rồi so sánh với giá trị được cung cấp. Nếu hai giá trị khác nhau, nội dung và checksum không mô tả cùng một chuỗi byte. Nếu tệp checksum không tồn tại, Maven có thể cảnh báo hoặc từ chối tùy checksum policy.

Cần phân biệt ba tình huống:

- **Checksum mismatch:** cả tệp và checksum đều có, nhưng giá trị tính lại không trùng.
- **Checksum missing:** tệp tồn tại nhưng sidecar hoặc checksum được kỳ vọng không có.
- **Metadata mismatch:** XML có thể hợp lệ và checksum của XML có thể đúng, nhưng danh sách phiên bản hoặc timestamp trong metadata không khớp với artifact thực tế.

Checksum giúp phát hiện lỗi truyền tải hoặc dữ liệu không đồng nhất. Một checksum được tải từ cùng repository với artifact không tự chứng minh nguồn phát hành đáng tin cậy: bên có thể thay artifact cũng có thể thay checksum. Khi cần xác thực nguồn gốc, kết hợp chữ ký số, provenance hoặc cơ chế trusted checksum phù hợp.

## 2. Nhận diện triệu chứng trước khi sửa

Không nên bắt đầu bằng cách xóa toàn bộ cache. Trước tiên, xác định Maven đang phàn nàn về tệp nào và ở bước nào.

| Triệu chứng | Dấu hiệu thường gặp | Hướng nghi ngờ ban đầu |
|---|---|---|
| Không thấy phiên bản mới | Maven chỉ liệt kê các phiên bản cũ hoặc báo version không tồn tại | A-level metadata cũ, negative cache hoặc local metadata chưa được làm mới. |
| SNAPSHOT resolve sai build | Maven tìm timestamped JAR/POM không tồn tại hoặc dùng build number cũ | V-level metadata cũ hoặc deployment SNAPSHOT chưa hoàn tất. |
| Lỗi checksum của metadata | Log nhắc đến maven-metadata.xml.sha1, .md5 hoặc checksum của metadata | Sidecar metadata không đồng bộ với XML, proxy cache giữ hai phiên bản khác nhau hoặc metadata bị sửa dở. |
| Lỗi checksum của JAR/POM | Log nhắc đến artifact cụ thể và expected/actual checksum | Binary không khớp sidecar, cache cục bộ hỏng, proxy giữ nội dung cũ hoặc upstream đã thay nội dung. |
| Metadata XML không phân tích được | Lỗi parse XML, thiếu thẻ hoặc nội dung trả về không phải XML | Upload gián đoạn, nội dung HTML từ reverse proxy/upstream hoặc metadata bị hỏng. |
| Build máy này lỗi, máy khác chạy | Cùng GAV nhưng kết quả khác nhau | Local repository khác nhau, mirror khác nhau, endpoint khác nhau hoặc thời điểm cache khác nhau. |

Ghi lại tọa độ đầy đủ (**groupId**, **artifactId**, **version**, classifier và extension nếu có), URL repository, tên tệp, thuật toán checksum, thời điểm lỗi và đoạn log liên quan. Với SNAPSHOT, ghi cả base version và timestamp/build number Maven đang cố tải.

## 3. Hiểu đường đi của dữ liệu qua Nexus

Một request có thể đi qua nhiều lớp trước khi đến Maven:

~~~mermaid
flowchart LR
    M["Maven client"] --> L["Local repository .m2"]
    L --> G["Nexus group"]
    G --> H["Hosted repository"]
    G --> P["Nexus proxy"]
    P --> U["Upstream Maven repository"]
~~~

- **Hosted repository** lưu artifact do tổ chức publish. Maven deploy client có thể cập nhật metadata ở đây cùng với artifact.
- **Proxy repository** cache metadata và artifact lấy từ upstream. Nội dung cache có tuổi và được làm mới theo các trường Maximum Metadata Age và Maximum Component Age.
- **Group repository** cung cấp endpoint chung và tổng hợp nội dung từ các thành viên. Thứ tự thành viên ảnh hưởng đến kết quả phân giải và metadata hiệu lực.
- **Local repository** trên máy build lưu artifact và metadata đã tải. Thay đổi ở Nexus không tự xóa bản sao cục bộ này.

Vì vậy, một request qua group trả metadata cũ chưa đủ để kết luận upstream sai. Cần kiểm tra lần lượt endpoint group, từng thành viên proxy/hosted có liên quan và upstream. Nếu gọi trực tiếp proxy cho kết quả mới nhưng group vẫn trả dữ liệu cũ, tập trung vào cache và cấu hình group. Nếu cả proxy lẫn group đều cũ trong khi upstream đã có phiên bản mới, kiểm tra cache metadata và negative cache của proxy.

## 4. Quy trình kiểm tra metadata và checksum

### Bước 1: Lấy đúng URL và tệp đang gây lỗi

Từ log Maven, xác định URL đầy đủ của **maven-metadata.xml**, JAR hoặc POM. Đừng ghép URL từ trí nhớ; đối chiếu mirror trong settings.xml, repository trong POM/profile và URL mà Maven thực sự truy cập.

Ví dụ URL A-level metadata:

~~~text
https://nexus.example.com/repository/maven-public/com/acme/payment-api/maven-metadata.xml
~~~

Nếu build dùng group, giữ nguyên endpoint group trong lần kiểm tra đầu. Sau đó kiểm tra riêng URL proxy hoặc hosted thành viên để xác định lớp nào tạo ra sai lệch.

### Bước 2: Tải metadata và checksum từ cùng endpoint

Dùng curl tải XML và sidecar từ cùng một repository URL:

~~~bash
REPO_URL="https://nexus.example.com/repository/maven-public"
REL_PATH="com/acme/payment-api/maven-metadata.xml"

curl -fsS "$REPO_URL/$REL_PATH" -o /tmp/maven-metadata.xml
curl -fsS "$REPO_URL/$REL_PATH.sha1" -o /tmp/maven-metadata.xml.sha1

cat /tmp/maven-metadata.xml
cat /tmp/maven-metadata.xml.sha1
sha1sum /tmp/maven-metadata.xml
~~~

Đối chiếu phần hash trong sidecar với hash do lệnh **sha1sum** tính. Nếu hệ thống không có sha1sum, có thể dùng **shasum -a 1** trên macOS/Linux hoặc **Get-FileHash -Algorithm SHA1** trong PowerShell.

Nếu request sidecar trả về 404, ghi nhận đây là trường hợp thiếu checksum; không gọi đó là mismatch. Nếu request XML trả về HTML, trang đăng nhập hoặc trang lỗi reverse proxy, cần xử lý endpoint/xác thực trước khi phân tích metadata.

Lặp lại phép kiểm tra với URL proxy trực tiếp, URL group và URL upstream nếu có quyền truy cập. So sánh cả byte của XML lẫn sidecar. Không lấy XML từ group nhưng lấy checksum từ proxy khác để so sánh, vì hai endpoint có thể trả các bản metadata khác nhau.

### Bước 3: Kiểm tra checksum của artifact

Với một JAR cụ thể, tải binary và sidecar từ cùng endpoint:

~~~bash
ARTIFACT_PATH="com/acme/payment-api/2.4.0/payment-api-2.4.0.jar"

curl -fsS "$REPO_URL/$ARTIFACT_PATH" -o /tmp/payment-api-2.4.0.jar
curl -fsS "$REPO_URL/$ARTIFACT_PATH.sha1" -o /tmp/payment-api-2.4.0.jar.sha1

cat /tmp/payment-api-2.4.0.jar.sha1
sha1sum /tmp/payment-api-2.4.0.jar
~~~

Nếu hash tính từ JAR không trùng sidecar, kiểm tra cùng tọa độ trên hosted/proxy/upstream. Nếu checksum trùng ở upstream nhưng khác ở proxy, nghi ngờ cache proxy hoặc dữ liệu được trả về không đồng nhất. Nếu checksum và binary cùng khác giữa các endpoint, xác định endpoint nào là nguồn phát hành có thẩm quyền trước khi sửa.

Với file lớn, có thể tải và so sánh checksum mà không cần mở nội dung. Giữ lại URL, thời gian tải và hash để phục vụ đối soát. Không đưa token hoặc mật khẩu vào lệnh, log hoặc tài liệu chia sẻ.

### Bước 4: Kiểm tra nội dung XML

Nếu checksum XML đúng nhưng Maven vẫn không thấy phiên bản, kiểm tra nội dung XML. Với A-level metadata, tập trung vào:

- groupId và artifactId có đúng tọa độ không.
- Danh sách version có chứa phiên bản cần tìm không.
- latest, release và lastUpdated có phản ánh trạng thái mong đợi không.

Với V-level metadata của SNAPSHOT, kiểm tra:

- snapshot timestamp và buildNumber.
- Các mục snapshotVersions có extension/classifier tương ứng.
- Tên tệp timestamped trong metadata có thực sự tồn tại trên repository không.

Nếu XML không parse được, có ký tự bị cắt hoặc nội dung trả về là HTML/JSON, xác định nguồn tạo nội dung đó. Đừng sửa trực tiếp metadata bằng tay khi chưa biết quy trình publish và trạng thái cache.

### Bước 5: Đối chiếu group và thành viên

Mở Settings → Repositories trong Nexus và xác nhận group chứa đúng Maven hosted/proxy. Kiểm tra thứ tự thành viên, đặc biệt khi cùng một GAV xuất hiện ở nhiều repository. Gọi trực tiếp từng thành viên để xác định nguồn metadata nào đang cung cấp phiên bản hoặc checksum khác biệt.

Đặt hosted repository nội bộ phù hợp ở vị trí ưu tiên theo thiết kế group. Nếu nhiều proxy cùng chứa một tọa độ nhưng trỏ đến các upstream khác nhau, làm rõ nguồn có thẩm quyền và điều chỉnh thành viên hoặc chính sách repository để tránh kết quả không nhất quán.

## 5. Xử lý metadata cũ trong proxy và local cache

### 5.1. Làm mới metadata ở Nexus proxy

Trong cấu hình proxy repository, hai trường quan trọng là:

- **Maximum Metadata Age:** thời gian Nexus sử dụng metadata cache trước khi truy vấn upstream để lấy cập nhật.
- **Maximum Component Age:** thời gian Nexus sử dụng component cache trước khi kiểm tra upstream xem nội dung có thay đổi hay không.

Nexus cũng có **Not Found Cache** (negative cache). Nếu artifact chưa tồn tại tại thời điểm request, proxy có thể cache kết quả 404 trong một khoảng thời gian. Khi phiên bản mới vừa được publish, negative cache có thể khiến client tiếp tục nhận 404 dù upstream đã có artifact.

Để làm mới dữ liệu metadata:

1. Mở Settings → Repositories và chọn Maven proxy liên quan.
2. Xác nhận Remote Storage URL trỏ đúng upstream.
3. Kiểm tra Maximum Metadata Age và trạng thái Not Found Cache.
4. Chọn **Invalidate Cache** trên proxy hoặc group phù hợp.
5. Gửi lại request metadata để Nexus lấy dữ liệu mới theo cache policy.
6. So sánh XML và checksum sau khi cache được làm mới.

Invalidate Cache làm hết hạn cache age để metadata được yêu cầu lại ở lần truy cập tiếp theo và xóa kết quả not-found đã cache. Khi chạy trên group, thao tác này ảnh hưởng tới các repository thành viên và xóa dữ liệu group cache như Maven metadata.

**Invalidate Cache không tải lại binary đã cache và không xóa component khỏi local storage.** Nếu lỗi nằm ở nội dung JAR đã cache, chỉ invalidate metadata sẽ không sửa được binary.

### 5.2. Làm mới local repository của Maven

Maven lưu artifact và metadata trong local repository, mặc định thường là thư mục .m2/repository trong home của người dùng. Nếu chỉ một máy build lỗi, so sánh endpoint và cache với một máy khác trước khi thay đổi Nexus.

Có thể buộc Maven kiểm tra lại metadata của release bị thiếu và SNAPSHOT cập nhật bằng:

~~~bash
mvn -U -X verify
~~~

Tùy updatePolicy, Maven có thể chỉ kiểm tra theo lịch **always**, **daily**, **interval:X** hoặc **never**. Cờ **-U** buộc Maven kiểm tra các release bị thiếu và SNAPSHOT đã cập nhật trên remote repository; nó không tự xóa cache phía Nexus và không bảo đảm proxy bỏ qua Maximum Metadata Age.

Nếu nghi ngờ một thư mục local cụ thể bị hỏng, lưu log cần thiết rồi xóa đúng thư mục tọa độ/phiên bản trong local repository để Maven tải lại. Ví dụ:

~~~bash
rm -rf ~/.m2/repository/com/acme/payment-api/2.4.0
~~~

Không xóa toàn bộ .m2/repository như bước đầu tiên; thao tác đó làm mất cache của mọi dependency và có thể khiến nhiều build phải tải lại. Cũng không dùng việc xóa local cache để che giấu checksum mismatch vẫn tái hiện khi tải trực tiếp từ Nexus.

## 6. Sửa metadata bị hỏng trong Maven hosted repository

Metadata ở hosted repository thường được tạo hoặc cập nhật bởi client thực hiện deploy. Nếu A-level metadata hoặc checksum sidecar đã bị hỏng, trước tiên xác định component nào đã được publish, có upload dở dang hay có quy trình ghi đè release không đúng chính sách.

Nexus Repository có tác vụ **Repair - Rebuild Maven repository metadata (maven-metadata.xml)**. Tác vụ này:

- Tái tạo maven-metadata.xml trong Maven hosted repository.
- Kiểm tra các checksum .md5/.sha1 trong quá trình sửa.
- Có tham số lọc để giới hạn component được xử lý.
- Chỉ nên chạy thủ công khi repository metadata bị hỏng.

Đây là tác vụ Repair, không phải thao tác bảo trì định kỳ. Sonatype khuyến nghị chỉ chạy các tác vụ Repair theo hướng dẫn của nhân viên hỗ trợ Sonatype. Trước khi thực hiện, lưu trạng thái lỗi, xác định phạm vi ảnh hưởng, kiểm tra backup và lên kế hoạch chạy trong cửa sổ bảo trì phù hợp.

Quy trình tham khảo:

1. Xác nhận repository là Maven hosted, không phải proxy.
2. Đối chiếu artifact thực tế với tọa độ và metadata đang được phục vụ.
3. Kiểm tra log deploy và checksum sidecar để xác định component bị ảnh hưởng.
4. Tạo backup theo quy trình vận hành và xin xác nhận trước khi chạy Repair task.
5. Vào System → Tasks, chọn tác vụ Repair - Rebuild Maven repository metadata và cấu hình phạm vi component cần xử lý.
6. Theo dõi trạng thái task và log; sau khi hoàn tất, tải lại metadata và sidecar để kiểm tra hash, XML và danh sách phiên bản.

Không nhầm tác vụ này với **Rebuild repository search index**. Search index phục vụ tìm kiếm/browse; nó không tái tạo maven-metadata.xml. Cũng không dùng tác vụ metadata hosted để sửa cache của proxy. Với proxy, bắt đầu bằng kiểm tra upstream, cache age và Invalidate Cache.

Nếu binary của một release đã publish bị sai, rebuild metadata không sửa được byte của JAR. Không ghi đè release đã phát hành để làm cho checksum khớp. Hãy xác định nguồn phát hành chuẩn, tuân thủ deployment policy và ưu tiên phát hành phiên bản mới. Chỉ xóa component và deploy lại khi quy trình quản trị artifact của tổ chức cho phép, đã đánh giá tác động tới consumer và có kế hoạch khôi phục.

## 7. Kiểm tra riêng với SNAPSHOT

SNAPSHOT có thể được publish nhiều lần dưới cùng base version, ví dụ **2.5-SNAPSHOT**. Maven metadata cấp V ánh xạ base version này tới các tệp timestamped. Vì vậy, metadata có thể thay đổi trong khi base version không đổi.

Khi gặp SNAPSHOT không khớp:

1. Kiểm tra pipeline deploy đã hoàn tất cả POM, JAR, classifier và checksum chưa.
2. Đọc V-level maven-metadata.xml và ghi lại timestamp/buildNumber.
3. Kiểm tra mọi tên tệp được metadata tham chiếu có tồn tại trong repository không.
4. So sánh trực tiếp hosted/proxy/group và upstream.
5. Kiểm tra updatePolicy của Maven và Maximum Metadata Age của Nexus proxy.
6. Làm mới cache có kiểm soát, sau đó chạy Maven với -U để kiểm tra lại SNAPSHOT.

Một pipeline bị ngắt giữa lúc publish có thể để lại tập tệp không đầy đủ. Cần kiểm tra log deploy và trạng thái upload thay vì chỉ xóa metadata. Tránh cho nhiều pipeline đồng thời deploy cùng một SNAPSHOT nếu chúng có thể ghi đè hoặc cập nhật metadata theo thứ tự không xác định.

Đối với release, áp dụng nguyên tắc bất biến: một tọa độ release đã phát hành không nên thay đổi nội dung. Nếu cần sửa lỗi, tạo version mới. SNAPSHOT là luồng phát triển có thể cập nhật; cần cấu hình cache và quy trình deploy phù hợp với tính chất đó.

## 8. Bảng nguyên nhân và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Hành động phù hợp |
|---|---|---|
| Group trả version cũ, proxy trực tiếp trả version mới | Group cache hoặc metadata tổng hợp chưa được làm mới | Kiểm tra group membership, thứ tự thành viên và Invalidate Cache trên group. |
| Proxy trả version cũ, upstream đã có version mới | Maximum Metadata Age hoặc negative cache còn hiệu lực | Kiểm tra cache age, Not Found Cache và Invalidate Cache proxy. |
| XML đúng nhưng .sha1 không khớp | Sidecar cũ, upload không đồng bộ hoặc cache trả hai phiên bản khác nhau | Tải lại XML và sidecar từ cùng endpoint; so sánh proxy, hosted và upstream. |
| JAR không khớp .sha1 trên mọi endpoint | Artifact hoặc checksum ở nguồn phát hành đã sai | Xác minh nguồn chuẩn; kiểm tra pipeline publish; phát hành version mới nếu release bị sai. |
| Chỉ một máy build báo checksum mismatch | Local repository có thể chứa file tải dở hoặc metadata cũ | So sánh endpoint, hash từ Nexus và xóa đúng thư mục tọa độ local sau khi lưu log. |
| SNAPSHOT trỏ đến timestamped file không tồn tại | Metadata V-level cũ hoặc deploy chưa hoàn tất | Kiểm tra log publish, danh sách tệp, cache proxy và updatePolicy. |
| Maven báo checksum missing | Upstream/hosted không có sidecar được kỳ vọng hoặc endpoint chặn request sidecar | Kiểm tra HTTP status của sidecar và chính sách checksum; xử lý nguồn phát hành. |
| Repair metadata hoàn tất nhưng JAR vẫn mismatch | Sai lệch nằm ở binary, không phải maven-metadata.xml | Xác minh checksum của JAR và nguồn artifact; không chạy lặp lại rebuild metadata. |

## 9. Điều chỉnh checksum policy của Maven

Maven cho phép định nghĩa cách xử lý checksum trong repository policy:

- **fail:** dừng phân giải nếu checksum thiếu hoặc không khớp.
- **warn:** tiếp tục nhưng ghi cảnh báo.
- **ignore:** bỏ qua việc kiểm tra checksum.

Ví dụ cấu hình repository trong profile Maven:

~~~xml
<repositories>
  <repository>
    <id>nexus-maven-public</id>
    <url>https://nexus.example.com/repository/maven-public/</url>
    <releases>
      <enabled>true</enabled>
      <checksumPolicy>fail</checksumPolicy>
      <updatePolicy>daily</updatePolicy>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <checksumPolicy>fail</checksumPolicy>
      <updatePolicy>always</updatePolicy>
    </snapshots>
  </repository>
</repositories>
~~~

Trong CI/CD, **fail** giúp pipeline dừng khi checksum không hợp lệ, để đội vận hành điều tra trước khi artifact đi tiếp vào quy trình phát hành. **warn** có thể hữu ích khi đánh giá tác động chuyển đổi chính sách; **ignore** bỏ qua bằng chứng toàn vẹn và không nên dùng như cách khắc phục mismatch.

Checksum policy là quyết định của Maven client đối với dữ liệu tải về. Nó không sửa metadata trong Nexus, không tạo lại checksum sidecar và không thay đổi cache của proxy.

## 10. Phòng ngừa lỗi lặp lại

- Giữ release bất biến; không redeploy cùng tọa độ release với byte khác.
- Để một pipeline có trách nhiệm publish đầy đủ POM, artifact, metadata và checksum; kiểm tra kết quả deploy trước khi thông báo phát hành thành công.
- Tách hosted repository nội bộ và proxy upstream; kiểm tra group membership và thứ tự thành viên để tránh cùng tọa độ có nhiều nguồn không rõ ưu tiên.
- Chọn Maximum Metadata Age và Maximum Component Age theo tần suất cập nhật thực tế; không đặt giá trị quá thấp nếu upstream có giới hạn request.
- Cấu hình updatePolicy phù hợp với release và SNAPSHOT; dùng -U trong bước xác minh khi cần kiểm tra phiên bản mới.
- Theo dõi log Maven, log Nexus và log pipeline deploy; lưu lại URL, tọa độ, hash và thời điểm khi có sự cố.
- Duy trì quy trình backup và kiểm thử phục hồi cho hosted repository; chỉ chạy Repair task khi đã xác định đúng loại dữ liệu và phạm vi hỏng.
- Khi cần xác thực nguồn gốc artifact, bổ sung chữ ký số hoặc provenance. Checksum sidecar đơn lẻ không phải bằng chứng về danh tính nhà phát hành.

## 11. Checklist xử lý sự cố

- [ ] Xác định đúng tệp lỗi: maven-metadata.xml, checksum sidecar, POM hay binary.
- [ ] Ghi lại GAV, classifier/extension, repository URL và log Maven đầy đủ.
- [ ] Phân biệt checksum mismatch, checksum missing và metadata XML sai nội dung.
- [ ] Tải tệp và sidecar từ cùng endpoint, tự tính hash và đối chiếu.
- [ ] So sánh group, từng hosted/proxy member và upstream.
- [ ] Kiểm tra Maven local repository, updatePolicy và tùy chọn -U.
- [ ] Kiểm tra Maximum Metadata Age, Maximum Component Age và negative cache của proxy.
- [ ] Chỉ Invalidate Cache khi cần làm mới metadata/cache; nhớ rằng thao tác này không tải lại binary đã cache.
- [ ] Chỉ dùng Repair - Rebuild Maven repository metadata cho metadata hỏng ở Maven hosted repository và theo hướng dẫn vận hành phù hợp.
- [ ] Xác minh lại metadata, checksum và artifact bằng request thực tế trước khi mở lại pipeline.

## Tài liệu tham khảo

- [Apache Maven: Maven Metadata](https://maven.apache.org/repositories/metadata.html) — G-level, A-level, V-level metadata và cách Maven dùng maven-metadata.xml.
- [Apache Maven: Repository Layout](https://maven.apache.org/repository/layout.html) — đường dẫn artifact, metadata và checksum sidecar theo Maven layout.
- [Apache Maven Resolver: Checksums](https://maven.apache.org/resolver/about-checksums.html) — cơ chế kiểm tra checksum của artifact và metadata, cùng giới hạn về độ tin cậy.
- [Apache Maven: Settings Reference](https://maven.apache.org/settings.html) — checksumPolicy và updatePolicy cho releases/snapshots.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Maximum Metadata Age, Maximum Component Age và Not Found Cache của proxy.
- [Sonatype: Repository Actions](https://help.sonatype.com/en/repository-actions.html) — Invalidate Cache và phạm vi tác động tới group members.
- [Sonatype: Tasks](https://help.sonatype.com/en/tasks.html) — Repair - Rebuild Maven repository metadata và các tác vụ bảo trì liên quan.

