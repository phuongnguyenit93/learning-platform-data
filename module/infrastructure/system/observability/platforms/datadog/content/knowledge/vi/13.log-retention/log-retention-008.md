# Quyền truy cập archive, historical view và dữ liệu được phục hồi

Một người được xem logs hiện tại không nhất thiết được đọc toàn bộ archive cloud. Một danh tính hệ thống có thể đọc object để phục hồi dữ liệu nhưng không phải tài khoản dùng để người điều tra đăng nhập. Một historical view đã được tạo cũng cần phạm vi truy cập riêng theo cơ chế sản phẩm.

Thiết kế quyền phải tách những lớp đó. Nếu chỉ chia sẻ một link hoặc cấp quyền đọc cả bucket để giải quyết nhanh, phạm vi dữ liệu có thể rộng hơn nhu cầu điều tra ban đầu.

Bài học giải thích quyền trên archive, quyền thực hiện phục hồi và quyền dùng dữ liệu sau phục hồi. Các vai trò trong bài là mô hình trách nhiệm, không phải danh sách tên permission cố định của mọi phiên bản Datadog hoặc cloud provider.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cloud archive, historical view và saved view.
- Tách danh tính hệ thống khỏi người dùng đọc dữ liệu.
- Mô tả các lớp quyền ghi, đọc, giải mã, phục hồi và truy vấn.
- Giới hạn một yêu cầu phục hồi theo mục đích cùng tập dữ liệu.
- Kiểm chứng quyền bằng vai trò và dữ liệu lab phù hợp.
- Hiểu vì sao thu hồi ở một lớp không tự xóa mọi bản sao khác.
- Ghi nhận hoạt động cùng thời gian giữ dữ liệu phục hồi.

Bạn nên biết archive là một đường lưu riêng với index và việc đọc lại phụ thuộc cấu hình cùng khả năng sản phẩm. Không cần tạo tài khoản cloud hoặc thay quyền thật để làm bài tập.

## 2. Ba loại tài sản dễ bị nhầm

| Tài sản | Nội dung hoặc chức năng | Câu hỏi quyền cần trả lời |
| --- | --- | --- |
| Archive cloud | Object chứa dữ liệu đã được lưu theo luồng archive | Danh tính nào được ghi, liệt kê, đọc, giải mã hoặc xóa? |
| Historical view hoặc tập phục hồi | Dữ liệu cũ được đưa vào khả năng tìm theo cơ chế hỗ trợ | Ai được tạo, quản lý và đọc tập đó? |
| Saved view | Cấu hình tìm kiếm hoặc trình bày được lưu | Ai được mở hoặc sửa cấu hình, và có quyền dữ liệu tương ứng không? |

Saved view không tự tạo bản sao dữ liệu. Historical view không tự làm mọi object archive công khai. Archive có dữ liệu không bảo đảm bất kỳ người dùng Datadog nào cũng có thể phục hồi.

Khi dùng từ “có quyền xem”, hãy nói rõ tài sản cùng hành động nào.

## 3. Bản đồ các lớp danh tính

```mermaid
flowchart LR
    U[Người yêu cầu điều tra] --> D[Quyền và phạm vi trong Datadog]
    D --> J[Tác vụ phục hồi được phép]
    J --> S[Danh tính hệ thống đọc archive]
    S --> C[Cloud object storage và khóa]
    C --> H[Tập dữ liệu phục hồi]
    R[Người đọc được cấp phạm vi phù hợp] --> H
```

Sơ đồ là mô hình trách nhiệm. Cơ chế cụ thể phụ thuộc cloud integration và sản phẩm được tổ chức sử dụng.

### Người đọc không nhất thiết cần credential cloud

Nếu hệ thống được thiết kế để Datadog đọc archive bằng một danh tính tích hợp, người điều tra có thể chỉ cần quyền sử dụng chức năng phù hợp trong Datadog.

Không phát key cloud cho mọi người đọc historical view chỉ vì dữ liệu ban đầu nằm trên object storage.

### Quyền cloud có thể là một đường truy cập riêng

Một người có quyền đọc trực tiếp object archive có thể đọc dữ liệu qua công cụ cloud theo phạm vi đó, kể cả khi quyền tìm trong Datadog của họ hẹp hơn.

