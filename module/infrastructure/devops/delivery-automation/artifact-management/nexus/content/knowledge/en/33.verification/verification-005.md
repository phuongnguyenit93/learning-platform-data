# Kiểm tra nguồn artifact trong repository group

Repository group trong Sonatype Nexus Repository cho phép client truy cập nhiều repository thành viên thông qua một URL. Khi Maven, npm hoặc Docker lấy artifact qua URL này, Nexus xử lý yêu cầu theo cấu hình group và trả về nội dung từ repository thành viên phù hợp. Vì vậy, nhìn thấy URL của group trong cấu hình client mới chỉ cho biết điểm truy cập; để xác định artifact thực sự được cung cấp từ đâu, cần đối chiếu thứ tự thành viên, sự hiện diện của đúng asset và thông tin repository trong kết quả tìm kiếm.

## Mục tiêu kiểm chứng

Sau khi thực hiện, người vận hành có thể:

- Xác định group repository mà client đang sử dụng và danh sách member theo đúng thứ tự.
- Tìm một artifact cụ thể trong từng repository thành viên bằng tọa độ hoặc đường dẫn chính xác.
- Xác định member dự kiến phục vụ asset khi nhiều member cùng chứa nội dung đó.
- Phân biệt repository thành viên trong Nexus với máy chủ upstream của một proxy repository.
- Lưu lại bằng chứng gồm URL, repository, đường dẫn, checksum và kết quả truy cập.

## 1. Hiểu đường đi của một yêu cầu qua group

Group repository là một điểm truy cập tổng hợp. Nó không tạo thêm một bản sao độc lập của mọi artifact trong các member. Hosted repository lưu artifact do tổ chức phát hành; proxy repository lưu hoặc phục vụ nội dung lấy từ một remote repository; group cung cấp một URL để client truy cập các member đã cấu hình.

Thứ tự member có ý nghĩa đối với việc phân giải asset. Với một đường dẫn asset cụ thể, Nexus xét các member theo thứ tự hiển thị trong cấu hình group và sử dụng member phù hợp đầu tiên có nội dung được yêu cầu. Do đó, nếu cùng một đường dẫn tồn tại trong cả hosted và proxy repository, member đứng trước có thể quyết định phiên bản nội dung mà client nhận được. Thứ tự này cần được kiểm tra trực tiếp trên group đang sử dụng, không suy ra từ tên repository.

Khi kiểm tra, hãy tách ba câu hỏi:

1. **Client gọi URL nào?** Đây thường là URL của group, chẳng hạn `https://nexus.example/repository/maven-public/`.
2. **Member nào trong Nexus cung cấp asset?** Đây là hosted hoặc proxy repository được xác định từ cấu hình group và kết quả tìm kiếm asset.
3. **Nếu member là proxy, nội dung đến từ upstream nào?** Cần xem cấu hình remote URL của proxy. Tên proxy member không phải tên máy chủ upstream.

Ví dụ, client tải qua `maven-public`, Nexus tìm thấy JAR trong `maven-central-proxy`, còn proxy đó được cấu hình lấy dữ liệu từ Maven Central. Trong trường hợp này, group là điểm truy cập của client, `maven-central-proxy` là member cung cấp asset trong Nexus, và Maven Central là upstream của proxy. Ba vai trò này không nên ghi chung thành một nguồn duy nhất.

## 2. Chuẩn bị định danh artifact cần kiểm tra

Trước khi mở giao diện hoặc gọi API, xác định chính xác định dạng và định danh của nội dung. Truy vấn quá rộng dễ trả về nhiều phiên bản hoặc nhiều asset có tên gần giống nhau.

| Định dạng | Thông tin cần chuẩn bị | Ví dụ |
|---|---|---|
| Maven | `groupId`, `artifactId`, `version`, extension và classifier nếu có | `com.acme:payment-core:1.4.2`, file `payment-core-1.4.2.jar` |
| npm | Tên package, phạm vi package nếu có và version | `@acme/payment-core@1.4.2` |
| Docker | Tên image và tag; ưu tiên digest khi cần nhận diện nội dung bất biến | `acme/payment-api:1.4.2`, `sha256:...` |

Với Maven, tọa độ `com.acme:payment-core:1.4.2` tương ứng với đường dẫn thường gặp `com/acme/payment-core/1.4.2/payment-core-1.4.2.jar`. Nếu artifact có classifier, extension khác JAR hoặc là snapshot, phải đưa các thành phần đó vào truy vấn. Với Docker, tag có thể được cập nhật để trỏ tới manifest khác; digest giúp đối chiếu chính xác nội dung đã tải.

