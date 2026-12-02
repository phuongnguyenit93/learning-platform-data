# Kiểm tra repository lồng nhau và tránh cấu hình khó truy vết

Trong Sonatype Nexus Repository, group repository giúp nhiều nhóm build dùng một endpoint ổn định dù quản trị viên bổ sung hoặc thay đổi các repository phía sau. Một group có thể chứa hosted repository, proxy repository và cả group repository khác. Cấu trúc lồng nhau hữu ích khi nhiều nhóm cần dùng chung một tập proxy, nhưng nếu không theo dõi thứ tự thành viên, quyền truy cập và routing rule ở từng proxy, rất khó giải thích vì sao một artifact được trả về, bị chặn hoặc tải chậm.

Bài học này tập trung vào cách lần theo đường đi của một request qua các group lồng nhau, kiểm tra nơi áp dụng routing rule và thiết kế cấu trúc đủ đơn giản để đội vận hành có thể kiểm tra lại.

## 1. Phân biệt repository thành viên và group repository

Nexus Repository có ba loại repository thường gặp:

- **Hosted** lưu artifact do tổ chức phát hành hoặc quản lý trực tiếp. Đây thường là nơi publish các package nội bộ.
- **Proxy** lấy artifact từ một upstream repository và cache nội dung tại Nexus. Ví dụ: proxy Maven Central hoặc npm registry công cộng.
- **Group** kết hợp nhiều repository cùng định dạng dưới một URL. Group không phải nơi lưu trữ artifact độc lập; nó cung cấp một điểm truy cập hợp nhất cho các thành viên.

Group có thể chứa group khác. Ví dụ, một group dành cho CI có thể chứa hosted repository nội bộ và một group tập hợp các nguồn bên ngoài:

```text
maven-ci-release (group)              <- URL mà Maven CI sử dụng
├── maven-releases (hosted)
└── maven-public-upstreams (group)
    ├── maven-central (proxy)
    └── vendor-maven (proxy)
```

Trong ví dụ này, `maven-public-upstreams` gom các nguồn bên ngoài để nhiều group khác có thể tái sử dụng. `maven-ci-release` cung cấp endpoint cuối cùng cho pipeline. Khi cần thay hoặc thêm upstream, quản trị viên có thể cập nhật group thành viên mà không phải đổi URL trong mọi file cấu hình Maven.

Không nên tạo tầng group chỉ để đổi tên một endpoint. Mỗi tầng nên có mục đích dễ giải thích, chẳng hạn gom nguồn công cộng, gom repository của một định dạng hoặc tạo endpoint đọc cho một nhóm người dùng. Giữ cây group nông giúp người trực ca có thể mở rộng cấu hình từ endpoint của client đến các proxy thực tế mà không phải lần qua quá nhiều tầng.

## 2. Hiểu thứ tự tìm artifact trong group

Nexus duyệt các thành viên của group theo thứ tự được cấu hình. Khi tìm thấy artifact phù hợp ở một thành viên, Nexus trả về kết quả đó trước khi xét các thành viên tiếp theo. Thứ tự trong group lồng nhau cũng cần được kiểm tra vì nó ảnh hưởng đến nguồn và metadata mà client nhận được.

Sonatype khuyến nghị đặt hosted repository ở vị trí cao hơn proxy repository. Việc tra cứu hosted thường nhanh hơn vì Nexus không cần kiểm tra upstream. Đồng thời, nếu cùng một tọa độ package tồn tại trong hosted và proxy, thứ tự có thể quyết định phiên bản hoặc nội dung nào được nhìn thấy trước.

Ví dụ, hai nguồn cùng chứa `com.acme:payment-client:2.4.0`:

| Thứ tự thành viên | Kết quả có thể xảy ra |
|---|---|
| `maven-releases` trước `maven-public-upstreams` | Artifact nội bộ trong hosted được trả về trước nếu có bản khớp. |
| `maven-public-upstreams` trước `maven-releases` | Artifact từ proxy có thể được trả về trước, khiến bản nội bộ bị che khuất trong lần phân giải đó. |

