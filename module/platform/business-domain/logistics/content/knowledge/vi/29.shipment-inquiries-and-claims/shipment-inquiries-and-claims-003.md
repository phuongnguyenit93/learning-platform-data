# Tập hợp nhật ký quét, bảng kê, bằng chứng giao nhận và chứng từ tiền

> **Trọng tâm bài học:** Tập hợp chứng cứ theo đúng kiện, lần giao và chặng tiền để trả lời một vụ tra soát từ nguồn gốc đến nhận định có thể kiểm tra lại. **Nguyên tắc cốt lõi:** Mỗi nguồn chỉ chứng minh phạm vi nó thực sự xác nhận; không lấy trạng thái toàn đơn, dòng quét đến cuối hoặc một chứng từ tổng thay cho chuỗi bàn giao hàng và tiền.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và lần bàn giao khi liên kết chứng cứ.
- Lập sổ chứng cứ có tham chiếu nguồn, phiên bản, phạm vi và hai trục thời gian để tái dựng diễn biến.
- Kiểm chứng giá trị của quét mã, bảng kê, POD và chứng từ tiền đối với từng câu hỏi tra soát cụ thể.
- Tính chênh lệch COD riêng ở khâu thu, nộp và trả chủ hàng mà không cộng trùng hoặc phân bổ tùy tiện.
- Thiết kế tiêu chí nghiệm thu cho giao một phần, quét trùng, dữ liệu đến muộn, mất kết nối và chứng cứ mâu thuẫn.

Một hồ sơ tra soát có thể chứa hàng trăm dòng quét nhưng vẫn không trả lời được ba câu hỏi: **kiện nào đã được giao cho ai, ai chịu trách nhiệm ở từng lần bàn giao, và tiền đang nằm ở khâu nào?** Vấn đề không chỉ là thiếu tệp đính kèm. Các nguồn thường dùng mã khác nhau, ghi nhận ở thời điểm khác nhau và phản ánh những sự kiện khác nhau.

Bài học này tập trung vào cách phân tích và tập hợp chứng cứ vận hành cho một vụ tra soát logistics: nhật ký quét mã, bảng kê hàng hóa, bằng chứng giao nhận và chứng từ COD. Kết quả cần đạt là một bộ hồ sơ có thể kiểm tra lại từng nhận định, không phải một thư mục ảnh chụp màn hình hay một kết luận bồi thường được đưa ra quá sớm.

Các mã, quy tắc, số tiền và tình huống dưới đây đều giả định cho doanh nghiệp vận chuyển hàng hóa thông thường. Giá trị chấp nhận của từng loại chứng từ phải theo quy trình đã được doanh nghiệp phê duyệt; bài học không đặt ra quy định pháp lý hay chính sách bồi thường chung.

## 1. Chốt đúng đối tượng và câu hỏi trước khi lấy dữ liệu

### 1.1. Không dùng “đơn” để gọi mọi thứ

| Đối tượng | Ý nghĩa trong hồ sơ | Điều cần xác định |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc thực hiện đơn của chủ hàng | Đơn gồm những mặt hàng, số lượng, kiện và nghĩa vụ thanh toán nào? |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán mã và bàn giao | Kiện cụ thể nào có mặt ở mỗi điểm, có bị tách, gộp hoặc thay nhãn không? |
| Vận đơn | Hồ sơ vận chuyển gắn với dịch vụ và thông tin giao nhận | Mã nào được các hệ thống sử dụng để tham chiếu việc vận chuyển? |
| Lần giao | Một nỗ lực giao cụ thể đối với phạm vi hàng đã xác định | Diễn ra khi nào, do ai thực hiện, giao được kiện nào, kết quả và tiền thu là gì? |
| Lần bàn giao | Sự chuyển tiếp trách nhiệm quản lý hàng hoặc tiền giữa các bên | Ai giao, ai nhận, phạm vi và chênh lệch được xác nhận ra sao? |
| Hồ sơ tra soát | Tập câu hỏi, dữ liệu và kết quả kiểm tra của một vụ việc | Đang xác minh phát biểu nào, tại thời điểm chốt dữ liệu nào? |

Không mặc định một đơn luôn có một kiện, một vận đơn luôn có một kiện hoặc một lần giao luôn hoàn tất toàn bộ đơn. Quan hệ thực tế phải lấy từ dữ liệu đóng gói, phát hành vận đơn và phân công giao nhận.

Ví dụ: đơn `DH-742` gồm hai kiện `K-742-01`, `K-742-02`. Trong tình huống của bài, mỗi kiện có một vận đơn riêng, tương ứng `VD-742-A`, `VD-742-B`. Một kiện giao thành công không đủ để kết luận cả đơn đã giao đủ.

Nếu có đổi nhãn, hồ sơ cần cả mã cũ, mã mới, thời điểm hiệu lực và bản ghi xác nhận đổi mã. Không nối hai kiện chỉ vì chúng có cùng tên người nhận hoặc cùng số điện thoại.

### 1.2. Biến phản ánh thành những mệnh đề cần kiểm tra

Phản ánh “đơn đã báo giao nhưng khách thiếu hàng, chủ hàng thiếu tiền” cần tách tối thiểu thành:

1. Đơn gồm những kiện nào tại thời điểm xuất kho?
2. Từng kiện đã được bàn giao qua những bên nào?
3. Có bằng chứng giao thành công cho từng kiện không?
4. Trạng thái toàn đơn có bị tổng hợp sai từ trạng thái một kiện không?
5. Số COD phải thu cho phần thực sự giao thành công là bao nhiêu?
6. Nguồn nào xác nhận số đã thu, số đã nộp và số đã đối soát cho chủ hàng?
7. Khoản chênh xuất hiện giữa hai khâu nào?

Mỗi câu hỏi phải có phạm vi, mốc chốt dữ liệu và người phụ trách. “Lấy hết lịch sử của khách” vừa quá rộng, vừa dễ đưa dữ liệu không liên quan vào hồ sơ.

## 2. Xây bản đồ nguồn chứng cứ theo hành trình hàng và tiền

Bốn nhóm chứng cứ bổ sung cho nhau; không nhóm nào tự thay thế được ba nhóm còn lại.

| Nhóm | Có thể giúp chứng minh điều gì? | Không tự chứng minh được điều gì? |
|---|---|---|
| Nhật ký quét | Hệ thống đã ghi nhận thao tác nào, gắn với mã kiện nào, tài khoản hoặc thiết bị nào, vào thời điểm nào | Kiện thực sự được đúng người nhận tiếp nhận; người nhận đã trả đủ tiền |
| Bảng kê hàng, biên bản bàn giao | Phạm vi hàng được các bên khai báo giao nhận, chấp nhận hay ghi thiếu tại một điểm chuyển trách nhiệm | Từng kiện đã được giao cuối cùng; tiền đã về tài khoản chủ hàng |
| Bằng chứng giao nhận, thường gọi là POD | Bản ghi giao nhận tại lần giao: ảnh, chữ ký, mã xác nhận hoặc xác nhận khác theo quy trình | Mọi kiện thuộc cùng đơn đều đã giao; chữ ký nhận hàng đồng thời xác nhận tiền nếu biểu mẫu không ghi nội dung này |
| Chứng từ tiền | Nghĩa vụ phải thu, xác nhận thu, nộp, chuyển khoản và kết quả đối soát theo từng khâu | Hàng đã đến đúng người; một giao dịch ngân hàng tổng tự động thuộc đúng từng vận đơn |

### 2.1. Lấy dữ liệu ở cả trước và sau sự kiện tranh chấp

Với nghi vấn thất lạc ở chuyến trung chuyển, chỉ có ảnh tại kho đích là chưa đủ. Cần tối thiểu phạm vi liên quan của:

- Bảng kê và xác nhận bàn giao ở đầu đi.
- Nhật ký chất hàng, xuất điểm, đến điểm và dỡ hàng nếu quy trình có ghi nhận.
- Bảng kê tiếp nhận thực tế ở đầu đến, kể cả dòng thiếu, thừa, rách hoặc từ chối nhận.
- Bản ghi điều chỉnh mã, chuyển chuyến hoặc thay bao chứa nếu chúng ảnh hưởng đến kiện đang tra soát.