Đồng thời ghi lại URL group mà client thực sự cấu hình. Không mặc định rằng một repository có tên `public`, `all` hoặc `group` là group đang được sử dụng. Nếu có nhiều môi trường, cần phân biệt URL development, staging và production.

## 3. Kiểm tra trong giao diện Nexus

Thực hiện bằng tài khoản có quyền xem cấu hình repository và duyệt nội dung. Không cần quyền triển khai artifact để làm bước kiểm chứng đọc.

Lưu ý về phân quyền: quyền được cấp cho group có thể áp dụng cho yêu cầu đi qua group và các member bắc cầu của group. Khi gọi URL trực tiếp của một member hoặc tìm kiếm trực tiếp trong member bằng tài khoản API, tài khoản đó có thể cần quyền đọc riêng trên member. Vì vậy, nếu yêu cầu qua group thành công nhưng truy vấn trực tiếp member bị từ chối, hãy kiểm tra quyền trước khi kết luận asset không tồn tại.

1. Mở **Administration → Repository → Repositories** (tên mục có thể khác đôi chút giữa các phiên bản Nexus Repository).
2. Tìm repository có URL trùng với endpoint client đang gọi. Mở repository và xác nhận loại của nó là **group** cùng định dạng, ví dụ Maven, npm hoặc Docker.
3. Trong phần cấu hình **Members**, ghi lại toàn bộ member theo đúng thứ tự đang hiển thị. Phân biệt member hosted, proxy và group nếu cấu hình có các loại này.
4. Mở chức năng duyệt hoặc tìm kiếm nội dung. Tra cứu artifact bằng tọa độ, tên package, image và version/tag đã chuẩn bị. Nếu cần xác định chính xác nguồn, thực hiện tìm kiếm riêng trên từng member thay vì chỉ tìm qua group.
5. Với mỗi kết quả phù hợp, ghi lại tên repository, đường dẫn asset, kích thước và checksum nếu giao diện cung cấp. Đảm bảo kết quả là đúng file cần kiểm tra, không chỉ là POM, metadata, manifest hoặc một phiên bản có tên tương tự.
6. Nếu member tìm thấy là proxy, mở cấu hình proxy và ghi lại remote URL. Kiểm tra thêm trạng thái kết nối hoặc lỗi truy cập upstream khi kết quả không được tải thành công.

Khi một asset xuất hiện trong nhiều member, đối chiếu thứ tự member của group. Member phù hợp đứng trước là nguồn dự kiến được group chọn cho đường dẫn asset đó. Nếu kết quả tìm kiếm cho thấy nhiều bản có cùng tọa độ nhưng khác checksum, cần ghi nhận cả thứ tự và checksum để giải thích vì sao client có thể nhận nội dung khác nhau.

## 4. Kiểm tra bằng REST API

REST API phù hợp khi cần lưu kết quả kiểm chứng, so sánh nhiều member hoặc lặp lại thao tác trong quy trình vận hành. Dùng tài khoản chỉ có quyền đọc và lấy thông tin xác thực từ biến môi trường hoặc kho bí mật của hệ thống. Không ghi mật khẩu hoặc token trực tiếp vào script được commit.

Trước tiên, liệt kê repository để xác nhận tên, định dạng, loại và URL:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/repositories" \
  | jq -r '.[] | [.name, .format, .type, .url] | @tsv'
```

Danh sách này giúp xác nhận các repository tồn tại và phân biệt `group`, `hosted`, `proxy`. Thứ tự member phải lấy từ cấu hình của group trong giao diện quản trị hoặc nguồn cấu hình được quản lý cho Nexus; không dùng thứ tự của danh sách repository trả về từ API làm thứ tự member.

Với Maven, tìm asset trong từng member bằng endpoint tìm kiếm asset. Thay `maven-releases` lần lượt bằng tên từng member trong group:

```bash
curl --fail --silent --show-error --get \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/search/assets" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "maven.groupId=com.acme" \
  --data-urlencode "maven.artifactId=payment-core" \
  --data-urlencode "maven.baseVersion=1.4.2" \
  --data-urlencode "maven.extension=jar" \
  --data-urlencode "maven.classifier=" \
  | jq '.items[] | {repository, path, downloadUrl, checksum}'