Vì vậy, chỉ kiểm tra RBAC trong Datadog chưa mô tả toàn bộ quyền trên dữ liệu lưu. Cần quản lý cả hai lớp.

## 4. Phân quyền theo hành động

Những khả năng cần tách trong thiết kế:

```text
Xem metadata cấu hình archive.
Tạo hoặc sửa cấu hình archive.
Ghi dữ liệu vào đích.
Đọc và giải mã dữ liệu đã lưu.
Thực hiện một tác vụ phục hồi.
Quản lý historical view hoặc tập phục hồi.
Truy vấn dữ liệu trong tập phục hồi.
Chia sẻ cấu hình tìm kiếm hoặc bằng chứng được phép.
Đổi lifecycle hoặc xóa object.
```

Không cần mọi người có tất cả những khả năng này. Một người xử lý incident có thể cần đọc dữ liệu đã phục hồi nhưng không cần sửa đích archive hoặc xóa object.

Tên permission, cách ràng buộc archive, role hoặc query phải được kiểm tra theo sản phẩm thực tế. Không suy ra tên quyền chỉ bằng cách đổi một cụm tiếng Việt thành một key API.

## 5. Ma trận trách nhiệm minh họa

| Vai trò logic | Nhu cầu chính | Phạm vi cần kiểm soát |
| --- | --- | --- |
| Người quản lý cấu hình archive | Quản lý đích, filter và cấu hình liên quan | Archive cụ thể, không mặc định mọi dữ liệu cloud |
| Danh tính ghi archive | Ghi object theo đường tích hợp | Đích và prefix được cấp, cùng quyền phụ trợ thật sự cần |
| Danh tính đọc phục hồi | Đọc, liệt kê hoặc giải mã theo cơ chế cần thiết | Archive và khóa phù hợp |
| Người thực hiện phục hồi | Khởi tạo tác vụ cho mục đích được giao | Nguồn, thời gian, filter và mức sử dụng được phép |
| Người đọc historical view | Tìm dữ liệu để điều tra | Tập phục hồi cùng giới hạn dữ liệu được áp dụng |
| Người kiểm tra hoạt động | Xem bằng chứng thay đổi hoặc sử dụng | Những loại sự kiện được hệ thống audit ghi thực tế |
| Người quản lý lifecycle cloud | Điều khiển thời gian giữ hoặc xóa | Tài nguyên cloud thuộc trách nhiệm |

Đây là vai trò thiết kế, không phải những role bắt buộc phải tồn tại với đúng tên. Một tổ chức có thể gộp một số trách nhiệm, nhưng vẫn phải hiểu quyền nào đang được cấp.

## 6. Quyền cloud phải bao phủ đúng tài nguyên và thao tác

Tùy provider, cần kiểm tra những lớp như danh tính, policy tài nguyên, phạm vi đường dẫn và quyền dùng khóa.

Các câu hỏi quan trọng:

- Danh tính nào thực sự được luồng phục hồi sử dụng?
- Có quyền liệt kê đúng phạm vi cần tìm object không?
- Có đọc được object tương ứng không?
- Có dùng được khóa để giải mã không?
- Có điều kiện cross-account, vùng hoặc trạng thái lưu nào ảnh hưởng không?
- Có quyền rộng hơn cần thiết trên những prefix khác không?

Không dùng việc đăng nhập bằng tài khoản cá nhân có quyền rộng để chứng minh danh tính hệ thống đọc được.

### List và read không cùng ý nghĩa

Một quyền có thể cho thấy tên tài nguyên nhưng chưa cho đọc nội dung, hoặc cho đọc một phạm vi object theo cơ chế riêng. Xác nhận những thao tác mà integration thật sự cần.

Tên object, prefix hoặc metadata cũng có thể lộ thông tin về nguồn. Không mặc định mọi metadata archive đều được phép chia sẻ rộng.

### Khóa mã hóa là một ranh giới nữa

Object tồn tại và quyền đọc object đúng chưa đủ nếu danh tính không có quyền khóa tương ứng. Ngược lại, quyền dùng khóa không tự cấp quyền đọc mọi object.

Kiểm tra bằng một dữ liệu lab qua chính đường sử dụng cần bảo đảm.

## 7. Quyền Datadog cần được kiểm tra theo chức năng