Nếu kiện nằm trong bao hoặc lồng, phải có quan hệ **kiện → vật chứa → chuyến** tại đúng thời điểm. Quét một bao chỉ cho phép suy ra tình trạng của kiện bên trong khi quy trình đã quy định cách niêm phong, kiểm soát thành phần và các ngoại lệ mở bao. Không tự coi mọi dòng quét bao là dòng quét trực tiếp từng kiện.

### 2.2. Nguồn có thể khác nhau cho từng câu hỏi

Không đặt một quy tắc đơn giản kiểu “hệ thống vận chuyển luôn đúng hơn bảng kê”. Nguồn được ưu tiên cần phù hợp với sự kiện:

- Thành phần đơn: dữ liệu đơn và phiên bản đóng gói có hiệu lực.
- Hàng thực nhận tại bàn giao: bảng kê đã được bên nhận xác nhận, kèm ngoại lệ nếu có.
- Thao tác quét: bản ghi nguồn và nhật ký tiếp nhận sự kiện.
- Xác nhận giao: bằng chứng gắn đúng lần giao, đúng kiện và đáp ứng chính sách của dịch vụ.
- Thu tiền: chứng từ xác nhận thu hoặc giao dịch thanh toán liên kết với nghĩa vụ COD.
- Nộp tiền: biên nhận nộp thực tế, không chỉ tổng tiền người nộp khai báo.
- Chuyển trả chủ hàng: kết quả đối soát và giao dịch chuyển tiền được khớp theo kỳ, người thụ hưởng và tham chiếu.

Khi hai nguồn mâu thuẫn, giữ cả hai, mô tả chính xác chỗ mâu thuẫn và nêu nguồn còn cần bổ sung. Thứ tự ưu tiên được phê duyệt giúp xử lý, nhưng không biến một nguồn sai thành sự thật.

## 3. Lập chỉ mục hồ sơ để mọi nhận định đều truy về được nguồn

### 3.1. Tách ba lớp thông tin

**Lớp nguồn gốc:** dữ liệu xuất từ nguồn, bản chứng từ, ảnh và bản ghi liên quan, được giữ nguyên trong phạm vi quyền truy cập cho phép.

**Lớp làm việc:** bảng liên kết mã, bảng thời gian, bảng đối chiếu hàng và tiền. Tại đây có thể chuẩn hóa múi giờ, nhóm bản ghi trùng và đánh dấu dữ liệu đáng ngờ, nhưng phải giữ đường truy ngược về bản gốc.

**Lớp nhận định:** điều đã xác minh, điều chưa đủ căn cứ và điều đang có mâu thuẫn. Nhận định phải dẫn đến mã chứng cứ, không chỉ dẫn đến tên hệ thống.

Không sửa số tiền trên bản chứng từ gốc để làm cho khớp báo cáo. Nếu cần điều chỉnh nghiệp vụ, lưu bản ghi điều chỉnh có lý do và phê duyệt riêng, đồng thời giữ liên hệ với bản cũ.

### 3.2. Bộ trường tối thiểu trong sổ chứng cứ

| Trường | Cách dùng |
|---|---|
| Mã vụ việc, mã chứng cứ | Phân biệt hồ sơ và từng nguồn được đưa vào hồ sơ |
| Loại chứng cứ, hệ thống hoặc đơn vị cung cấp | Biết đây là quét, bảng kê, POD hay chứng từ tiền |
| Mã bản ghi nguồn và phiên bản | Truy lại được đúng bản ghi, tránh nhầm bản đã sửa |
| Mã đơn, kiện, vận đơn, lần giao, bàn giao, chuyến hoặc kỳ đối soát liên quan | Nối đúng đối tượng, không ép nguồn không có mã vào một quan hệ suy đoán |
| Thời điểm phát sinh, thời điểm ghi nhận tại nguồn, thời điểm hệ thống tiếp nhận | Phân biệt sự kiện thực địa với thời gian đồng bộ |
| Múi giờ, độ tin cậy của đồng hồ nếu biết | Đọc được thứ tự thời gian và những giới hạn của nó |
| Bên giao, bên nhận, người hoặc thiết bị ghi nhận | Xác định vai trò trong sự kiện, không vội quy trách nhiệm cá nhân |
| Phạm vi và kết quả | Số kiện, danh sách mã, số tiền, đơn vị tiền tệ, thiếu thừa hoặc ngoại lệ |
| Vị trí lưu, thời điểm lấy, người lấy, điều kiện lọc | Có thể tái lập phạm vi đã thu thập và đánh giá giới hạn |
| Tình trạng kiểm tra | Đúng mã, thiếu trang, thiếu xác nhận, trùng, mâu thuẫn, đang chờ bổ sung |

Một nguồn không có thời điểm phát sinh không được tự gán thời điểm tải tệp làm thời điểm giao hàng. Ghi rõ “không có”, rồi đánh giá ảnh hưởng đến câu hỏi đang tra soát.

### 3.3. Gói hồ sơ nên có gì?

Một gói dùng để chuyển xử lý nên gồm:

1. Tóm tắt vụ việc, phạm vi và mốc chốt dữ liệu.
2. Bảng liên kết đối tượng và danh sách kiện liên quan.
3. Sổ chứng cứ cùng vị trí truy cập được phân quyền.
4. Dòng thời gian gồm sự kiện hàng, lần giao và tiền.
5. Bảng đối chiếu số lượng, trạng thái và COD.
6. Danh sách khoảng trống, mâu thuẫn, yêu cầu bổ sung và người xử lý.
7. Nhận định có căn cứ, giới hạn của nhận định và bước tiếp theo.

Không cần sao chép mọi tệp vào mọi nơi. Với ảnh người nhận, chữ ký, số điện thoại và thông tin tài khoản, chỉ cấp quyền cho vai trò cần dùng. Bản chuyển cho bên không cần dữ liệu định danh phải được che hoặc giảm dữ liệu phù hợp. Lưu lịch sử truy cập, xuất và điều chỉnh theo chính sách nội bộ.

### 3.4. Luồng tập hợp và kiểm chứng hồ sơ

```mermaid
flowchart TD
    A["Chốt câu hỏi, đối tượng và mốc dữ liệu"] --> B["Lấy nguồn được phép theo đúng phạm vi"]
    B --> C["Lập sổ chứng cứ và liên kết mã nguồn"]
    C --> D["Dựng thời gian, nhóm gửi lại và giữ xung đột"]
    D --> E["Đối chiếu bàn giao, POD và từng chặng COD"]
    E --> F{"Đủ căn cứ cho từng nhận định?"}
    F -->|Chưa| G["Ghi khoảng trống, giao người xác minh"]
    G --> B
    F -->|Đủ| H["Lập nhận định có tham chiếu và giới hạn"]
    H --> I["Bàn giao có phân quyền, giữ phiên bản chốt"]
```

Nhánh bổ sung chỉ lấy dữ liệu cần để giải quyết khoảng trống đã nêu. Một phần hồ sơ đủ căn cứ vẫn có thể được bàn giao xử lý trong khi phần khác còn mở, nhưng không được diễn đạt thành toàn bộ vụ việc đã xác minh xong.

## 4. Xử lý nhật ký quét mà không làm sai diễn biến thực tế

### 4.1. Luôn giữ hai trục thời gian

Ví dụ một thao tác giao được tạo trên thiết bị lúc `10:05`, nhưng mất kết nối nên tới `11:20` hệ thống mới nhận được. Một thao tác khác phát sinh `10:15` và vào hệ thống ngay `10:16`.

Sắp theo thời gian hệ thống nhận sẽ đặt sự kiện `10:15` lên trước sự kiện `10:05`. Đây là thứ tự nhận dữ liệu, không nhất thiết là thứ tự vận hành.

Bảng thời gian nên thể hiện cả hai:

| Mã sự kiện | Thời điểm phát sinh tại nguồn | Thời điểm hệ thống nhận | Cách đọc |
|---|---|---|---|
| `E-101` | 14/04/2026 10:05 +07:00 | 14/04/2026 11:20 +07:00 | Có độ trễ đồng bộ 75 phút |
| `E-102` | 14/04/2026 10:15 +07:00 | 14/04/2026 10:16 +07:00 | Được tiếp nhận sớm hơn `E-101`, nhưng phát sinh muộn hơn theo đồng hồ nguồn |