```

Trường `repository` trong mỗi kết quả cho biết repository chứa asset được tìm thấy; `path` giúp kiểm tra đúng đường dẫn; `downloadUrl` là URL tải asset; `checksum` hỗ trợ đối chiếu nội dung. Tên trường checksum hoặc các trường bổ sung có thể thay đổi theo phiên bản và loại repository, vì vậy hãy giữ lại phản hồi API gốc khi cần bằng chứng chi tiết. Nếu phản hồi có `continuationToken`, tiếp tục truy vấn với token đó cho đến khi hết trang; không kết luận rằng chỉ có một kết quả khi chưa đọc hết các trang.

Có thể kiểm tra endpoint group bằng cách yêu cầu đúng đường dẫn asset:

```bash
curl --fail --silent --show-error --output /dev/null \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --write-out 'HTTP %{http_code}\n' \
  "$NEXUS_URL/repository/maven-public/com/acme/payment-core/1.4.2/payment-core-1.4.2.jar"
```

Lệnh trên xác nhận URL group có thể trả về asset và ghi lại mã HTTP. Nó không tự chỉ ra member nào đã cung cấp nội dung. Để xác định member, kết hợp kết quả tìm kiếm riêng trên từng member với thứ tự member đã đọc từ cấu hình group. Có thể tải asset từ URL group và so sánh SHA-256 với các kết quả tải trực tiếp từ member nếu cần kiểm tra nội dung thực tế:

```bash
sha256sum payment-core-1.4.2.jar
```

Với npm hoặc Docker, giữ nguyên phương pháp kiểm chứng: xác nhận URL group mà client sử dụng, tìm package/image và version hoặc digest trong từng member, sau đó đối chiếu thứ tự member. Tên trường tìm kiếm cụ thể phụ thuộc định dạng và phiên bản Nexus; dùng tài liệu REST API được cung cấp trên chính máy chủ Nexus để chọn tham số tương ứng. Không dùng kết quả tìm kiếm theo tên package hoặc tag đơn lẻ làm bằng chứng khi có nhiều phiên bản hoặc manifest.

## 5. Đối chiếu kết quả và xử lý tình huống

| Kết quả quan sát | Cách diễn giải và bước kiểm tra tiếp theo |
|---|---|
| Group trả về asset; chỉ một member chứa đúng đường dẫn | Member đó là ứng viên cung cấp asset. Xác nhận member nằm trong group và định dạng phù hợp. |
| Nhiều member chứa cùng đường dẫn | Đối chiếu thứ tự member. Member phù hợp xuất hiện trước là nguồn dự kiến cho yêu cầu asset đó; ghi lại checksum để phát hiện nội dung trùng đường dẫn nhưng khác dữ liệu. |
| Asset có trong member nhưng group không truy cập được | Kiểm tra member có nằm trong group, trạng thái repository, quyền truy cập, đường dẫn group, content selector và cấu hình định tuyến liên quan. Thử bằng cùng tài khoản và cùng URL client sử dụng. |
| Group trả về `401` hoặc `403` | Kiểm tra thông tin xác thực, quyền đọc group và quyền truy cập nội dung theo chính sách bảo mật của Nexus. Không kết luận artifact không tồn tại chỉ từ lỗi phân quyền. |
| Group trả về `404` và không tìm thấy asset trong member | Xác minh lại tọa độ, version, extension, classifier, tag hoặc digest; kiểm tra group có chứa đúng member và proxy có thể truy cập upstream hay không. |
| Proxy member được tìm thấy nhưng không tải được nội dung | Kiểm tra remote URL, trạng thái upstream, DNS/TLS, proxy mạng, routing rule và chính sách cache của proxy. Phân biệt lỗi upstream với lỗi phân quyền ở group. |
| Kết quả tìm kiếm chưa có asset vừa được tải hoặc vừa được publish | Xác nhận yêu cầu tải đã hoàn tất, kiểm tra lại đường dẫn trực tiếp và tìm kiếm sau một khoảng thời gian ngắn để loại trừ độ trễ cập nhật chỉ mục. |
| Client nhận phiên bản hoặc checksum khác dự kiến | Kiểm tra artifact trùng đường dẫn trong nhiều member, thứ tự member, metadata của định dạng và việc tag hoặc snapshot có thay đổi hay không. |

Đối với Maven, cần chú ý `maven-metadata.xml` và snapshot metadata. Metadata có thể tổng hợp thông tin phiên bản từ các member, vì vậy việc thấy một version trong metadata chưa đủ chứng minh JAR cụ thể được lấy từ member nào. Hãy kiểm tra asset thực tế, bao gồm extension và classifier. Với Docker, tag có thể thay đổi theo thời gian; nếu hai lần pull cho kết quả khác nhau, đối chiếu digest của manifest thay vì chỉ so sánh tên tag.

Khi member được xác định là proxy, kết quả tìm kiếm trong Nexus chứng minh asset hiện diện trong proxy repository. Nó không chứng minh rằng upstream vẫn đang giữ cùng nội dung tại thời điểm kiểm tra. Nếu cần xác minh nguồn gốc xa hơn, đối chiếu remote URL, checksum và chính sách cache; chỉ kết luận về upstream khi có bằng chứng từ hệ thống upstream hoặc quy trình xác minh tương ứng.

## 6. Ví dụ: xác định nguồn của một Maven artifact

Giả sử group `maven-public` có cấu hình member theo thứ tự:

1. `maven-releases` — hosted repository chứa artifact nội bộ.
2. `maven-central-proxy` — proxy repository lấy artifact từ Maven Central.
3. `maven-snapshots` — hosted repository chứa snapshot nội bộ.

Client yêu cầu `com.acme:payment-core:1.4.2` qua URL `maven-public`. Người vận hành tìm chính xác file `com/acme/payment-core/1.4.2/payment-core-1.4.2.jar` trên cả ba member.

- Nếu chỉ `maven-releases` có file, kết quả phù hợp là `maven-releases`.
- Nếu cả `maven-releases` và `maven-central-proxy` đều có file, `maven-releases` đứng trước nên là member dự kiến được group dùng cho asset đó.
- Nếu chỉ `maven-central-proxy` có file, proxy là member dự kiến cung cấp asset. Người vận hành tiếp tục xem remote URL để xác định upstream mà proxy được cấu hình sử dụng.
- Nếu group trả về file nhưng truy vấn tìm kiếm chưa thấy asset trong proxy, hãy kiểm tra lại đường dẫn và chỉ mục sau khi yêu cầu hoàn tất; với proxy, yêu cầu đầu tiên có thể làm nội dung được tải và lưu cache.

Cuối cùng, tải file qua URL group, tính SHA-256 và đối chiếu với file từ member được xác định. Ghi lại thời điểm kiểm tra, tài khoản hoặc vai trò đã dùng, mã HTTP và checksum. Nếu có nhiều member chứa cùng đường dẫn nhưng checksum khác nhau, giữ lại bằng chứng của từng member để hỗ trợ điều tra và quyết định điều chỉnh thứ tự hoặc chính sách phát hành.

## 7. Mẫu ghi nhận kết quả

Một biên bản kiểm chứng nên có các trường sau để người khác có thể lặp lại:

| Trường | Giá trị cần ghi |
|---|---|
| Thời điểm kiểm tra | Ngày giờ và múi giờ thực hiện |
| Định dạng và định danh | Maven coordinates, npm package/version hoặc Docker image/tag/digest |
| Group repository | Tên group và URL client đang sử dụng |
| Thứ tự member | Danh sách member theo thứ tự cấu hình |
| Member có asset | Tên repository, loại hosted/proxy và đường dẫn chính xác |
| Member được group chọn | Member phù hợp đứng trước theo thứ tự group |
| Upstream | Remote URL nếu member được chọn là proxy |
| Kết quả truy cập | URL đã thử, mã HTTP và công cụ/client sử dụng |
| Dấu vân tay nội dung | SHA-256 hoặc digest tương ứng |
| Nhận xét | Trùng asset, khác checksum, lỗi upstream, quyền truy cập hoặc giới hạn kiểm chứng |

Không đưa mật khẩu, token hay thông tin xác thực vào biên bản. Nếu kết quả chưa đủ để xác định member, ghi rõ phần còn thiếu, chẳng hạn chưa đọc được thứ tự member hoặc chưa tìm được asset chính xác. Không thay đổi thứ tự member trong lúc kiểm chứng vì thao tác đó có thể làm thay đổi kết quả phân giải của các client đang sử dụng group.

## Tiêu chí hoàn tất

Việc kiểm chứng được xem là hoàn tất khi đã xác nhận đúng group và URL client gọi, ghi lại thứ tự member, tìm kiếm đúng asset trên từng member liên quan, xác định member phù hợp theo thứ tự group, và lưu bằng chứng về đường dẫn cùng checksum hoặc digest. Nếu member là proxy, cần ghi rõ remote URL và giới hạn của kết luận về upstream. Khi thiếu một trong các bằng chứng này, kết quả phải được đánh dấu là chưa xác định đầy đủ thay vì suy đoán nguồn artifact.