Người dùng có thể được xem logs trong một phạm vi hiện tại nhưng không có quyền dùng archive hoặc tạo tập phục hồi. Người quản lý archive cũng không nên được mặc định là người đọc mọi payload.

Khi thiết kế, xác nhận:

```text
Ai được chọn archive nào?
Ai được khởi tạo tác vụ?
Có thể giới hạn tập dữ liệu hoặc query theo cơ chế nào?
Ai được xem historical view được tạo?
Ai được sửa, kết thúc hoặc xóa tài sản tương ứng?
Những quyền dữ liệu hiện có áp dụng ra sao trên tập phục hồi?
```

Nếu dùng restriction query hoặc một chính sách tương đương, kiểm tra nó thực sự áp dụng tới historical dataset theo sản phẩm đang dùng. Không chỉ xác nhận nó hoạt động với một index thông thường rồi suy ra mọi tập dữ liệu có cùng ranh giới.

### Filter tự chọn chưa phải phân quyền

Một view đang mở với `service:checkout-api` không ngăn người có quyền dữ liệu rộng thay query để xem service khác.

Nếu cần giới hạn bắt buộc, phải dùng cơ chế enforce phù hợp. Không gọi một query được lưu hoặc mô tả trong tài liệu là hàng rào truy cập.

## 8. Khoanh phạm vi một yêu cầu phục hồi

Một yêu cầu rõ có thể gồm:

```text
Mục đích: điều tra timeout checkout đã xảy ra.
Nguồn archive: phạm vi đã được xác nhận.
Thời gian sự kiện: mốc tuyệt đối và múi giờ.
Service / env / loại sự kiện cần tìm.
Người cần đọc kết quả.
Thời gian cần sử dụng tập phục hồi.
Điều kiện dữ liệu và giới hạn mức sử dụng.
```

Không chọn cả tháng hoặc cả bucket nếu câu hỏi chỉ cần một khoảng hẹp mà cơ chế hỗ trợ lọc được.

Tuy nhiên, query hẹp trong yêu cầu chưa tự làm quyền của người thực hiện hẹp. Thiết kế vai trò cùng cơ chế tác vụ cần đáp ứng mức kiểm soát mà tổ chức yêu cầu.

### Dữ liệu archive có thể rộng hơn mục đích

Một archive chung có thể chứa checkout và hệ thống định danh. Người được giao điều tra checkout không tự có nhu cầu đọc toàn bộ dữ liệu định danh.

Nếu kiến trúc hiện tại không enforce đủ phạm vi cần thiết, xem cách tách archive, đích, quyền hoặc quy trình sử dụng theo khả năng hỗ trợ. Đừng giải quyết bằng việc cấp cả bucket rồi dặn chỉ dùng một filter.

## 9. Historical view cần một hợp đồng dữ liệu

Khi một tập phục hồi được tạo, ghi:

- Nó đến từ archive nào?
- Khoảng thời gian cùng filter là gì?
- Những nguồn nào có thể có trong tập?
- Người hoặc nhóm nào được đọc?
- Nó được giữ hoặc sẵn cho tìm kiếm trong bao lâu theo cấu hình?
- Khi nào và bằng cơ chế nào kết thúc sử dụng?

Không mặc định quyền hoặc retention của index ban đầu tự được sao chép nguyên vẹn sang mọi tập phục hồi. Kiểm tra hành vi thực tế và những ràng buộc đang được áp dụng.

### Nội dung lịch sử khác schema hiện hành

Dữ liệu có thể mang service, field hoặc format cũ. Không giả định pipeline hiện tại đã tự khôi phục những field từng bị loại trước archive.

Xác nhận cơ chế phục hồi có xử lý lại những bước nào và record cuối trông ra sao. Dùng query phù hợp với hợp đồng dữ liệu thực tế của thời điểm đó.

## 10. Quyền đọc kết quả và quyền quản lý kết quả

Một người cần truy vấn record không nhất thiết cần sửa hoặc xóa historical view. Một người quản lý tác vụ cũng không tự cần xuất mọi dữ liệu ra ngoài.

Chọn quyền theo hành động:

| Hành động | Câu hỏi kiểm soát |
| --- | --- |
| Mở tập phục hồi | Có đúng tập được giao không? |
| Thay query | Có thể nhìn vượt phạm vi bắt buộc không? |
| Xem đầy đủ record | Có những field nhạy cảm nào trong payload? |
| Xuất hoặc sao chép | Có mục đích và nơi lưu được phép không? |
| Chia sẻ link | Người nhận có quyền đúng phạm vi không? |
| Quản lý tập dữ liệu | Có thể ảnh hưởng công việc của người khác không? |

Một link Datadog không tự cấp quyền. Ngược lại, một đường cloud có token truy cập tạm thời nếu được tạo theo cơ chế đó có thể mang khả năng truy cập; cần được quản lý như thông tin cấp quyền tương ứng.

Không đưa token hoặc signed link không cần thiết vào ghi chú dùng chung.

## 11. Thời gian giữ dữ liệu phục hồi là một quyết định riêng

Archive có thể còn dữ liệu lâu hơn thời gian historical view được giữ để tìm. Kết thúc view cũng không mặc định xóa object archive.

Ghi rõ thời gian cần dùng kết quả theo mục đích. Không kéo dài tự động chỉ vì người điều tra chưa đóng một tab.

Các lựa chọn retention hoặc thời gian sẵn phụ thuộc sản phẩm cùng cấu hình. Không dùng một con số mặc định nhớ từ tài liệu cũ làm chính sách hiện tại.

### Thu hồi ở một lớp không đồng nghĩa xóa mọi nơi

| Thay đổi | Điều không nên mặc định |
| --- | --- |
| Thu hồi quyền cloud đọc archive | Mọi dữ liệu đã phục hồi cũng tự mất quyền hoặc bị xóa |
| Thu hồi quyền đọc trong Datadog | Object cloud tự bị xóa |
| Kết thúc hoặc xóa một view | Mọi archive và bản xuất đã biến mất |
| Vô hiệu khóa archive | Những bản sao đã được phục hồi tự không còn truy vấn được |
| Xóa object ở một đích | Mọi index, historical dataset hoặc bản sao khác tự đồng bộ xóa |

Kiểm tra phạm vi áp dụng và vòng đời của từng bản sao. Không dùng một thay đổi quyền như lời khẳng định toàn bộ dữ liệu đã được xóa.

## 12. Tình huống minh họa: điều tra checkout cũ

Một người trực cần xem timeout checkout trong khoảng 09:00–09:15 UTC của một ngày đã xác định. Archive production còn chứa cả logs của hệ thống định danh.

Một thiết kế cần làm rõ:

1. Ai được thực hiện phục hồi từ archive đó theo quyền đã cấp?
2. Query và khoảng thời gian nào giới hạn dữ liệu được tạo?
3. Cơ chế nào giới hạn người đọc vào tập checkout được phép?
4. Danh tính hệ thống có đọc cùng giải mã đúng object không?
5. Người nhận kết quả có cần quyền cloud trực tiếp không?
6. Thời gian sử dụng và cách kết thúc tập phục hồi là gì?
7. Có ghi nhận hoạt động cùng mức sử dụng không?

Nếu người trực chỉ cần đọc kết quả, không tự cấp quyền quản lý toàn archive để tiện mở link.

Nếu sản phẩm hoặc cấu trúc dữ liệu hiện tại không bảo đảm phạm vi checkout theo yêu cầu, cần giải quyết thiết kế đó trước khi coi việc chia sẻ một saved query là đủ kiểm soát.

## 13. Kiểm chứng bằng dữ liệu và vai trò lab

Dùng các tài khoản hoặc vai trò kiểm thử đã được cấp cho mục đích này cùng dữ liệu giả. Không thử vượt quyền trên payload thật của nhóm khác.

Một tập kiểm tra có thể gồm hai nguồn lab:

```text
checkout-lab: được phép cho vai trò người đọc checkout.
identity-lab: dùng để kiểm tra ranh giới theo kế hoạch lab.
```

### Các trường hợp nên có

| Phép thử | Kỳ vọng theo thiết kế |
| --- | --- |
| Danh tính ghi tạo archive ở prefix được cấp | Ghi thành công trong phạm vi |
| Danh tính phục hồi đọc và giải mã object mẫu | Thành công theo quyền cần thiết |
| Người thực hiện tạo tập đúng phạm vi | Đáp ứng chính sách chức năng |
| Người đọc checkout mở dữ liệu được giao | Đọc đúng record cần thiết |
| Vai trò lab không có phạm vi identity thử đường được kiểm tra | Bị giới hạn theo cơ chế đã thiết kế |
| Người chỉ đọc dữ liệu thử sửa cấu hình quản lý | Không có khả năng ngoài vai trò theo kỳ vọng |
| Link mở bởi người nhận phù hợp | Không thay ranh giới quyền đã đặt |