Cần biết thiết bị có dùng thời gian đáng tin cậy không. Nếu đồng hồ lệch hoặc không có dữ liệu đồng bộ đồng hồ, thứ tự từ thời gian thiết bị chỉ là một căn cứ. Đối chiếu thêm thứ tự cục bộ, bàn giao, POD và các mốc đã được xác nhận. Không dựng một thứ tự chắc chắn giả tạo bằng cách đổi giờ bản gốc.

### 4.2. Phân biệt ba dạng “trùng”

| Dạng | Ví dụ | Cách xử lý trong hồ sơ |
|---|---|---|
| Gửi lại cùng sự kiện | Cùng mã sự kiện, cùng nguồn, cùng nội dung do thiết bị thử gửi lại | Giữ các lần tiếp nhận; nhóm thành một sự kiện nghiệp vụ khi đủ căn cứ |
| Quét lại có chủ ý | Kiện được quét kiểm đếm lần nữa tại cùng kho | Giữ là thao tác riêng; không suy ra có thêm một kiện |
| Hai lần giao thực sự | Giao lần một thất bại, lần hai thành công | Giữ cả hai với mã lần giao khác nhau; không gộp chỉ vì cùng vận đơn |

Nếu mã sự kiện giống nhau nhưng số tiền, mã kiện hoặc kết quả khác nhau, đó là xung đột cần xác minh, không phải bản trùng an toàn để bỏ. Nếu không có mã sự kiện ổn định, quy tắc nhận diện trùng theo thiết bị, thời gian, nội dung và lần giao phải có giới hạn rõ ràng. Không lấy một khoảng cách vài giây làm bằng chứng duy nhất.

### 4.3. Không lấy “dòng cuối” làm sự thật cuối

Một cập nhật đến muộn có thể là sự kiện cũ. Một sự kiện giao thành công cũng có thể đang bị yêu cầu điều chỉnh vì nhầm mã. Hồ sơ phải giữ:

- Trạng thái trước và sau theo bản ghi nguồn.
- Lần giao hoặc bàn giao đã sinh trạng thái đó.
- Thời điểm phát sinh và tiếp nhận.
- Lý do sửa, bản ghi bị thay thế và phê duyệt nếu có điều chỉnh.
- Tình trạng hiện tại: đã xác minh, đang chờ bằng chứng hay đang tranh chấp.

Quy tắc chuyển trạng thái phải chạy ở đúng cấp. Giao thành công `K-742-01` không được tự chuyển `K-742-02` sang giao thành công. Kết quả toàn đơn là phép tổng hợp có quy tắc, không phải sao chép dòng mới nhất của bất kỳ kiện nào.

## 5. Đọc bảng kê và bằng chứng giao nhận theo phạm vi được xác nhận

### 5.1. Bảng kê dự kiến khác bảng kê thực nhận

Một bảng kê xuất 20 kiện chỉ cho thấy bên xuất kê 20 kiện. Muốn chứng minh bên tiếp theo nhận đủ, phải kiểm tra:

- Danh sách mã và số lượng trên phiên bản có hiệu lực.
- Bên nhận xác nhận từng dòng hay chỉ xác nhận tổng.
- Có dòng bị từ chối, ghi thiếu, hư hỏng hoặc ghi nhận bổ sung không.
- Thời điểm xác nhận so với thời điểm chỉnh sửa bảng kê.
- Chữ ký hoặc phương thức xác nhận có bao phủ các phụ lục liên quan không.

Nếu bản kê ban đầu có 20 kiện nhưng bản nhận ghi 19, không được dùng tổng 20 của bản xuất để xóa thiếu hụt. Ngược lại, một dòng quét thiếu cũng chưa đủ chứng minh thiếu vật lý nếu bảng nhận và kiểm kê độc lập còn mâu thuẫn với nó.

### 5.2. Chứng minh chuỗi trách nhiệm thay vì chỉ tìm một điểm quét

Lập bảng theo từng kiện:

| Điểm chuyển | Bên giao | Bên nhận | Chứng cứ đi | Chứng cứ nhận | Ngoại lệ |
|---|---|---|---|---|---|
| Kho → nhân viên giao | Kho | Nhân viên giao | Bảng kê xuất | Xác nhận nhận kiện | Thiếu hoặc khác mã nếu có |
| Nhân viên giao → người nhận | Nhân viên giao | Người nhận phù hợp quy trình | Lần giao, POD | Xác nhận nhận hàng | Chỉ nhận một phần phạm vi, từ chối hoặc tranh chấp |
| Nhân viên giao → kho sau lần giao thất bại | Nhân viên giao | Kho | Bảng kê hàng mang về | Biên nhận nhập lại | Tình trạng kiện và lý do chưa giao |

Nhận lại kiện tại kho giao không đồng nghĩa đã hoàn về chủ hàng. “Đã về kho”, “đang xử lý giao lại” và “đã hoàn cho chủ hàng” cần các sự kiện và bằng chứng riêng.

### 5.3. Kiểm tra POD theo bốn câu hỏi

**Đúng đối tượng?** POD phải gắn đúng vận đơn, kiện và lần giao. Ảnh đúng địa chỉ nhưng thuộc ngày khác không đủ cho lần giao đang xét.

**Đúng phạm vi?** Nếu có hai kiện nhưng POD chỉ ghi nhận một kiện, không được mở rộng thành đã nhận đủ hai kiện. Với nghiệp vụ cho giao một phần, phải biết phần nào được chấp nhận, phần nào còn lại.

**Đủ nội dung theo chính sách?** Kiểm tra trường bắt buộc của dịch vụ: người nhận hoặc vai trò người nhận thay, số kiện, kết quả, thời gian, phương thức xác nhận và ghi chú ngoại lệ. Ảnh không rõ hoặc chữ ký không liên kết với danh sách kiện là một giới hạn cần ghi nhận.

**Có nhất quán với nguồn khác?** So với phân công giao, quét, bảng kê và dữ liệu tiền. Một POD hợp lệ về hình thức vẫn cần xử lý nếu có dấu hiệu gắn nhầm kiện hoặc mâu thuẫn với phản ánh.

Không tự đặt yêu cầu thu thêm giấy tờ định danh nhạy cảm nếu quy trình không cần. Mục tiêu là đủ dữ liệu để trả lời vụ việc, không phải thu tối đa thông tin về người nhận.

## 6. Dựng dòng tiền COD thành các chặng riêng biệt

### 6.1. Không gộp “phải thu”, “đã thu”, “đã nộp”, “đã trả”

| Chặng | Câu hỏi | Chứng cứ điển hình |
|---|---|---|
| Nghĩa vụ COD | Cho phần hàng này, tại phiên bản có hiệu lực, phải thu bao nhiêu? | Dữ liệu COD được duyệt, lịch sử điều chỉnh, phân bổ theo kiện hoặc phần giao |
| Thu từ người nhận | Ai ghi nhận đã nhận bao nhiêu, qua phương thức nào? | Biên nhận thu, xác nhận thanh toán, giao dịch được đối chiếu đúng tham chiếu |
| Bàn giao tiền | Người thu đã nộp bao nhiêu, ai xác nhận thực nhận? | Bảng kê nộp COD, biên nhận tiền mặt hoặc giao dịch chuyển tiền được xác nhận |
| Đối soát cho chủ hàng | Khoản nào đủ điều kiện trả, khoản nào bị giữ hoặc điều chỉnh? | Bảng đối soát có chi tiết và lý do, phiên bản và phê duyệt |
| Thanh toán cho chủ hàng | Tiền thực tế đã đi đâu, bao nhiêu, khi nào? | Lệnh thanh toán và kết quả giao dịch, sao kê liên kết với kỳ đối soát |

Một trạng thái “đã thu COD” trên ứng dụng là một bản ghi cần kiểm tra. Một ảnh chuyển khoản chỉ thể hiện thông tin trên ảnh, không tự xác nhận tiền đã được ghi có và phân bổ đúng vận đơn. Một lệnh chuyển tiền đã tạo cũng chưa phải kết quả thanh toán thành công.

### 6.2. Giao một phần phải xác định lại phạm vi tính tiền

