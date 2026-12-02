# Dùng routing rule để giới hạn đường dẫn được lấy từ upstream

Routing rule trong Sonatype Nexus Repository 3 giúp quản trị viên kiểm soát những đường dẫn artifact mà một proxy repository được phép truy cập từ upstream. Nhờ đó, Nexus chỉ truy vấn các namespace cần thiết, giảm những request không liên quan và hạn chế nguy cơ lấy nhầm package công khai trùng tên với package nội bộ.

Bài học này tập trung vào routing rule của Nexus Repository 3. Cần phân biệt cơ chế này với routing của Nexus Repository 2: ở Nexus 3, rule được gắn trực tiếp vào proxy repository và có hiệu lực bất kể proxy đó nằm trong group repository nào.

Sau bài học, người học có thể:

- Giải thích vị trí của routing rule trong luồng truy xuất artifact qua proxy và group repository.
- Chọn mode BLOCK hoặc ALLOW theo chính sách nguồn artifact.
- Viết matcher bằng Java regular expression để giới hạn namespace hoặc đường dẫn.
- Tạo, gắn, kiểm thử và xử lý lỗi routing rule.
- Nhận biết giới hạn của routing rule khi dùng cùng group repository, cache và các cơ chế bảo mật khác.

## 1. Vì sao cần giới hạn đường dẫn từ upstream?

Một proxy repository cung cấp điểm truy cập nội bộ tới repository ở xa. Khi client yêu cầu một component, Nexus kiểm tra nội dung đã có trong proxy hay chưa; nếu cần lấy nội dung từ xa, proxy gửi request tới upstream, lưu nội dung nhận được vào cache và trả kết quả cho client. Cách này tập trung việc truy cập nguồn bên ngoài, giảm tải cho upstream và giúp nhiều máy build dùng chung cache.

Một group repository có thể gom nhiều hosted repository và proxy repository dưới một URL. Ví dụ, group `maven-public` có thể chứa repository hosted `maven-releases` và proxy `maven-central-proxy`. Developer chỉ cần cấu hình Maven trỏ tới group này để truy xuất cả artifact nội bộ lẫn thư viện công khai.

Nếu proxy công khai được phép truy vấn mọi namespace, một rủi ro có thể xuất hiện: tên package nội bộ bị lộ hoặc bị đoán, sau đó một bên khác đăng package trùng tên lên registry công khai. Khi dependency được phân giải qua proxy công khai, build có thể lấy nhầm package cùng tên từ sai nguồn. Đây là một dạng dependency confusion hoặc namespace squatting.

Ví dụ, tổ chức sở hữu artifact nội bộ:

```text
com.acme.platform:common-utils:1.4.0
```

Artifact này phải được lấy từ hosted repository nội bộ. Nếu Maven Central proxy cũng được phép tìm namespace `com.acme.platform`, một package trùng tên được xuất bản trên nguồn công khai có thể trở thành ứng viên không mong muốn. Routing rule cho phép chặn namespace nội bộ tại proxy công khai, để group repository tiếp tục tìm artifact ở hosted repository theo cấu hình thành viên.

Routing rule cũng hữu ích khi một upstream chỉ nên cung cấp một nhóm package cụ thể. Chẳng hạn, proxy của một registry bên thứ ba có thể chỉ được phép truy cập namespace do nhóm dự án sử dụng, thay vì mọi package có trong registry đó.

## 2. Routing rule hoạt động ở đâu?

Trong Nexus Repository 3, routing rule được gắn vào **proxy repository**. Rule kiểm tra request path bằng matcher dạng regular expression trước khi proxy xử lý đường dẫn đó. Có hai mode:

| Mode | Khi matcher khớp request path | Với path không khớp |
|---|---|---|
| `BLOCK` | Chặn request | Rule không chặn path đó |
| `ALLOW` | Cho phép request | Không cho phép path đó qua rule |

Có thể hiểu `BLOCK` là danh sách đường dẫn cần loại trừ, còn `ALLOW` là danh sách đường dẫn được chấp nhận. Chọn mode theo cách tổ chức muốn quản lý namespace:

- Dùng `BLOCK` khi phần lớn nội dung từ upstream được phép, nhưng có một số namespace phải luôn lấy từ nguồn nội bộ.
- Dùng `ALLOW` khi proxy chỉ được phép cung cấp một tập namespace đã xác định và mọi đường dẫn khác cần bị từ chối.

Matcher là Java regular expression và được so khớp với request path. Nó không phải biểu thức tìm theo tên component ở mức khái niệm; người cấu hình cần hiểu đường dẫn thực tế mà format sử dụng. Một matcher đơn giản có thể là:

```regex
.*sonatype.*
```

Đường dẫn kiểm thử trong giao diện có dấu gạch chéo ở đầu. Công cụ Test Path tự thêm dấu `/` này, vì vậy khi viết và kiểm thử regex cần tính đến ký tự đầu đường dẫn.

### Routing rule khi request đi qua group repository

Giả sử group `maven-public` có các thành viên theo thứ tự:

1. `maven-releases` — hosted repository chứa artifact nội bộ.
2. `maven-central-proxy` — proxy repository kết nối Maven Central.

Client gửi request tới URL của `maven-public`. Group tìm artifact trong các thành viên theo cấu hình. Khi request tới `maven-central-proxy`, routing rule gắn trên proxy sẽ quyết định path đó có được proxy truy cập hay không.

Điều này có ba hệ quả vận hành:

- Rule gắn trên proxy có hiệu lực dù proxy được gọi trực tiếp hay được truy cập thông qua một group.
- Nếu một group có nhiều proxy có thể truy cập các upstream khác nhau, rule trên một proxy không tự động áp dụng cho các proxy còn lại.
- Nếu một proxy bị chặn nhưng group còn một proxy khác có thể cung cấp cùng namespace, request vẫn có thể được xử lý qua thành viên còn lại. Cần rà soát toàn bộ proxy có khả năng cung cấp namespace đó.

Vì vậy, đặt hosted repository phù hợp trước các proxy trong group là một thực hành hữu ích: Nexus có cơ hội tìm artifact nội bộ tại nguồn nội bộ trước khi kiểm tra các nguồn bên ngoài. Thứ tự thành viên vẫn có ý nghĩa riêng; routing rule không thay thế việc thiết kế group hợp lý.

## 3. Chọn BLOCK hay ALLOW

### Chặn namespace nội bộ khỏi proxy công khai

Đây là mẫu phù hợp khi tổ chức có một hoặc nhiều namespace nội bộ cần được phục vụ từ hosted repository. Tạo rule ở mode `BLOCK` với matcher khớp namespace nội bộ.

Ví dụ Maven chuyển groupId `com.acme.platform` thành các thư mục `com/acme/platform`. Matcher sau khớp cả đường dẫn namespace và các đường dẫn con:

```regex
^/com/acme/platform(?:/.*)?$
```

Các ví dụ dưới đây minh họa kết quả so khớp:

| Request path | Kết quả matcher | Kết quả với mode BLOCK |
|---|---|---|
| `/com/acme/platform/common-utils/1.4.0/common-utils-1.4.0.pom` | Khớp | Bị chặn tại proxy được gắn rule |
| `/com/acme/platform` | Khớp | Bị chặn tại proxy được gắn rule |
| `/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom` | Không khớp | Rule không chặn |

Trong cấu hình ví dụ, `maven-releases` chứa `com.acme.platform:common-utils:1.4.0`, còn `maven-central-proxy` có rule BLOCK ở trên. Khi client yêu cầu artifact qua group, Nexus có thể lấy artifact từ hosted repository. Proxy công khai không được phép truy cập namespace nội bộ đó. Nếu artifact không tồn tại ở nguồn nội bộ, việc phân giải cần thất bại thay vì tìm một package trùng tên ở upstream công khai.

Đây là một biện pháp giảm nguy cơ dependency confusion. Để đạt hiệu quả, áp dụng chính sách tương ứng cho mọi proxy công khai có thể được dùng để phân giải namespace nội bộ, kể cả proxy nằm trong group khác.

### Chỉ cho phép namespace đã duyệt

Dùng mode `ALLOW` khi proxy cần giới hạn chặt những namespace được lấy từ upstream. Ví dụ, một Maven proxy chỉ được phép cung cấp hai nhóm `org.apache.commons` và `org.slf4j`:

```regex
^/(org/apache/commons|org/slf4j)(?:/.*)?$
```

Với mode ALLOW, request path khớp biểu thức được cho phép; path khác không được phép qua proxy theo rule này. Cách làm này có thể giảm đáng kể phạm vi upstream mà proxy tiếp cận, nhưng cần quy trình cập nhật khi dự án thêm dependency từ namespace mới. Nếu thiếu matcher cho một dependency hợp lệ, build có thể không tải được component.

Không nên chọn ALLOW chỉ vì nó có vẻ chặt chẽ hơn. Hãy cân nhắc khả năng duy trì danh sách namespace, số lượng dependency và mức độ thay đổi của dự án. BLOCK thường thuận tiện hơn khi cần loại trừ một số namespace riêng tư khỏi các proxy công khai; ALLOW phù hợp khi danh sách nguồn được phép có phạm vi nhỏ và ổn định.