Vì vậy, khi pipeline nhận nhầm artifact hoặc metadata, hãy kiểm tra thứ tự thành viên ở mọi group trên đường đi trước khi xóa cache hoặc thay đổi cấu hình client.

Với Maven, nên tách endpoint theo chính sách phát hành, chẳng hạn group dành cho release và group dành cho snapshot. Tránh gom release và snapshot vào một group hỗn hợp nếu quy trình có thể dùng các group riêng; cách này giúp client và quyền publish thể hiện rõ ý định hơn.

## 3. Routing Rule được áp dụng tại proxy repository

Routing Rule giới hạn những đường dẫn request mà một proxy repository được phép truy cập ở upstream. Đây là một cơ chế lọc request của proxy, không phải một danh sách thành viên của group.

Trong Nexus Repository 3:

- Routing Rule chỉ áp dụng cho proxy repository.
- Mỗi proxy repository có thể gắn một rule; cùng một rule có thể được tái sử dụng trên nhiều proxy.
- Rule có hai chế độ `BLOCK` và `ALLOW`. Matcher là biểu thức chính quy theo cú pháp Java.
- Rule được gắn vào proxy cụ thể và vẫn có hiệu lực dù proxy đó nằm trực tiếp trong group hay nằm trong một group lồng nhau.
- Có thể kiểm tra một đường dẫn bằng phần **Test Path** trong trang **Settings → Routing Rules**. Công cụ tự thêm dấu `/` ở đầu đường dẫn kiểm thử.

Ví dụ, một proxy chỉ phục vụ namespace `org.acme.payments` có thể được kiểm tra bằng matcher như sau:

```regex
^/org/acme/payments/.*
```

Đây là ví dụ matcher; cần chọn đúng chế độ `ALLOW` hoặc `BLOCK` theo chính sách của tổ chức và kiểm tra cả đường dẫn cần cho phép lẫn đường dẫn cần chặn. Đừng suy luận rằng group cha sẽ tự áp dụng rule cho tất cả thành viên: hãy mở từng proxy trong cây group và xác nhận rule đang gắn ở đó.

Biểu thức chính quy quá phức tạp có thể tốn tài nguyên và trong trường hợp cực đoan gây rủi ro Regular Expression Denial of Service. Với chính sách cho phép artifact phức tạp, nên cân nhắc Repository Firewall thay vì xây dựng nhiều matcher khó bảo trì. Mỗi rule cần có tên mô tả mục đích, người sở hữu và các đường dẫn kiểm thử đại diện.

## 4. Không nhầm ba lớp định tuyến

Khi điều tra request, cần xác định đúng lớp cấu hình đang tác động:

| Lớp | Câu hỏi cần trả lời | Nơi kiểm tra |
|---|---|---|
| Thành viên và thứ tự của group | Request đi qua những repository nào và theo thứ tự nào? | **Settings → Repositories**, mở group và xem **Member Repositories**. |
| Routing Rule của proxy | Proxy có được phép xử lý đường dẫn artifact này không? | Mở proxy repository để xem rule được gắn; dùng **Settings → Routing Rules → Test Path** để thử matcher. |
| Endpoint theo định dạng | Client đang gọi đúng URL hoặc connector của định dạng đó chưa? | Cấu hình repository và cấu hình client, đặc biệt với Docker. |

Với Docker, Path-Based Routing hoặc connector/port xác định cách Docker client gọi endpoint. Routing Rule lại lọc request path tại proxy. Hai khái niệm này có thể cùng xuất hiện trong một hệ thống nhưng giải quyết hai vấn đề khác nhau. Khi kiểm tra lỗi `docker pull`, cần xác minh URL/connector trước, sau đó mới lần theo group và routing rule của proxy.

Với group npm và Docker, trường **Writable Repository** có thể chỉ định repository nhận request `POST` và `PUT` khi client publish thông qua URL của group. Hãy kiểm tra trường này khi package được publish thành công nhưng xuất hiện trong hosted repository khác với dự kiến. Với Maven, cần xác định rõ endpoint đọc của group và endpoint hosted dùng để deploy release hoặc snapshot.

## 5. Quy trình lần theo một request qua group lồng nhau