Trong tình huống minh họa, chính sách giả định cho phép giao từng kiện hoàn chỉnh của cùng đơn, không cho giao một phần bên trong một kiện. COD được phân bổ và chốt trước khi giao:

| Kiện | COD được duyệt | Tình trạng tại mốc chốt | COD phát sinh phải thu do giao thành công |
|---|---:|---|---:|
| `K-742-01` | 600.000 VND | Giao thành công | 600.000 VND |
| `K-742-02` | 400.000 VND | Giao thất bại, đã nhập lại kho giao | 0 VND |
| Tổng | 1.000.000 VND | Đơn mới giao một phần | 600.000 VND |

Số 400.000 VND của kiện chưa giao chưa phải khoản thiếu nộp của nhân viên giao. Nghĩa vụ này còn được xử lý theo bước giao lại hoặc hoàn/hủy được duyệt. Không tự xóa COD gốc, cũng không cộng nó vào tiền đã thu.

Nếu thực tế chỉ có COD cấp đơn mà không có quy tắc phân bổ cho giao một phần, phải ghi là thiếu quy tắc và yêu cầu làm rõ trước khi kết luận chênh tiền. Không chia đều theo số kiện hoặc suy ra theo trọng lượng.

### 6.3. Đối chiếu theo từng ranh giới, không cộng trùng khoản thiếu

Trong phạm vi không có phí khấu trừ hay điều chỉnh của ví dụ:

```text
Chênh tại khâu thu = COD phải thu của phần giao thành công - số xác nhận đã thu
Chênh tại khâu nộp = số xác nhận đã thu - số được xác nhận thực nộp
Còn phải trả chủ hàng = COD đủ điều kiện phải trả - số đã thực trả
```

Ba con số phản ánh các ranh giới khác nhau; không mặc định cộng chúng thành tổng thiệt hại. Một khoản thiếu 50.000 VND ở khâu nộp có thể cũng xuất hiện như 50.000 VND chưa được trả cho chủ hàng. Đó có thể là cùng một khoản đang đi qua quy trình, không phải hai khoản độc lập.

Trong nghiệp vụ có phí, bù trừ hoặc hoàn tiền, tách từng khoản với chứng từ và quy tắc áp dụng. Không lấy tổng chuyển khoản ròng để kết luận tổng COD thu thiếu. Các phép tính phải cùng đơn vị tiền tệ, phạm vi kiện và mốc chốt; tiền của kỳ trước không được bù vào kỳ này chỉ để làm số dư bằng không.

## 7. Sản phẩm mẫu: thiếu một kiện và lệch 50.000 VND

### 7.1. Dữ kiện và chính sách giả định

Hồ sơ `TS-026` được chốt dữ liệu lúc `17:00 ngày 15/04/2026`, múi giờ `+07:00`. Chủ hàng phản ánh hệ thống hiển thị đơn `DH-742` đã giao đủ, người nhận mới nhận một kiện và chủ hàng mới được trả 550.000 VND.

Quy tắc của doanh nghiệp giả định:

- Đơn có hai kiện, mỗi kiện một vận đơn như đã nêu; không có đổi nhãn hay thay đổi thành phần trong phạm vi hồ sơ.
- Cho phép giao từng kiện hoàn chỉnh, không mở kiện để giao bớt hàng.
- Phiên bản COD `V2` được duyệt trước xuất giao: kiện 01 là 600.000 VND, kiện 02 là 400.000 VND.
- POD đạt yêu cầu để ghi nhận giao kiện 01; biên nhận thu tiền là chứng cứ riêng.
- COD đã thu của kiện 01 đến hạn trả chủ hàng trước mốc chốt; không có phí, hoàn tiền hoặc khoản giữ lại được duyệt.
- Đồng hồ nguồn của các sự kiện trong ví dụ được coi là đã kiểm tra; thời gian đều cùng múi giờ.

### 7.2. Sổ chứng cứ rút gọn

| Mã | Nguồn và nội dung | Phạm vi được xác nhận |
|---|---|---|
| `C01` | Dữ liệu đóng gói và liên kết vận đơn | `DH-742` có đúng hai kiện; mỗi kiện liên kết đúng một vận đơn |
| `C02` | COD `V2`, phê duyệt trước xuất giao | Kiện 01: 600.000 VND; kiện 02: 400.000 VND |
| `C03` | Bảng kê `BG-08`, hai bên xác nhận lúc 08:00 ngày 14/04 | Kho bàn giao đủ hai kiện cho nhân viên giao `NV-17` |
| `C04` | Quét `E-101`, phát sinh 10:05, nhận hệ thống 11:20 ngày 14/04 | Ghi nhận giao thành công kiện 01, lần giao `LG-01` |
| `C05` | Lần tiếp nhận lại `E-101` lúc 11:21, cùng nguồn và nội dung | Thiết bị gửi lại cùng sự kiện, không có lần giao mới |
| `C06` | POD `POD-01` cho `LG-01`, thời điểm 10:05 | Đủ nội dung xác nhận một kiện `K-742-01`, không ghi kiện 02 |
| `C07` | Biên nhận `PT-501`, 10:05, gắn `LG-01` và kiện 01 | Ghi nhận thu tiền mặt 600.000 VND, đáp ứng quy tắc xác nhận thu của ví dụ |
| `C08` | Quét `E-102`, phát sinh 10:15, nhận hệ thống 10:16 | Kiện 02 giao thất bại tại `LG-02`, lý do người nhận hẹn lại |
| `C09` | Bảng kê nhập lại `NK-11`, hai bên xác nhận 16:10 ngày 14/04 | Kho giao nhận lại đúng kiện 02 từ `NV-17`, không có ghi nhận hoàn cho chủ hàng |
| `C10` | Bảng kê nộp COD `N-C09` và biên nhận, 17:30 ngày 14/04 | Kê phải nộp 600.000 VND; thực nhận 550.000 VND; ghi chênh thiếu 50.000 VND |
| `C11` | Đối soát `DS-91` và giao dịch thành công `GD-91`, 14:00 ngày 15/04 | Đã trả chủ hàng 550.000 VND cho kiện 01; bảng chi tiết ghi còn phải trả 50.000 VND |
| `C12` | Bản ghi hiển thị tổng hợp đơn tại mốc chốt | Hiển thị “đã giao đủ”; chưa có POD hoặc lần giao thành công cho kiện 02 |

Bảng kê tiền `N-C09` trong ví dụ chỉ chứa khoản thu của kiện 01, không có khoản từ đơn khác. Trong trường hợp thực tế có nhiều đơn trên cùng bảng kê, phải lấy chi tiết phân bổ đủ để đối chiếu; tổng tiền không cho biết dòng nào thiếu.

### 7.3. Tái dựng diễn biến và kết luận có giới hạn

**Về hàng:** `C03` chứng minh nhân viên giao đã nhận hai kiện từ kho. Với kiện 01, `C04`, `C06` và `C07` liên kết đúng lần giao. Với kiện 02, `C08` và `C09` cho thấy giao thất bại rồi được kho giao tiếp nhận lại. Vì vậy, tại mốc chốt, bằng chứng ủng hộ trạng thái đơn **giao một phần**, không phải giao đủ. Không có căn cứ từ tập hồ sơ này để gọi kiện 02 là thất lạc hoặc đã hoàn cho chủ hàng.

**Về thứ tự quét:** `E-102` vào hệ thống trước `E-101` không đảo ngược thứ tự phát sinh tại nguồn. Hơn nữa, chúng thuộc hai kiện khác nhau, không phải hai trạng thái liên tiếp của cùng một kiện. Một phép tổng hợp theo dòng đến cuối sẽ bỏ qua cả sự khác biệt đối tượng lẫn thời gian.

**Về quét trùng:** `C05` không sinh thêm một lần giao và không làm số tiền đã thu tăng từ 600.000 lên 1.200.000 VND. Hồ sơ vẫn giữ lần tiếp nhận lại để giải thích tại sao dữ liệu thô có hai dòng.

**Về tiền:**

| Ranh giới kiểm tra | Phép đối chiếu | Kết quả |
|---|---|---:|
| COD của phần giao thành công so với tiền xác nhận thu | 600.000 − 600.000 | 0 VND |
| Tiền xác nhận thu so với thực nộp | 600.000 − 550.000 | Thiếu 50.000 VND tại khâu nộp |
| COD đến hạn trả chủ hàng so với đã trả | 600.000 − 550.000 | Còn phải trả 50.000 VND |