## 4. Tạo và áp dụng routing rule

Người thực hiện cần quyền `nx-all` để xem hoặc thay đổi routing rule. Trước khi cấu hình, xác định proxy repository cần kiểm soát, URL upstream, các namespace được phép hoặc cần chặn, và các group repository đang sử dụng proxy đó.

Thực hiện trên giao diện Nexus Repository:

1. Mở **Settings → Routing Rules**.
2. Chọn tạo routing rule mới.
3. Đặt tên dễ nhận biết, ví dụ `block-acme-private-on-public-maven`.
4. Chọn mode `BLOCK` hoặc `ALLOW` theo chính sách.
5. Thêm matcher Java regular expression. Giữ biểu thức tập trung vào namespace hoặc path cần quản lý.
6. Dùng phần **Test Path** để thử cả đường dẫn dự kiến khớp và đường dẫn cần đi qua.
7. Lưu routing rule sau khi các kết quả kiểm thử đúng với mong đợi.

Tiếp theo, gắn rule vào proxy repository:

1. Mở **Settings → Repositories**.
2. Chọn proxy repository cần chỉnh sửa.
3. Mở trang Edit của repository.
4. Trong trường **Routing Rule**, chọn rule vừa tạo.
5. Lưu cấu hình proxy repository.

Một proxy repository chỉ nhận tối đa một routing rule tại một thời điểm. Một rule có thể được dùng lại trên nhiều proxy repository. Nếu một proxy cần nhiều điều kiện, hãy thiết kế các matcher trong cùng rule để thể hiện đầy đủ chính sách, sau đó kiểm thử tập hợp các trường hợp cần thiết.

## 5. Viết matcher an toàn và dễ bảo trì

Chất lượng matcher quyết định routing rule có chặn đúng namespace hay vô tình ảnh hưởng dependency hợp lệ. Một số nguyên tắc giúp giảm lỗi:

**Neo biểu thức vào đầu và cuối path.** Dùng `^` và `$` để mô tả rõ phạm vi khớp. Ví dụ:

```regex
^/com/acme/platform(?:/.*)?$
```

Biểu thức này giới hạn match vào namespace `com/acme/platform` và các path con. Một biểu thức rộng như `.*acme.*` có thể khớp những path không thuộc namespace dự kiến.

**Kiểm tra cấu trúc path theo format.** Maven biểu diễn groupId bằng các thư mục phân tách bởi dấu gạch chéo. npm có thể dùng scope và mã hóa ký tự trong URL; Docker registry có các request path cho manifest và blob. Không nên lấy một regex Maven rồi áp dụng nguyên trạng cho npm hoặc Docker. Hãy dùng path thực tế của request trong log hoặc dữ liệu kiểm thử tương ứng với format.

**Bao gồm các trường hợp biên.** Với mỗi matcher, kiểm tra ít nhất: path ở đúng namespace, path con, namespace gần giống nhưng không thuộc phạm vi, phiên bản khác nhau và metadata path nếu format sử dụng metadata riêng. Nếu biểu thức chỉ nhắm một component hoặc một phiên bản, cần kiểm tra cả metadata mà client cần để tìm phiên bản đó.

**Giữ regex đơn giản.** Sonatype cảnh báo regular expression có thể tốn tài nguyên đánh giá và biểu thức phức tạp có thể dẫn tới Regular Expression Denial of Service (ReDoS). Tránh các cấu trúc lặp lồng nhau khó kiểm soát và các wildcard quá rộng. Với nhu cầu quản lý chính sách component phức tạp, cân nhắc Sonatype Repository Firewall thay vì cố giải quyết mọi điều kiện bằng regex.

**Kiểm thử trước khi gắn vào proxy đang phục vụ build.** Test Path cho biết một path cụ thể sẽ được rule cho phép hay chặn. Hãy thử cả path phải bị chặn lẫn path phải đi qua. Test Path kiểm tra quyết định của matcher; nó không xác nhận artifact thực sự tồn tại ở upstream hay client có đủ quyền tải artifact.

## 6. Kiểm chứng sau khi áp dụng

Sau khi lưu cấu hình, kiểm chứng bằng request thực tế qua endpoint của group mà developer và CI đang dùng. Dùng một artifact thuộc namespace bị chặn và một artifact công khai được phép. Xác nhận kết quả ở cả hai tình huống:

- Artifact nội bộ được tìm thấy trong hosted repository và không bị lấy từ proxy công khai.
- Dependency công khai hợp lệ vẫn được phân giải qua proxy.
- Các group repository khác sử dụng cùng proxy vẫn có hành vi mong muốn.
- Các proxy khác có thể cung cấp cùng namespace đã được rà soát và gắn rule tương ứng.

Nếu có thể, kiểm tra log request của Nexus và log upstream để xác nhận proxy không gửi request cho path cần chặn. Thực hiện thử nghiệm từ môi trường CI hoặc máy phát triển có cấu hình repository giống môi trường thực tế; kiểm tra riêng endpoint của proxy và group nếu cả hai đều được sử dụng.

Cần nhớ rằng routing rule kiểm soát path qua proxy được gắn rule. Nó không xóa artifact đã được lưu trong repository, không thay thế cleanup policy và không tự sắp xếp lại thành viên group. Hãy quản lý cache, vòng đời artifact và thứ tự group bằng các cấu hình tương ứng.

## 7. Xử lý các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Dependency hợp lệ bị chặn | Matcher quá rộng, chọn nhầm mode hoặc path của format khác với dự kiến | Dùng Test Path với path thực tế; thu hẹp regex; kiểm tra lại BLOCK/ALLOW |
| Namespace nội bộ vẫn được lấy từ nguồn công khai | Rule chưa gắn vào proxy đang phục vụ request, matcher không khớp hoặc còn proxy khác cung cấp namespace | Xác định proxy thực sự xử lý request; kiểm tra rule trên mọi proxy trong các group liên quan |
| ALLOW làm build thất bại sau khi thêm dependency | Namespace mới chưa nằm trong tập matcher | Xác định path của dependency mới, cập nhật matcher và kiểm thử cả path cũ lẫn mới |
| Test Path đúng nhưng request thực tế khác kết quả mong đợi | Path thử không phản ánh URL thực tế của format hoặc client gọi một repository khác | Đối chiếu request path và repository endpoint trong log; kiểm thử lại với đúng path |
| Không xóa được routing rule | Rule vẫn đang được gắn vào một hoặc nhiều proxy repository | Gỡ rule khỏi các proxy đang dùng, lưu cấu hình rồi mới xóa |
| Request vẫn chậm dù đã có routing rule | Group có nhiều proxy, proxy từ xa phản hồi chậm hoặc matcher quá phức tạp | Rà soát thành viên và thứ tự group; bỏ proxy không cần thiết; đơn giản hóa regex và kiểm tra tình trạng upstream |

## 8. Những giới hạn cần phân biệt

Routing rule của Nexus Repository 3 không phải cơ chế phân quyền người dùng. Rule không xác định user hoặc role nào được đọc artifact; nó kiểm soát đường dẫn mà proxy repository được phép xử lý. Nếu cần giới hạn nội dung người dùng có thể đọc trong repository, hãy xem **Content Selectors** kết hợp privilege và role.

Routing rule cũng không thay thế chính sách đánh giá rủi ro component. Nó có thể giới hạn namespace và nguồn truy xuất, nhưng không tự phân tích lỗ hổng, giấy phép hay hành vi độc hại của từng component. Với chính sách thành phần phức tạp, sử dụng khả năng phù hợp của Repository Firewall.

Cuối cùng, không nhầm routing rule của Nexus Repository 3 với cơ chế route của Nexus Repository 2. Nexus 3 áp dụng rule trên proxy repository; rule có tác dụng dù proxy nằm trong group nào, chỉ áp dụng cho proxy và không có automatic routing rules như cách gọi ở Nexus 2. Khi nâng cấp hoặc di chuyển từ Nexus 2, cần thiết kế và tạo lại routing rule theo mô hình Nexus 3 thay vì giả định cấu hình cũ được chuyển đổi nguyên trạng.

## 9. Tài liệu tham khảo

- [Sonatype: Routing Rules](https://help.sonatype.com/en/routing-rules.html) — mode BLOCK/ALLOW, matcher, gắn rule vào proxy, kiểm thử và khác biệt giữa Nexus Repository 2 và 3.
- [Sonatype: Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html) — luồng proxy, vai trò routing rule, group repository và thực hành quản lý proxy.
- [Sonatype: Content Selectors](https://help.sonatype.com/en/content-selectors.html) — phân biệt lọc nội dung người dùng được phép truy cập với routing rule kiểm soát proxy.
- [Sonatype: Repository Types](https://help.sonatype.com/en/repository-types.html) — đặc điểm của hosted, proxy và group repository.