Mỗi kỳ vọng phải đối chiếu với permission thực tế. Đừng dùng một tài khoản admin cho mọi phép thử rồi kết luận ranh giới đã đúng.

### Kiểm tra query có thể sửa

Nếu saved view có filter checkout, thử hành vi được phép trong lab khi query thay đổi. Mục tiêu là xác nhận ranh giới bắt buộc nằm ở quyền dữ liệu, không chỉ ở filter mặc định.

Ghi rõ những điểm không thể enforce bằng cơ chế hiện tại thay vì coi đó là đã đạt.

## 14. Audit và bằng chứng hoạt động

Những hoạt động có thể cần được ghi nhận tùy hệ thống:

- Tạo, sửa hoặc xóa cấu hình archive.
- Thay đổi cloud policy, khóa hoặc lifecycle.
- Khởi tạo tác vụ phục hồi và phạm vi của nó.
- Cấp hoặc thu hồi quyền đọc kết quả.
- Xuất dữ liệu hoặc những thao tác được cơ chế audit hỗ trợ.
- Kết thúc tập phục hồi theo quy trình.

Không mặc định mọi loại thao tác đọc hoặc mọi query đều được audit đầy đủ sẵn. Xác nhận những event hệ thống thật sự ghi, nơi lưu và thời gian còn có thể tra cứu.

Bằng chứng cần giúp trả lời ai làm gì, khi nào, trên phạm vi nào và kết quả ra sao. Không ghi secret hoặc bản sao payload không cần thiết vào audit note.

## 15. Chi phí là một phần của quyền thực thi tác vụ

Một người chỉ đọc historical view có thể không cần khả năng tạo các tác vụ scan hoặc phục hồi phạm vi lớn. Những hành động đó có thể tạo mức sử dụng cloud và Datadog riêng.

Thiết kế quyền cùng phạm vi công việc đã được giao:

```text
Nguồn archive nào được dùng?
Khoảng thời gian và dữ liệu tối đa theo chính sách?
Ai chịu trách nhiệm mức sử dụng?
Có giới hạn hoặc cơ chế theo dõi nào được hỗ trợ?
```

Không dùng quyền tạo tác vụ toàn archive như điều kiện mặc định để đọc một kết quả nhỏ.

Mức giá và cách tính phụ thuộc sản phẩm, provider cùng cấu hình. Dùng dữ liệu sử dụng thực tế và điều khoản hiện hành khi lập kế hoạch; bài không cung cấp công thức hóa đơn.

## 16. Bảng khoanh vùng lỗi truy cập

| Hiện tượng | Lớp cần kiểm tra |
| --- | --- |
| Không thấy chức năng hoặc archive | Organization, site, khả năng sản phẩm và quyền chức năng |
| Chọn được archive nhưng tác vụ không đọc được | Danh tính hệ thống, object scope, trạng thái lưu và khóa |
| Đọc cloud bằng tài khoản cá nhân được, tác vụ vẫn lỗi | Hai đường dùng danh tính hoặc cơ chế khác nhau |
| Tập phục hồi tạo xong nhưng người nhận không thấy | Quyền dữ liệu, phạm vi view, organization và state |
| Người nhận thấy nhiều dữ liệu hơn dự kiến | Ranh giới bắt buộc, quyền rộng hoặc nhầm filter với phân quyền |
| Link mở được nhưng query trống | Thời gian, field lịch sử, phạm vi dữ liệu và quyền |
| Thu hồi cloud key nhưng dữ liệu phục hồi vẫn còn | Các bản sao có vòng đời cùng quyền riêng |
| Không có bằng chứng audit mong muốn | Khả năng ghi event, cấu hình và retention audit |

Xác định lớp trước khi cấp thêm quyền. Một lỗi giải mã không được sửa bằng quyền chỉnh view; một query dùng tên service mới không được sửa bằng quyền đọc cả bucket.

## 17. Quản lý thay đổi và kết thúc điều tra