400.000 VND của kiện 02 không nằm trong tiền đã thu, không được coi là tiền nhân viên giao đã giữ. Hai dòng chênh 50.000 VND không tự tạo thành khoản thiếu 100.000 VND. Hồ sơ xác định được ranh giới phát sinh chênh lệch; việc xác minh nguyên nhân, trách nhiệm và hướng xử lý phải theo quy trình riêng.

**Việc cần chuyển xử lý:** sửa kết quả tổng hợp đơn theo luồng điều chỉnh có kiểm soát; theo dõi phương án giao lại của kiện 02; xử lý chênh nộp và khoản còn phải trả theo cùng tham chiếu. Không yêu cầu người nhận nộp lại 50.000 VND khi chứng từ đang xác nhận đã thu đủ 600.000 VND của kiện 01.

### 7.4. Đầu ra bàn giao hoàn chỉnh tại mốc chốt

| Thành phần | Nội dung bàn giao của `TS-026` | Vai trò tiếp nhận và điều kiện hoàn tất phần việc |
|---|---|---|
| Phạm vi và phiên bản | `DH-742`, hai kiện và hai vận đơn theo `C01`; mốc chốt 17:00 ngày 15/04/2026, +07:00; COD `V2` theo `C02` | Điều phối tra soát giữ bản chốt; chứng cứ mới phải tạo phiên bản nhận định mới |
| Hồ sơ hàng | `C03–C06`, `C08–C09`, `C12`; kiện 01 đã giao, kiện 02 đã nhập lại kho giao, đơn giao một phần | Điều phối giao nhận theo dõi giao lại hoặc quyết định khác được duyệt cho kiện 02; chưa đóng phần hàng chỉ từ trạng thái toàn đơn |
| Hồ sơ tiền | `C02`, `C07`, `C10–C11`; phải thu 600.000, đã thu 600.000, thực nộp 550.000, thực trả 550.000 VND | Bộ phận COD xác minh chênh nộp 50.000 và theo dõi 50.000 còn phải trả; hoàn tất khi có chứng từ xử lý được duyệt và kết quả thanh toán tương ứng |
| Sai trạng thái tổng hợp | Đề nghị sửa “đã giao đủ” thành “giao một phần”, dẫn `C06`, `C08`, `C09` và `C12` | Vai trò có quyền điều chỉnh giữ trước/sau, lý do và phê duyệt; kiểm tra lại trạng thái kiện, không sửa POD gốc |
| Giới hạn và ngoại lệ | `C05` là gửi lại; 400.000 VND của kiện 02 chưa phải tiền đã thu; không kết luận thất lạc hay trách nhiệm cá nhân từ hồ sơ này | Người nhận hồ sơ xác nhận các phần việc còn mở; không cộng hai biểu hiện chênh 50.000 thành 100.000 VND |

Sổ chứng cứ `C01–C12` ở trên là chỉ mục bắt buộc đi cùng bảng đầu ra này, không phải chỉ đính kèm bảng kết luận. Quyền mở ảnh POD và chứng từ tiền được cấp theo vai trò; bản dùng để trao đổi tình trạng chỉ hiển thị mã, phạm vi và kết quả cần thiết.

### 7.5. Vì sao chọn thiết kế này?

1. **Liên kết theo kiện và lần giao:** POD một kiện chỉ ảnh hưởng kiện đó. Cách thiết kế này ngăn lỗi tổng hợp toàn đơn khi chính sách cho giao từng kiện hoàn chỉnh.
2. **Giữ bản gốc, tách lần tiếp nhận khỏi sự kiện:** `C04–C05` giải thích được hai dòng thô nhưng không nhân đôi số lần giao hay COD. Khi cùng mã mà khác nội dung, phải mở xung đột thay vì áp dụng quy tắc gộp an toàn của ví dụ.
3. **Đối chiếu tiền theo ranh giới:** Thu, nộp và trả có chứng từ riêng nên xác định được chênh ở khâu nộp mà không đòi tiền lần hai từ người nhận. Khoản chưa trả không mặc nhiên là một thiệt hại khác khoản thiếu nộp.
4. **Đóng theo phần việc và phiên bản:** Kiện 02 đã về kho không có nghĩa đã hoàn chủ hàng; tiền đã nộp một phần không có nghĩa đã hoàn tất nghĩa vụ trả chủ hàng. Chứng cứ đến sau mốc chốt được đánh giá trong phiên bản mới để không làm mất lý do của quyết định trước đó.

## 8. Từ hồ sơ chứng cứ đến yêu cầu và tiêu chí nghiệm thu

Đối với BA logistics, câu hỏi không dừng ở “màn hình có nút đính kèm hay không”. Cần xác định hệ thống có giữ được phạm vi, nguồn gốc và giới hạn của chứng cứ hay không, để vận hành không xác nhận nhầm hàng hoặc tiền.

### 8.1. Các yêu cầu nghiệp vụ cốt lõi

- Mỗi nhận định giao thành công phải chỉ rõ kiện và lần giao làm căn cứ, không chỉ mã đơn.
- Chứng cứ có thể liên quan nhiều đối tượng, nhưng từng quan hệ phải được ghi rõ. Một bảng kê hai kiện không được bị hiểu thành hai bản chứng cứ độc lập đã xác nhận hai lần giao.
- Dữ liệu đến muộn phải được gắn cờ và xét theo quy tắc chuyển trạng thái; không tự ghi đè chỉ vì đến sau.
- Hồ sơ hiển thị cả bản ghi trùng trong nguồn và nhóm sự kiện nghiệp vụ sau đối chiếu, tránh mất khả năng giải trình.
- Hàng, tiền thu và tiền nộp có trạng thái đối chiếu riêng. Hoàn tất giao hàng không tự đóng chênh COD.
- Sửa dữ liệu phải có bản cũ, bản mới, lý do và người có quyền duyệt. Việc bổ sung chứng cứ sau mốc chốt tạo phiên bản nhận định mới.
- Các phần việc có thể được xử lý riêng: câu hỏi vị trí kiện, sai trạng thái, tiền thu và tiền trả. Chỉ đóng toàn bộ vụ khi các phần còn mở đã được giải quyết hoặc được chuyển tiếp rõ ràng theo quy trình.

### 8.2. Tiêu chí nghiệm thu kiểm tra được

| Tình huống | Điều kiện ban đầu | Kết quả cần quan sát |
|---|---|---|
| Giao một phần | Hai kiện của cùng đơn, chỉ kiện 01 có lần giao thành công và POD đủ yêu cầu | Đơn thể hiện giao một phần; kiện 02 giữ kết quả riêng; COD tính đúng phạm vi được giao |
| Gửi lại do mất kết nối | Cùng sự kiện được nhận hai lần, nội dung giống nhau và đã xác minh cùng nguồn | Hồ sơ truy được hai lần nhận nhưng chỉ một sự kiện giao, một khoản thu tương ứng |
| Mã sự kiện trùng nhưng nội dung khác | Hai bản cùng mã, một bản ghi 600.000 VND và bản kia ghi 550.000 VND | Đánh dấu xung đột, không tự cộng, không âm thầm chọn một bản |
| Cập nhật sai thứ tự | Sự kiện phát sinh trước đến sau sự kiện mới hơn | Hiển thị được cả thời gian phát sinh và tiếp nhận; trạng thái được áp dụng theo quy tắc đã duyệt, không theo dòng nhận cuối |
| Chưa có đồng bộ từ thiết bị | Có bảng kê xuất, chưa nhận được quét/POD sau lần giao | Ghi “chưa đủ bằng chứng”, không tự kết luận chưa giao hay đã mất hàng |
| POD thiếu phạm vi | POD chỉ xác nhận kiện 01 nhưng người dùng muốn đóng cả đơn | Không được xác nhận giao đủ từ chứng cứ đó; hồ sơ nêu kiện còn thiếu căn cứ |
| Nộp COD thiếu | Đã thu 600.000, thực nộp 550.000, chưa có điều chỉnh được duyệt | Hiển thị chênh 50.000 và tham chiếu đúng chứng từ; không đổi số đã thu để ép cân |
| Tiền đã chuyển tổng cho nhiều đơn | Có giao dịch tổng nhưng thiếu bảng phân bổ | Không đánh dấu từng vận đơn đã thanh toán đủ cho tới khi khớp được phạm vi |
| Bổ sung chứng cứ sau chốt | Có POD hoặc chứng từ nộp mới hợp lệ | Giữ ảnh chụp kết quả cũ, cập nhật phiên bản mới và ghi nhận tác động đến phần việc đang mở |