Khi một build không tìm thấy artifact, nhận sai phiên bản hoặc tải chậm, hãy thực hiện theo thứ tự sau:

1. **Lấy URL thực tế từ client.** Kiểm tra `settings.xml`, `.npmrc`, cấu hình registry hoặc image reference trong pipeline. Ghi lại định dạng, đường dẫn artifact và danh tính tài khoản dùng để truy cập.
2. **Xác định repository đích.** Trong **Settings → Repositories**, tìm repository có tên tương ứng với endpoint. Xác nhận nó là group, proxy hay hosted và đúng định dạng mà client đang sử dụng.
3. **Mở danh sách thành viên theo đúng thứ tự.** Với mỗi group, ghi lại tên, loại repository và vị trí của từng thành viên. Nếu gặp một group khác, tiếp tục mở group đó cho đến khi gặp các hosted hoặc proxy repository cuối cùng.
4. **Kiểm tra các hosted repository.** Xác nhận artifact có tồn tại ở đó không, tọa độ hoặc namespace có đúng không và version policy có phù hợp không. Kiểm tra khả năng một artifact nội bộ trùng tọa độ với artifact công cộng.
5. **Kiểm tra từng proxy.** Xác nhận Remote Storage URL, trạng thái truy cập upstream và Routing Rule đang gắn. Dùng Test Path với đường dẫn artifact thực tế, rồi thử thêm một đường dẫn hợp lệ và một đường dẫn phải bị chặn.
6. **Kiểm tra quyền trên endpoint mà client gọi.** Quyền cấp cho group có tính kế thừa tới các thành viên khi request đi qua URL của group. Điều đó không tự cấp quyền truy cập trực tiếp vào URL của từng member repository; truy cập trực tiếp cần quyền tương ứng trên repository đó.
7. **Thử lại qua đúng endpoint group.** Dùng cùng đường dẫn, tài khoản và công cụ client như pipeline. Nếu cần cô lập nguyên nhân, quản trị viên có thể kiểm tra từng member endpoint riêng, nhưng phải phân biệt kết quả truy cập trực tiếp với kết quả qua group.
8. **Đối chiếu log và ghi lại đường đi.** So sánh thời điểm request với request log và log của Nexus, ghi lại group đầu vào, các member đã kiểm tra, proxy upstream, rule và kết quả. Không đưa token hoặc mật khẩu vào log chia sẻ hay ticket.

Một bảng kiểm kê ngắn giúp lần theo cấu hình nhất quán giữa các môi trường:

| Group / repository | Loại | Thành viên hoặc Remote Storage | Thứ tự | Routing Rule / ghi chú |
|---|---|---|---:|---|
| `maven-ci-release` | Group | `maven-releases`, `maven-public-upstreams` | 1, 2 | Endpoint Maven CI |
| `maven-releases` | Hosted | — | — | Chỉ nhận release nội bộ |
| `maven-public-upstreams` | Group | `maven-central`, `vendor-maven` | 1, 2 | Group upstream dùng chung |
| `maven-central` | Proxy | URL Maven Central | — | Rule giới hạn namespace nếu cần |
| `vendor-maven` | Proxy | URL upstream của nhà cung cấp | — | Rule riêng cho namespace của vendor |

Sơ đồ dưới đây minh họa nơi cần kiểm tra khi request đi qua group lồng nhau:

```mermaid
flowchart TD
    A[Build client] --> B[maven-ci-release group]
    B -->|Thành viên 1| C[maven-releases hosted]
    B -->|Thành viên 2| D[maven-public-upstreams group]
    D -->|Thành viên 1| E[maven-central proxy]
    D -->|Thành viên 2| F[vendor-maven proxy]
    E --> G[Routing Rule của maven-central]
    F --> H[Routing Rule của vendor-maven]
```

Sơ đồ chỉ thể hiện cấu trúc ví dụ. Thứ tự thực tế phải được đọc từ cấu hình Nexus của môi trường đang gặp lỗi.

## 6. Dấu hiệu cấu hình khó truy vết và cách đơn giản hóa