Khi đổi role, integration hoặc khóa, kiểm tra lại những đường quan trọng bằng phạm vi nhỏ. Một cấu hình từng hoạt động không bảo đảm còn đúng sau thay đổi danh tính.

Khi kết thúc:

- Xác nhận người dùng không còn cần những quyền tạm theo quy trình.
- Kết thúc hoặc quản lý thời gian sẵn của tập phục hồi đúng kế hoạch.
- Ghi kết quả cùng bằng chứng cần giữ.
- Xử lý bản xuất theo chính sách dữ liệu.
- Giữ archive hoặc xóa theo vòng đời đã được xác nhận, không theo việc đóng một incident.

Không xóa bucket hoặc archive dùng chung để dọn một historical view lab. Chỉ thao tác tài nguyên thuộc phạm vi được giao và có hiểu rõ tác động.

## 18. Mẫu ghi nhận quyền và phạm vi

```text
Mục đích điều tra:
Nguồn archive và đích cloud:
Thời gian sự kiện / timezone:
Service / env / query cần dùng:

Người quản lý archive:
Danh tính ghi:
Danh tính đọc và giải mã:
Người được thực hiện phục hồi:
Người được đọc kết quả:
Cơ chế enforce phạm vi:
Quyền không cần cấp:

Historical view hoặc tập phục hồi:
Thời gian sử dụng và kết thúc:
Downstream hoặc bản xuất nếu có:
Bằng chứng audit được hỗ trợ:

Kết quả phép thử được phép:
Kết quả phép thử ranh giới trong lab:
Giới hạn chưa được enforce:
Mốc cần kiểm tra lại:
```

Mẫu không chứa credential hoặc token. Dùng tên vai trò cùng tham chiếu để người có quyền tìm cấu hình.

## 19. Bài tập thực hành tư duy

Một nhóm chia sẻ saved view có filter checkout trên dữ liệu phục hồi từ archive chung. Người nhận có quyền đọc rộng và có thể thay query. Để tiện xử lý, họ còn được gửi key cloud đọc toàn bucket. Khi incident đóng, người tạo xóa saved view và tin rằng mọi quyền cùng dữ liệu đã được thu hồi.

Hãy chỉ ra:

1. Những loại tài sản cùng quyền đang bị trộn?
2. Vì sao filter saved view không giới hạn dữ liệu bắt buộc?
3. Người đọc có cần key cloud trong một mô hình dùng danh tính tích hợp không?
4. Xóa saved view chưa chứng minh những dữ liệu hoặc quyền nào đã kết thúc?
5. Cần tách phạm vi thực hiện phục hồi và phạm vi đọc như thế nào?
6. Những phép thử vai trò lab nào xác nhận ranh giới?
7. Cần ghi nhận hoạt động và vòng đời kết quả ra sao?
8. Nếu kiến trúc không enforce đủ hẹp, cần báo rõ điều gì thay vì coi thao tác chia sẻ đã an toàn theo ý định?

Bài làm đạt yêu cầu khi phân biệt cloud identity, quyền Datadog, cấu hình view và dữ liệu đã được phục hồi.

## 20. Tự kiểm tra

1. Archive, historical view và saved view khác nhau về dữ liệu cùng chức năng như thế nào?
2. Vì sao người đọc kết quả không nhất thiết cần credential cloud?
3. Quyền đọc trực tiếp cloud có thể tạo đường truy cập riêng nào?
4. Filter query khác ranh giới phân quyền bắt buộc ở đâu?
5. Quyền ghi archive chưa chứng minh khả năng đọc, giải mã và phục hồi ra sao?
6. Vì sao retention và quyền của tập phục hồi phải được xác nhận riêng?
7. Thu hồi một lớp quyền không tự xóa hoặc thu hồi mọi bản sao khác như thế nào?
8. Audit cần được kiểm tra về khả năng thực tế thay vì giả định điều gì?
9. Những bằng chứng nào xác nhận đúng người đọc đúng phạm vi dữ liệu lịch sử?

Hãy trả lời bằng danh tính, hành động, tài nguyên và thời gian sử dụng. Quyền archive có giá trị vận hành khi hỗ trợ điều tra cần thiết mà vẫn giữ ranh giới dữ liệu rõ qua cả quá trình lưu và phục hồi.