Các tiêu chí trên kiểm tra hệ quả vận hành: tránh giao nhận sai, đòi thu lại, trả thừa hoặc đóng vụ sớm. Thiết kế lưu trữ hay truyền dữ liệu chỉ cần đi sâu đến mức bảo đảm các hệ quả này được kiểm soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng mã đơn để nối mọi ảnh POD rồi đánh dấu cả đơn giao đủ | Bỏ qua quan hệ một đơn nhiều kiện; có thể đóng nhầm kiện chưa giao | Nối POD đến kiện và lần giao; đối chiếu danh sách kiện theo phiên bản đóng gói. Sai: POD kiện 01 xác nhận cả đơn → Đúng: chỉ kiện 01 có căn cứ giao |
| Chỉ lưu ảnh chụp màn hình kết luận, không có mã bản ghi nguồn | Không truy lại được phiên bản, bộ lọc hay người xác nhận khi có tranh chấp | Lưu mã nguồn, phiên bản, thời điểm lấy và phạm vi trong sổ chứng cứ; ảnh màn hình chỉ là tài liệu hỗ trợ |
| Sắp theo giờ nhận dữ liệu và lấy dòng cuối làm trạng thái | Mất kết nối làm sự kiện cũ đến muộn; có thể kéo kiện đã giao về trạng thái cũ | Giữ cả hai trục thời gian, kiểm tra đồng hồ và quan hệ lần giao; áp dụng quy tắc chuyển trạng thái được duyệt thay vì ghi đè theo thứ tự nhận |
| Xóa mọi dòng cùng mã hoặc đếm mọi lần nhận là lần giao mới | Vừa có nguy cơ mất bản xung đột, vừa có nguy cơ nhân đôi hàng và tiền | Cùng nguồn, mã và nội dung mới được nhóm gửi lại; giữ các lần nhận. Cùng mã nhưng khác tiền hoặc kiện phải gắn cờ xung đột để xác minh |
| Dùng bảng kê xuất hoặc ghi chú “đã về kho” thay xác nhận thực nhận | Chỉ có lời khai từ bên giao, chưa chứng minh bên nhận đã tiếp nhận đúng phạm vi | So danh sách mã với bảng kê thực nhận, biên nhận hoặc xác nhận kiểm tra được phê duyệt; khi thiếu thì ghi chưa xác minh vị trí, không tự kết luận mất |
| Đồng nhất POD, trạng thái đã thu, lệnh chuyển với tiền thực nhận | Chứng từ hàng bị dùng sai để chứng minh tiền; lệnh chưa thực hiện bị coi là đã trả | Tách xác nhận giao, phiếu thu, biên nhận nộp và kết quả giao dịch; mỗi chặng có tham chiếu và tình trạng kiểm tra riêng |
| Tính 400.000 VND của kiện chưa giao vào thiếu nộp; cộng hai dòng chênh 50.000 thành 100.000 VND | Lẫn nghĩa vụ hàng chưa giao với tiền đã thu và đếm trùng một khoản qua nhiều chặng | Tính COD theo phần giao được duyệt, đối chiếu từng ranh giới cùng mốc chốt; ghi rõ quan hệ giữa thiếu nộp và phần chưa trả |
| Gửi toàn bộ ảnh, chữ ký và thông tin tài khoản cho mọi người nhận hồ sơ | Thu thập và chia sẻ vượt nhu cầu, tăng rủi ro lộ dữ liệu không giúp giải quyết câu hỏi | Chuyển chỉ mục hoặc bản đã giảm dữ liệu, phân quyền mở bản gốc theo vai trò; kiểm tra người nhận và lưu lịch sử xuất hồ sơ |

## Bài thực hành

Các bài độc lập với nhau và với `TS-026`; không cộng số tiền giữa các bài. Dữ liệu đều giả định, cùng tiền tệ VND; chỉ dùng chứng cứ được phép cho từng vụ việc.

### Bài 1. Phân loại và nối đúng chứng cứ

Tại mốc chốt 16:00 ngày 22/04/2026 (+07:00), đơn `DH-510` chỉ có kiện `K-510`, vận đơn `VD-510`. Có sáu nguồn:

| Mã | Dữ kiện |
|---|---|
| `N1` | Bản đóng gói đã chốt xác nhận quan hệ ba mã trên và COD được duyệt 150.000 VND |
| `N2` | Bảng kê `BG-510` có kho và nhân viên giao xác nhận nhận đúng kiện `K-510` lúc 08:00 |
| `N3` | Quét giao thành công cho `K-510`, lần giao `LG-510` lúc 10:00 |
| `N4` | POD gắn `LG-510`, `K-510`, xác nhận một kiện; đáp ứng chính sách giao hàng, không xác nhận tiền |
| `N5` | Phiếu thu đúng `LG-510` xác nhận thu tiền mặt 150.000 VND lúc 10:00, hợp lệ theo chính sách |
| `N6` | Biên nhận của bộ phận COD xác nhận thực nộp 150.000 VND, dẫn `N5` |

Không có dữ liệu chuyển trả chủ hàng trong hồ sơ. Hãy lập bảng sáu dòng gồm mã nguồn, loại chứng cứ, đối tượng/tham chiếu và nhận định nguồn đó cho phép; sau đó nêu kết luận về hàng, thu, nộp và giới hạn đối với việc trả chủ hàng.

### Bài 2. Dữ liệu đến muộn và cùng mã khác nội dung

Kiện `K-610` có COD được duyệt 180.000 VND. Thiết bị đã kiểm tra đồng hồ; mọi mốc dưới đây cùng ngày 23/04/2026, +07:00. Lần giao là `LG-610`.

| Bản nhận | Mã nguồn | Phát sinh | Hệ thống nhận | Nội dung |
|---|---|---|---|---|
| `R1` | `E-61` | 10:00 | 12:00 | Giao thành công, khai đã thu 180.000 VND |
| `R2` | `E-61` | 10:00 | 12:01 | Cùng nguồn và toàn bộ nội dung như `R1` |
| `R3` | `E-61` | 10:00 | 12:02 | Cùng nguồn, kiện, lần giao nhưng khai đã thu 160.000 VND; không có bản ghi điều chỉnh được duyệt |
| `R4` | `E-60` | 08:00 | 12:03 | Xuất giao kiện `K-610` |

POD riêng xác nhận đúng kiện lúc 10:00, đáp ứng chính sách ghi nhận giao hàng nhưng không xác nhận tiền. Chưa có phiếu thu hay giao dịch thanh toán. Hãy lập thứ tự vận hành, chỉ ra nhóm gửi lại và xung đột; đề xuất cách thể hiện trạng thái hàng, tình trạng kiểm chứng tiền và chứng cứ cần bổ sung. Không chọn số tiền theo đa số bản nhận.

### Bài 3. Đối chiếu tiền tổng nhưng thiếu phân bổ

Hai đơn độc lập `DH-701`, `DH-702` có mỗi đơn một kiện, đã giao đủ theo POD hợp lệ. COD được duyệt và phiếu thu hợp lệ tương ứng là 250.000 và 150.000 VND. Cả hai khoản cùng thuộc bảng nộp `N-70`; bộ phận COD thực nhận 380.000 VND, xác nhận có thiếu 20.000 VND nhưng chưa phân bổ thiếu cho dòng nào. Tại mốc chốt 18:00 ngày 24/04/2026 (+07:00), cả 400.000 VND đã đến hạn trả; một giao dịch thành công trả chủ hàng 300.000 VND được xác nhận chỉ thuộc hai đơn này nhưng chưa có chi tiết phân bổ. Không có phí, bù trừ hay điều chỉnh.