| Dấu hiệu | Vì sao khó vận hành | Cách xử lý |
|---|---|---|
| Group lồng nhiều tầng nhưng không có mục đích riêng | Người vận hành phải mở nhiều trang mới tìm được proxy cuối cùng. | Gộp các tầng trung gian không tạo ra ranh giới dùng chung hoặc chính sách rõ ràng. |
| Một proxy xuất hiện trong nhiều group với tên group khó hiểu | Thay đổi rule ở proxy có thể ảnh hưởng nhiều endpoint. | Lập danh sách group tham chiếu proxy; đặt tên group theo định dạng và mục đích sử dụng. |
| Nhiều proxy từ xa trong cùng một group | Request có thể phát sinh nhiều lượt kiểm tra upstream và tăng độ trễ. | Chỉ thêm upstream cần thiết; dùng Routing Rule để giới hạn namespace; theo dõi thời gian phản hồi. |
| Hosted và proxy có cùng namespace hoặc tọa độ artifact | Thứ tự thành viên có thể khiến client nhận nội dung ngoài dự kiến. | Đặt hosted phù hợp lên trước, quản lý namespace nội bộ rõ ràng và kiểm tra artifact trùng lặp. |
| Group dùng chung chứa repository riêng tư | Người có quyền đọc group có thể đọc nội dung thành viên qua group endpoint. | Tạo group theo ranh giới quyền truy cập; không đưa repository riêng tư vào group công cộng hoặc group dùng rộng rãi. |
| Routing Rule dùng regex khó hiểu, thiếu test case | Thay đổi nhỏ có thể vô tình chặn hoặc mở rộng namespace. | Dùng matcher ngắn, ghi chú ý định và lưu các đường dẫn kiểm thử cho cả trường hợp cho phép và chặn. |
| Tạo repository riêng cho từng team dù chỉ khác namespace | Số lượng repository tăng nhanh, làm tăng chi phí quản trị và ảnh hưởng hiệu năng. | Cân nhắc một repository dùng chung kết hợp Content Selectors; chỉ tách repository khi cần ranh giới lưu trữ hoặc quyền truy cập riêng. |

Nexus thực hiện request tới các proxy từ xa trong group; số lượng proxy lớn có thể làm tăng độ trễ. Vì vậy, không nên thêm mọi upstream vào một group tổng hợp chỉ để tiện cấu hình. Hãy dùng group theo mục đích, bật HTTPS cho Remote Storage và áp dụng Routing Rule cho proxy bên ngoài để giới hạn request vào các namespace thực sự cần thiết.

## 7. Kiểm soát quyền khi thay đổi thành viên group

Quyền trên group cần được xem là quyết định về khả năng nhìn thấy artifact. Người dùng có quyền trên group có thể truy cập nội dung của các thành viên thông qua endpoint group, kể cả khi họ không có quyền truy cập trực tiếp vào URL của member repository. Vì vậy, thêm một hosted repository riêng tư vào group dùng chung có thể làm lộ nội dung qua group endpoint.

Trước khi thêm hoặc xóa thành viên, hãy xác định:

- Ai có quyền đọc group và ai thực sự cần đọc từng repository thành viên.
- Ai có quyền thêm hoặc sửa thành viên group.
- Repository có chứa package riêng tư, artifact nội bộ hoặc cache của upstream được giới hạn quyền hay không.
- Pipeline nào đang dùng group endpoint và liệu thay đổi có làm thay đổi tập artifact mà pipeline nhìn thấy hay không.

Theo advisory CVE-2026-113368 của Sonatype công bố tháng 11/2026, Nexus Repository 3 từ 3.0.0 đến trước 3.98.0 có lỗi cho phép người dùng có quyền add/edit group thêm member repository mà họ không có quyền read/browse, sau đó đọc nội dung qua group. Sonatype đã sửa lỗi trong 3.98.0. Sau khi nâng cấp, vẫn cần rà soát các group hiện có vì bản sửa không tự loại bỏ thành viên đã được thêm trước đó. Hạn chế quyền add/edit group cho người thực sự tin cậy và kiểm tra các thành viên không phù hợp với quyền truy cập dự kiến.

## 8. Bảng xử lý sự cố thường gặp