Hãy tính chênh tại khâu thu, khâu nộp và phần còn phải trả ở cấp tổng; nêu hai kết luận không được phép đưa ra ở cấp đơn. Đề xuất chứng cứ bổ sung để khớp từng dòng và giải thích vì sao không cộng chênh nộp với số còn phải trả thành “tổng thiệt hại”.

### Bài 4. Lập hồ sơ khi thiếu biên nhận nhập lại

Một vụ khác, độc lập với `TS-026`, có mốc chốt `18:00 ngày 20/04/2026`, múi giờ `+07:00`:

- Đơn `DH-880` gồm `K-880-A` và `K-880-B`, mỗi kiện có một vận đơn riêng; không đổi mã.
- Chính sách giả định cho giao từng kiện hoàn chỉnh. COD đã duyệt: A là 300.000 VND, B là 200.000 VND. Không có phí, hoàn tiền hay điều chỉnh.
- Bảng kê xuất lúc 08:00 được kho và nhân viên giao xác nhận đủ hai kiện.
- Kiện A có quét giao thành công `EA`, phát sinh 09:30, vào hệ thống 12:00; POD cùng lần giao xác nhận đúng một kiện A. Biên nhận thu riêng xác nhận 300.000 VND.
- Thiết bị gửi lại `EA` lúc 12:01 với cùng mã nguồn và nội dung.
- Kiện B có quét thất bại lúc 09:40, vào hệ thống 09:41. Nhân viên ghi chú “đã mang về kho” nhưng chưa có bảng kê nhập lại hoặc xác nhận của kho trong hồ sơ.
- Bảng kê nộp và biên nhận của bộ phận thu tiền xác nhận đã nhận đủ 300.000 VND từ khoản thu của A.
- Có thông báo tạo lệnh trả chủ hàng 300.000 VND, chưa có kết quả giao dịch hay xác nhận ghi có. Khoản này đã đến hạn trả tại mốc chốt.
- Màn hình đơn hiển thị “đã giao đủ”.

Thực hiện bốn việc:

1. Lập ma trận gồm câu hỏi, chứng cứ hiện có, khoảng trống và nhận định được phép đưa ra.
2. Tính chênh ở khâu thu, khâu nộp và số thực trả cho chủ hàng có thể xác nhận.
3. Chỉ ra hai sai lầm sẽ xảy ra nếu đếm mọi dòng quét hoặc chỉ lấy trạng thái toàn đơn.
4. Nêu các tài liệu cần bổ sung để xác nhận vị trí kiện B và tình trạng trả tiền, không yêu cầu lấy toàn bộ dữ liệu khách hàng.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Bảng liên kết tối thiểu:

| Mã | Loại chứng cứ | Đối tượng/tham chiếu | Nhận định được phép |
|---|---|---|---|
| `N1` | Dữ liệu đóng gói, nghĩa vụ COD | `DH-510` → `K-510` → `VD-510` | Phạm vi một kiện, COD 150.000 VND; chưa chứng minh giao hoặc thu |
| `N2` | Bảng kê bàn giao đã xác nhận | `BG-510`, `K-510`, kho → nhân viên giao | Nhân viên đã nhận một kiện; chưa chứng minh người nhận cuối đã nhận |
| `N3` | Nhật ký quét | `K-510`, `LG-510` | Có thao tác ghi nhận giao thành công; cần kiểm chứng theo POD |
| `N4` | POD | `K-510`, `LG-510` | Đủ căn cứ giao một kiện theo chính sách; không chứng minh trả tiền |
| `N5` | Xác nhận thu | `LG-510`, liên kết `K-510` qua `N1`, `N4` | Đã thu 150.000 VND; chưa chứng minh đã nộp |
| `N6` | Biên nhận thực nộp | Tham chiếu `N5`, khoản thu kiện `K-510` | Đã nộp 150.000 VND; không chứng minh đã trả chủ hàng |

Hàng đã giao đủ trong phạm vi một kiện; đã thu và nộp 150.000 VND nên chênh thu, nộp bằng 0. Chưa xác nhận được số thực trả chủ hàng vì thiếu chứng từ chặng trả, không được đổi điều chưa biết thành 0 VND thực trả hoặc kết luận đã trả đủ.

**Bài 2.** Thứ tự phát sinh là xuất giao `E-60` lúc 08:00 rồi giao lúc 10:00, không phải thứ tự nhận `R1–R4`. Giữ cả bốn bản nhận; `R1–R2` là nhóm gửi lại giống nhau, còn `R3` tạo xung đột nội dung của `E-61`, không phải lần thu hay lần giao mới. Không cộng thành 520.000 VND và không coi 180.000 VND đúng chỉ vì xuất hiện hai lần.

POD hợp lệ độc lập cho phép ghi nhận hàng đã giao theo chính sách; bản xuất giao cũ đến muộn không kéo trạng thái hàng lùi lại. Phần tiền phải ghi “khai thu có xung đột, chưa xác nhận số thực thu”; 180.000 VND vẫn là nghĩa vụ được duyệt, chưa tính được chênh thu cuối cùng. Cần phiếu thu hoặc giao dịch thanh toán liên kết đúng lần giao, bản ghi nguồn và lịch sử điều chỉnh nếu có để phân xử 180.000/160.000. Lưu kết quả xác minh thành bản mới, không sửa các bản nhận gốc.

**Bài 3.** COD phần đã giao 400.000 VND, xác nhận thu 400.000, thực nộp 380.000, thực trả 300.000 VND. Chênh thu bằng 0; thiếu nộp 20.000; còn phải trả tổng 100.000 VND. Trong phạm vi không có khoản khác, 80.000 đã nộp chưa trả và 20.000 thiếu nộp là hai phần của 100.000 còn phải trả, không phải cộng thêm 20.000 để thành thiệt hại 120.000 VND.

Không được gán thiếu nộp 20.000 cho riêng `DH-701` hoặc `DH-702`; cũng không được tuyên bố một đơn cụ thể đã được trả đủ từ giao dịch tổng 300.000. Cần bảng kê chi tiết có phân bổ thực nộp/chênh được xác minh và bảng đối soát gắn từng nghĩa vụ với giao dịch thực trả, người thụ hưởng, kỳ và phiên bản. Có thể chốt tổng khi phạm vi đã rõ nhưng phải để đối chiếu từng dòng ở trạng thái chờ, không chia thiếu theo tỷ lệ cho đẹp số.

**Bài 4.** Ma trận câu hỏi và giới hạn kết luận:

| Câu hỏi | Chứng cứ hiện có | Khoảng trống | Nhận định phù hợp với tập dữ liệu |
|---|---|---|---|
| Đã giao đủ hai kiện chưa? | POD và quét của A, quét thất bại B | Không có căn cứ giao thành công B | Chỉ A có căn cứ giao thành công. Kết quả toàn đơn “giao đủ” không được tập chứng cứ này ủng hộ. |
| B đang ở kho chưa? | Ghi chú nhân viên “đã mang về kho” | Chưa có bảng kê nhập hoặc xác nhận thực nhận | Chưa xác minh. Ghi chú nhân viên không thay xác nhận kho; cũng chưa đủ căn cứ kết luận mất kiện. |
| Đã thu và nộp bao nhiêu? | Biên nhận thu, bảng kê nộp và biên nhận thực nhận của A | Không thiếu nguồn ở hai ranh giới này theo đề bài | Đã xác nhận thu 300.000 VND và thực nộp 300.000 VND; chênh ở hai ranh giới này đều bằng 0. |
| Có nợ thu 200.000 VND của B không? | COD đã duyệt, quét giao thất bại B | Chưa có sự kiện giao thành công B | Không phát sinh phải thu do giao thành công cho B trong phạm vi dữ kiện. 200.000 VND vẫn gắn với phần hàng chưa giao, không phải tiền đã thu thiếu nộp. |
| Đã trả chủ hàng chưa? | Lệnh trả 300.000 VND đã tạo | Chưa có kết quả giao dịch hoặc xác nhận ghi có | Chưa đủ căn cứ xác nhận số thực trả. Có nghĩa vụ đến hạn 300.000 VND và lệnh đã tạo, nhưng không được tự ghi “đã trả”, cũng không được kết luận chắc chắn giao dịch thất bại. |

Nếu đếm hai dòng `EA` thành hai lần giao, người xử lý có thể ghi tăng số kiện giao hoặc tiền thu. Nếu lấy trạng thái toàn đơn làm bằng chứng, có thể đóng nhầm vấn đề của kiện B và tính COD phải thu thành 500.000 VND.

Cần bổ sung xác nhận nhập kho/bảng kê thực nhận của kiện B hoặc kết quả kiểm tra có thẩm quyền tại điểm liên quan, kèm liên kết đúng mã và thời gian. Đối với tiền, cần kết quả thực hiện lệnh chuyển và chứng từ đối chiếu giao dịch tương ứng; nếu giao dịch treo hoặc thất bại, giữ phần việc thanh toán mở theo quy trình. Đây là các yêu cầu có mục tiêu, không phải thu thập tràn lan.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng số điện thoại người nhận không đủ để nối một POD vào một kiện?
2. Một dòng quét vật chứa có luôn chứng minh mọi kiện bên trong đã qua điểm quét không? Cần kiểm tra thêm điều gì?
3. Tại sao phải giữ thời điểm phát sinh, tiếp nhận và mốc chốt hồ sơ thay vì chỉ một cột ngày giờ?
4. Khác biệt giữa “chưa có chứng cứ thu tiền” và “đã xác nhận chưa thu tiền” là gì?
5. Một chữ ký trên POD có thể đồng thời được dùng làm chứng từ thu COD khi nào?
6. Nếu nhận chứng cứ hợp lệ sau khi đã chuyển hồ sơ, vì sao không thay âm thầm bản kết luận cũ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Số điện thoại có thể dùng cho nhiều đơn và lần giao, không xác định duy nhất kiện hoặc phạm vi được nhận. Phải đối chiếu mã kiện, vận đơn, lần giao và thời gian từ liên kết nguồn đã kiểm tra để tránh gắn nhầm POD.
2. Không luôn. Phải xác minh thành phần vật chứa tại thời điểm quét, quy tắc niêm phong, lịch sử mở bao và ngoại lệ; nếu thiếu các căn cứ đó thì quét vật chứa không tương đương quét trực tiếp từng kiện.
3. Phát sinh mô tả thời gian vận hành, tiếp nhận giải thích độ trễ/mất kết nối, còn mốc chốt xác định dữ liệu đã có khi ra nhận định. Gộp chúng làm một sẽ khiến dữ liệu đến muộn đảo diễn biến hoặc làm mất khả năng giải trình quyết định cũ.
4. “Chưa có chứng cứ” là khoảng trống nên chưa tính được số thực thu đã xác minh; “đã xác nhận chưa thu” là kết quả có nguồn đủ tin cậy cho phạm vi cụ thể. Không thay giá trị chưa biết bằng 0 vì có thể dẫn đến đòi người nhận trả lần hai.
5. Chỉ khi biểu mẫu/phương thức xác nhận được chính sách phê duyệt ghi rõ nghĩa vụ tiền, số tiền, phương thức, phạm vi và ý nghĩa xác nhận, đồng thời kiểm tra được liên kết đúng lần giao. Chữ ký chỉ nhận một kiện không tự chứng minh người nhận đã trả COD.
6. Bản cũ phản ánh dữ liệu và căn cứ tại mốc chốt trước; thay âm thầm sẽ mất dấu lý do xử lý. Cần giữ bản cũ, tạo phiên bản mới dẫn chứng cứ bổ sung, ghi tác động và chuyển lại phần việc bị ảnh hưởng theo quyền phê duyệt.

</details>

## Checklist nghiệm thu

Trước khi bàn giao hồ sơ, kiểm tra nhanh:

- [ ] Đối chiếu đủ mã đơn, kiện, vận đơn và lần giao theo nguồn liên kết có hiệu lực; mọi đổi nhãn có lịch sử, không nối mã bằng suy đoán.
- [ ] Ghi phạm vi lọc, mốc chốt, múi giờ và nguồn chưa đồng bộ; người nhận biết chính xác hồ sơ bao phủ đến đâu.
- [ ] Tách bảng kê dự kiến khỏi xác nhận thực nhận và ghi rõ dòng thiếu/thừa; nhập lại kho không bị gán thành hoàn chủ hàng.
- [ ] Dòng thời gian giữ cả phát sinh và tiếp nhận; kiểm thử dữ liệu cũ đến muộn không tự ghi đè kết quả mới đã đủ căn cứ.
- [ ] Trường hợp gửi lại cùng nội dung chỉ tính một sự kiện nghiệp vụ; cùng mã khác nội dung bị gắn cờ xung đột, không bị xóa.
- [ ] Kiểm tra POD đúng kiện, lần giao và phạm vi; thử đơn hai kiện chỉ có POD một kiện phải cho kết quả giao một phần, không tự xác nhận tiền.
- [ ] COD phải thu, đã thu, thực nộp, đối soát và thực trả có chứng từ/tham chiếu riêng; số chưa biết không bị tự đổi thành 0.
- [ ] Mỗi khoản chênh có phạm vi, đơn vị tiền tệ và ranh giới; không cộng hai biểu hiện của cùng một khoản, không phân bổ giao dịch tổng khi chưa có chi tiết.
- [ ] Kết luận dẫn đến mã chứng cứ cụ thể; tách dữ kiện, suy luận và điều chưa biết, không quy trách nhiệm cá nhân khi chưa đủ căn cứ.
- [ ] Dữ liệu gốc được bảo toàn; thay đổi có trước/sau, lý do, phiên bản và quyền duyệt, kể cả bổ sung sau mốc chốt.
- [ ] Kiểm tra quyền người nhận đối với ảnh, chữ ký và chứng từ tiền; bản chuyển chỉ chứa dữ liệu cần thiết và có lưu dấu truy cập/xuất.
- [ ] Mỗi khoảng trống có vai trò xử lý, chứng cứ cần bổ sung và điều kiện hoàn tất; không đóng toàn bộ vụ khi hàng hoặc tiền còn phần việc chưa giải quyết/chuyển tiếp rõ ràng.

## Ghi nhớ

Một bộ hồ sơ tốt không cố làm cho mọi nguồn trông giống nhau. Nó giải thích được vì sao các nguồn khác nhau, điểm nào đã đủ căn cứ, điểm nào cần xác minh tiếp, và quyết định vận hành nào có thể thực hiện mà không làm sai hàng hoặc tiền.

## Tài liệu tham khảo

- [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra cấu trúc sự kiện truy xuất, đối tượng, thời gian sự kiện/thời gian ghi nhận và ngữ nghĩa nghiệp vụ để thiết kế sổ quét có thể đối chiếu. Chuẩn sự kiện không tự biến quét mã thành bằng chứng đã giao hoặc đã thanh toán.
- [GS1 — Global Traceability Standard](https://www.gs1.org): Tra tiêu chuẩn mang tên **GS1 Global Traceability Standard**, phần sự kiện theo dõi trọng yếu và dữ liệu cần thu thập, để rà liên kết kiện, vật chứa và các bên bàn giao. Trang gốc chính thức được dùng để tìm đúng phiên bản tài liệu của doanh nghiệp.
- [ISO — ISO 15489-1:2016, Information and documentation — Records management](https://www.iso.org): Tra tên/mã tiêu chuẩn về tạo lập, thu nhận và quản lý hồ sơ để xây yêu cầu bảo toàn nguồn, tính toàn vẹn, bối cảnh và khả năng sử dụng chứng cứ. Không coi việc đính kèm một tệp là đã đủ quy trình kiểm soát hồ sơ.
- [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): Tra **Buy-Ship-Pay Reference Data Model** và danh mục thông điệp **UN/EDIFACT REMADV (Remittance advice)** để tham khảo quan hệ chứng từ vận chuyển, thanh toán và chi tiết phân bổ khoản trả. Thông báo phân bổ tiền không thay kết quả thực hiện giao dịch ngân hàng.

Các nguồn giúp chuẩn hóa dữ liệu và quản lý hồ sơ; tiêu chí POD, quyền truy cập, thời hạn giữ dữ liệu, nghĩa vụ COD và quyết định xử lý khiếu nại vẫn phải theo hợp đồng, chính sách được duyệt và quy định áp dụng của doanh nghiệp.