| Hiện tượng | Điểm cần kiểm tra trước | Hướng xử lý |
|---|---|---|
| Client không tìm thấy artifact qua group nhưng truy cập một member lại thành công | Member đó có nằm trong group hoặc group con không; nếu member là proxy, Routing Rule có chặn path không. | Kiểm tra cây group và Test Path trên rule của proxy khi có áp dụng. Xác minh lại bằng URL group mà client dùng. |
| Client nhận phiên bản hoặc nội dung không mong muốn | Artifact trùng tọa độ trong hosted và proxy; thứ tự member ở group cha hoặc group con. | Kiểm tra từng nguồn và điều chỉnh thứ tự theo chính sách phân phối artifact. |
| Request chậm khi dùng group | Số lượng proxy từ xa, Remote Storage phản hồi chậm, rule không giới hạn namespace. | Giảm số proxy không cần thiết, đặt hosted có xác suất khớp cao lên trước và dùng Routing Rule phù hợp. |
| Người dùng đọc được package riêng tư qua group nhưng không mở được URL hosted trực tiếp | Quyền đọc group và thành viên của group. | Rà soát thành viên, quyền đọc group và ranh giới group dành cho từng nhóm người dùng. |
| `npm publish` hoặc `docker push` ghi vào repository không mong đợi | Trường Writable Repository của group. | Xác nhận repository nhận `POST`/`PUT`, quyền publish và endpoint client đang dùng. |
| `docker pull` lỗi do URL hoặc đường dẫn | Connector, port hoặc Path-Based Routing của Docker repository. | Đối chiếu cấu hình endpoint của Docker với URL trong pipeline, sau đó kiểm tra group và proxy. |

## 9. Nguyên tắc cấu hình dễ bảo trì

- Mỗi group nên có một mục đích và đối tượng sử dụng được mô tả rõ.
- Giữ cấu trúc lồng nhau nông; đặt tên thể hiện định dạng, môi trường hoặc mục đích như `maven-public-upstreams`, `maven-ci-release`, `npm-team-read`.
- Đặt hosted repository phù hợp trước proxy khi cần ưu tiên artifact nội bộ; xác minh thứ tự ở cả group cha và group con.
- Chỉ đưa proxy cần thiết vào group; dùng HTTPS và Routing Rule để giới hạn namespace được truy cập ở upstream.
- Phân nhóm endpoint đọc và endpoint publish theo khả năng của định dạng; kiểm tra Writable Repository với group npm/Docker.
- Xem việc thêm member là thay đổi quyền truy cập và kiểm tra tác động tới mọi client dùng group đó.
- Lưu sơ đồ group, danh sách member theo thứ tự, routing rule, endpoint client và người sở hữu cùng với tài liệu vận hành.

Một cấu hình tốt phải giúp người vận hành trả lời nhanh bốn câu hỏi: client gọi group nào, group mở rộng thành những repository nào, proxy nào đang xử lý request và chính sách nào quyết định request được phép đi tiếp. Nếu phải dựa vào trí nhớ của một quản trị viên để trả lời, cấu trúc và tài liệu cấu hình cần được đơn giản hóa.

## Tài liệu tham khảo

- [Sonatype: Repository Types](https://help.sonatype.com/en/repository-types.html) — phân biệt hosted, proxy, group; group lồng nhau và thứ tự thành viên.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — cấu hình thành viên group, thứ tự, Writable Repository và các trường theo định dạng.
- [Sonatype: Routing Rules](https://help.sonatype.com/en/routing-rules.html) — chế độ BLOCK/ALLOW, matcher, cách gắn rule vào proxy và kiểm thử đường dẫn.
- [Sonatype: Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — quản lý proxy, hiệu năng group, HTTPS, routing rule và tránh repository sprawl.
- [Sonatype Security Advisory: CVE-2026-113368](https://support.sonatype.com/hc/en-us/articles/56599581299987-CVE-2026-113368-Nexus-Repository-3-Group-Repository-Member-Authorization-Bypass-2026-11-04) — lỗi phân quyền khi thêm member vào group và khuyến nghị nâng cấp, rà soát group hiện có.
