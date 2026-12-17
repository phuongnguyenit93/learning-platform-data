# Vẽ bản đồ năng lực từ cơ hội bán hàng đến thu tiền và ghi sổ

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân rã hành trình từ cơ hội bán hàng đến thu tiền thành các năng lực nghiệp vụ ổn định.
- Chỉ ra năng lực nào được CRM, bán hàng, kho, cổng thanh toán và ERP hỗ trợ; phân biệt nơi quyết định nghiệp vụ với nơi chỉ hiển thị bản sao.
- Nối mã giữa các hệ thống và giải thích vì sao trạng thái “đã thu”, “đã giao” và “đã ghi sổ” không đồng nghĩa.
- Kiểm tra bản đồ bằng một đơn hàng, một lần trả hàng và một nhánh thu tiền đến muộn.

Đây là công việc của BA nhằm làm rõ phạm vi thay đổi và trách nhiệm giữa các hệ thống. Bản đồ không phải thiết kế API chi tiết và cũng không thay thế mô hình BPMN hay đặc tả quy tắc quyết định.

## 1. Bắt đầu bằng năng lực, không bắt đầu bằng tên phần mềm

**Năng lực nghiệp vụ** là khả năng doanh nghiệp cần có để tạo ra một kết quả có ý nghĩa. Ví dụ: quản lý cơ hội, cam kết thực hiện đơn hàng, giữ tồn, xác nhận thu tiền và quản lý công nợ.

Năng lực trả lời “doanh nghiệp phải làm được gì?”. Nó không trả lời đầy đủ “ai làm trước ai?” hay “gọi API nào?”. Một năng lực có thể được nhiều hệ thống hỗ trợ; một hệ thống có thể hỗ trợ nhiều năng lực.

| Góc nhìn | Câu hỏi chính | Ví dụ |
|---|---|---|
| Năng lực | Cần làm được gì? | Quản lý quyền giữ hàng |
| Quy trình | Công việc diễn ra theo điều kiện và thứ tự nào? | Giữ hàng, chờ thu, xuất hoặc giải phóng giữ |
| Hệ thống | Công cụ nào hỗ trợ? | Phần mềm kho |
| Dữ liệu | Cần biết và lưu bằng chứng nào? | Mã giữ, số lượng, hạn giữ, đơn và dòng đơn |
| Vai trò | Ai được quyết định hoặc thực hiện? | Kho xác nhận thực nhận; quản lý duyệt hoàn |

“CRM → Kho → ERP” là danh sách ứng dụng có kết nối, chưa phải bản đồ năng lực. “Quản lý khách hàng và cơ hội → Thực hiện cam kết với khách → Quản lý thu và công nợ” mới mô tả các khả năng cần có, nhưng vẫn cần phân rã để nhìn thấy trách nhiệm.

### Phạm vi phù hợp

Trong bài này, điểm bắt đầu là cơ hội được chấp nhận. Điểm kết thúc của luồng thuận là hàng đã được khách nhận, khoản thu được xác nhận và công nợ đã đối trừ. Luồng trả hàng được dùng để kiểm tra chiều ngược: giảm nghĩa vụ, nhận lại hàng, hoàn tiền và điều chỉnh chứng từ.

Không mở rộng sang mua hàng, sản xuất, tính thuế hoặc thiết kế toàn bộ sổ cái. Các nội dung đó chỉ được đưa vào khi phạm vi khảo sát yêu cầu.

## 2. Dựng bản đồ hai tầng

Tầng một gom các nhóm năng lực lớn. Tầng hai đủ cụ thể để xác định kết quả, hệ thống hỗ trợ và điểm bàn giao.

| Nhóm năng lực | Năng lực thành phần | Kết quả cần quan sát |
|---|---|---|
| Quản lý khách hàng và cơ hội | Nhận diện khách; quản lý cơ hội; chuyển cơ hội được chấp nhận | Khách và cơ hội có mã; có liên kết tới đơn phát sinh |
| Quản lý cam kết bán hàng | Tạo đơn và dòng đơn; xác định nghĩa vụ với khách; quản lý hủy, trả và đề nghị hoàn | Biết phải giao gì, số lượng nào và còn nghĩa vụ bao nhiêu |
| Quản lý tồn và thực hiện hàng | Theo dõi tồn đạt; giữ và giải phóng giữ; xuất hàng; tiếp nhận và kiểm hàng trả | Biết lượng vật lý, lượng đang giữ và lượng khả dụng |
| Quản lý thanh toán | Xác nhận thu; thực hiện hoàn đã duyệt; xác nhận kết quả giao dịch | Biết giao dịch thu, hoàn thực sự thành công hay còn chờ |
| Quản lý chứng từ và công nợ | Ghi nhận phải thu; đối trừ khoản thu; điều chỉnh khi trả; đối soát | Chứng từ nối được với nghiệp vụ và số dư được giải thích |

Một năng lực tốt có **đầu vào, kết quả và tiêu chí hoàn thành**. “Đồng bộ dữ liệu” thường là phương tiện hỗ trợ, không nên trở thành tên thay thế cho mọi năng lực nghiệp vụ.

Ví dụ, năng lực “xác nhận thu” không hoàn thành chỉ vì người bán bấm nút “khách đã trả”. Nó cần bằng chứng giao dịch thành công từ cổng thanh toán. Tương tự, kho gửi lệnh xuất chưa chứng minh khách đã nhận.

### Bản đồ năng lực không có nghĩa là một chuỗi cứng

Các nhóm trên có quan hệ nhưng không phải lúc nào cũng hoàn thành cùng lúc:

- Thu tiền có thể được xác nhận trước khi ERP lập chứng từ.
- Hàng vật lý có thể vẫn nằm trong kho nhưng không còn khả dụng vì đã được giữ.
- Trả hàng cần phối hợp nhiều năng lực; không phải chỉ sửa trạng thái đơn thành “đã hoàn”.
- Đối soát theo dõi chênh lệch giữa các nguồn, không sửa sự thật của hệ thống nguồn để làm các màn hình giống nhau.

Nếu cần diễn đạt thứ tự và điều kiện chờ, bổ sung sơ đồ tuần tự hoặc BPMN. Đừng dùng vị trí trái/phải trên bản đồ năng lực làm đặc tả thứ tự xử lý.

## 3. Gắn năng lực với hệ thống và nguồn có thẩm quyền

“Nguồn có thẩm quyền” là nơi được tin cậy để xác định **một sự thật cụ thể**. Không có một hệ thống đúng nhất cho mọi loại dữ liệu.

Trong tình huống bài học:

| Hệ thống | Trách nhiệm chính | Bằng chứng có thẩm quyền | Không được tự suy ra |
|---|---|---|---|
| CRM | Khách và cơ hội | Mã khách, mã cơ hội, việc chấp nhận cơ hội | Có cơ hội thắng không có nghĩa đã thu hoặc đã giao |
| Bán hàng | Xác định nghĩa vụ với khách | Đơn, dòng đơn, số lượng cam kết, yêu cầu trả và số tiền nghĩa vụ còn lại | Không tự xác nhận giao dịch cổng thành công |
| Kho | Tồn khả dụng và nghiệp vụ hàng | Giữ hàng, xuất thực tế, tiếp nhận, kiểm đạt và nhập lại | Tiếp nhận hàng chưa có nghĩa khoản hoàn đã thành công |
| Cổng thanh toán | Xác nhận thu và hoàn | Mã giao dịch, số tiền, kết quả cuối của giao dịch | Thu thành công không bảo đảm vẫn còn hàng để giao |
| ERP | Chứng từ và công nợ | Chứng từ phải thu, đối trừ, điều chỉnh và số dư | Một khoản có trên cổng chưa chắc đã được ERP ghi nhận |

Bán hàng có thể **đề nghị** hoàn theo nghĩa vụ với khách, nhưng người bán không có quyền tự ghi giao dịch cổng. ERP có thể nhập bằng chứng giao dịch để đối trừ, nhưng không được sửa giao dịch nguồn cho khớp số liệu.

### Khi hai màn hình khác nhau

Trước khi kết luận lỗi, hỏi ba câu:

1. Hai màn hình có nói về cùng một sự thật không? “Đã trả hàng” khác “đã hoàn tiền”.
2. Chúng có cùng thời điểm cập nhật không? Giao dịch có thể đã thành công nhưng bản sao chưa được cập nhật.
3. Mỗi kết luận dựa trên bằng chứng nào? Phải truy được mã nguồn, không chỉ dựa vào dòng chữ trên CRM.

Nếu CRM báo “đã hoàn” nhưng cổng còn chờ, hỗ trợ phải tra mã hoàn tại cổng; kế toán giữ dòng chờ đối soát. Không tạo lệnh hoàn thứ hai chỉ vì một màn hình chưa khớp.

## 4. Mô tả điểm bàn giao theo ý nghĩa nghiệp vụ

Mũi tên giữa hai hệ thống phải có tên dữ kiện hoặc yêu cầu. “Đồng bộ” quá chung để phát hiện thiếu trách nhiệm.

| Điểm bàn giao | Nội dung tối thiểu cần làm rõ |
|---|---|
| CRM → Bán hàng | Khách và cơ hội nào; điều kiện chuyển; đơn nào được tạo từ cơ hội |
| Bán hàng → Kho | Đơn và dòng đơn; mặt hàng; số lượng; hạn giữ; kết quả giữ hoặc từ chối |
| Kho → Bán hàng | Giữ thành công, đã giải phóng, thực xuất hoặc thực nhập; số lượng và mã chứng từ hàng |
| Bán hàng → Cổng | Yêu cầu thu hoặc hoàn; số tiền; mã yêu cầu; bằng chứng duyệt khi hoàn |
| Cổng → Bán hàng | Giao dịch và sự kiện nào; kết quả; số tiền; thời điểm nghiệp vụ |
| Bán hàng → ERP | Đơn, dòng, nghiệp vụ trả; giá trị nghĩa vụ và liên kết tới chứng từ cần lập |
| Cổng, Kho → ERP | Bảng kê giao dịch; số thực xuất, thực nhập; các mã để đối soát |

Đối với mỗi điểm bàn giao, BA cần ghi thêm:

- **Ai phát sinh và ai tiếp nhận:** bên phát sinh chịu trách nhiệm về dữ kiện nguồn; bên tiếp nhận chịu trách nhiệm áp dụng đúng.
- **Khóa nối:** mã nào cho phép truy từ đơn sang kho, giao dịch và chứng từ.
- **Điều kiện hoàn thành:** đã gửi yêu cầu, đã tiếp nhận hay đã xác nhận kết quả cuối.
- **Ngoại lệ:** gửi trùng, nhận muộn, thiếu liên kết hoặc không nhận được kết quả thì ai xử lý.
- **Dấu vết:** thời điểm nghiệp vụ, thời điểm tiếp nhận, người hoặc dịch vụ thực hiện và kết quả.

Ở mức BA, cần đặc tả được ý nghĩa và tiêu chí nghiệm thu trước khi bàn sâu về giao thức hay cấu trúc thông điệp.

### Phân biệt giao dịch với lần gửi thông điệp

Một giao dịch thu có thể được thông báo nhiều lần. Mỗi lần nhận thông điệp không phải một lần khách trả tiền.

Trong bài thực hành, sự kiện E7 của giao dịch GD42 được gửi lại. Bên tiếp nhận phải nhận ra E7 đã được áp dụng, lưu dấu lần nhận lại và không sinh thêm tác động nghiệp vụ. Khóa kiểm tra có thể là cặp nguồn phát và mã sự kiện; liên kết giao dịch GD42 còn giúp đối soát tổng số tiền.

Không dùng riêng số tiền để nhận diện trùng: hai giao dịch khác nhau có thể cùng giá trị. Cũng không xóa toàn bộ dấu vết lần nhận trùng, vì dấu vết đó giúp giải thích cách hệ thống xử lý.

## 5. Bài thực hành: một đơn hàng qua năm hệ thống

### Dữ kiện

Cửa hàng bán hai bộ hàng X, mỗi bộ 450.000 đồng. Tổng đơn là 900.000 đồng. Bỏ qua phí, thuế và chiết khấu. Mọi thời điểm dưới đây cùng ngày, theo giờ Việt Nam.

CRM quản lý khách và cơ hội; bán hàng xác định nghĩa vụ với khách; kho quản lý tồn khả dụng; cổng thanh toán xác nhận thu, hoàn; ERP quản lý chứng từ và công nợ.

| Thời điểm | Dữ kiện |
|---|---|
| 08:55 | Cơ hội CH42 của khách KH8 được chấp nhận tại CRM. |
| 09:00 | Bán hàng tạo đơn DH42 từ CH42, dòng L1 có 2 bộ X, hạn giữ đến 09:15. |
| 09:01 | Kho có 3 bộ đạt đầu ngày, tạo quyền giữ GH42 cho 2 bộ của DH42. |
| 09:05 và 09:06 | Cổng thu đủ 900.000 đồng bằng GD42, sự kiện E7; E7 được gửi lại lúc 09:06. |
| 10:00 và 11:00 | Kho xuất 2 bộ cho L1 bằng PX42 lúc 10:00; khách xác nhận nhận đủ lúc 11:00. |
| 11:02 | ERP lập HD42 ghi nhận phải thu 900.000 đồng và PT42 đối trừ khoản đã thu. |
| 15:00 | Bán hàng ghi TR42 cho việc khách trả 1 bộ; kho tiếp nhận bằng NK42, kiểm đạt rồi nhập lại. |
| 15:30 | ERP có DC42 giảm nghĩa vụ khách 450.000 đồng; cổng có HT42 hoàn đủ khoản này. |

Ràng buộc kiểm soát:

- Mỗi yêu cầu hoàn phải có người duyệt khác người đề nghị.
- Nhân viên kho xác nhận thực nhận. Kế toán đối soát độc lập.
- Người bán không có quyền tự ghi giao dịch cổng.
- Bài không cung cấp mã nhân viên hay phạm vi ủy quyền cụ thể; không tự kết luận một người có quyền chỉ dựa vào chức danh.

### Yêu cầu

1. Lập bản đồ hai tầng, tối đa năm nhóm năng lực chính. Gắn mỗi nhóm với hệ thống hỗ trợ và kết quả cần đạt.
2. Vẽ các điểm bàn giao từ CH42 đến thu tiền, ghi sổ và xử lý trả hàng. Phân biệt mũi tên yêu cầu với mũi tên xác nhận.
3. Tạo bảng nối mã để truy từ DH42/L1 đến khách, giữ hàng, xuất, thu, trả, nhập lại, hoàn và chứng từ ERP.
4. Lập ảnh chụp trạng thái của năm hệ thống tại 09:06, 11:02 và 15:30. Với kho, tách tồn vật lý, đang giữ và khả dụng. Với tiền, tách thu, hoàn, tiền thu ròng và công nợ.
5. Nêu ba điều kiện nghiệm thu chứng minh không ghi nhận thu hai lần và không hoàn khi thiếu bằng chứng duyệt.

Dừng ở đây để tự làm trước khi xem phần đối chiếu. Sơ đồ đẹp nhưng không giải thích được số lượng, số tiền và quyền quyết định vẫn chưa đạt.

## 6. Tự đối chiếu luồng chính

### 6.1. Bản đồ năng lực có lớp hệ thống hỗ trợ

```mermaid
flowchart TB
    subgraph MAP["Nhóm năng lực và năng lực thành phần"]
        A["Khách hàng và cơ hội<br/>Nhận diện khách · chấp nhận cơ hội"]
        B["Cam kết bán hàng<br/>Đơn và dòng đơn · nghĩa vụ · trả hàng"]
        C["Tồn và thực hiện hàng<br/>Giữ · giải phóng · xuất · nhận lại"]
        D["Thanh toán<br/>Xác nhận thu · hoàn đã duyệt"]
        E["Chứng từ và công nợ<br/>Ghi nhận · đối trừ · điều chỉnh · đối soát"]
    end
    CRM["CRM"] -. "hỗ trợ" .-> A
    SALES["Bán hàng"] -. "hỗ trợ" .-> B
    STOCK["Kho"] -. "hỗ trợ" .-> C
    PAY["Cổng thanh toán"] -. "hỗ trợ" .-> D
    ERP["ERP"] -. "hỗ trợ" .-> E
```

Sơ đồ này cố ý không đặt mũi tên trình tự giữa các năng lực. Các đường nét đứt biểu diễn hỗ trợ, không phải gửi thông điệp. Khi một năng lực có nhiều phần mềm cùng hỗ trợ, có thể nối thêm và ghi rõ vai trò của từng phần mềm.

Lớp bàn giao cho đúng ca DH42 có thể biểu diễn riêng:

```mermaid
flowchart LR
    CRM["CRM<br/>KH8 · CH42"] -->|"Chuyển cơ hội đã chấp nhận"| S["Bán hàng<br/>DH42 · L1 · TR42"]
    S -->|"Yêu cầu giữ, thực hiện hàng"| K["Kho<br/>GH42 · PX42 · NK42"]
    K -->|"Kết quả giữ, thực xuất, nhập lại đã kiểm"| S
    S -->|"Yêu cầu thu; yêu cầu hoàn đã duyệt"| P["Cổng<br/>GD42 · E7 · HT42"]
    P -->|"Xác nhận kết quả thu, hoàn"| S
    S -->|"Đơn và nghiệp vụ trả"| E["ERP<br/>HD42 · PT42 · DC42"]
    P -->|"Bảng kê giao dịch"| E
    K -->|"Số thực xuất và thực nhập"| E
```

Mũi tên nêu quan hệ nghiệp vụ, không khẳng định doanh nghiệp bắt buộc dùng kết nối trực tiếp giữa từng cặp ứng dụng. Nếu triển khai qua nền tảng tích hợp, trách nhiệm nguồn và ý nghĩa xác nhận vẫn phải giữ nguyên.

### 6.2. Bảng nối mã

| Đối tượng | Mã trong ca | Liên kết phải giữ | Dùng để trả lời |
|---|---|---|---|
| Khách và cơ hội | KH8, CH42 | CH42 thuộc KH8; DH42 phát sinh từ CH42 | Đơn đến từ khách và cơ hội nào? |
| Đơn và dòng | DH42, L1 | L1 thuộc DH42, mặt hàng X, số lượng 2 | Nghĩa vụ giao ban đầu là gì? |
| Quyền giữ | GH42 | DH42/L1, số lượng giữ 2, hạn 09:15 | Hàng nào dành cho đơn, đến khi nào? |
| Xuất hàng | PX42 | DH42/L1, số lượng xuất 2 | Đã xuất bao nhiêu? |
| Thu và thông báo thu | GD42, E7 | GD42 gắn DH42, 900.000 đồng; E7 thông báo GD42 | Đã thu thực sự mấy lần? |
| Phải thu và đối trừ | HD42, PT42 | DH42, khoản phải thu 900.000 đồng và GD42 | Khoản thu được đối trừ vào đâu? |
| Trả và nhập lại | TR42, NK42 | DH42/L1, trả 1; NK42 xác nhận thực nhận và kiểm đạt 1 | Có đủ căn cứ tăng tồn đạt không? |
| Điều chỉnh nghĩa vụ | DC42 | TR42, HD42 và DH42/L1, giá trị 450.000 đồng | Nghĩa vụ giảm vì nghiệp vụ nào? |
| Hoàn | HT42 | TR42, GD42, số tiền 450.000 đồng và bằng chứng duyệt | Khoản hoàn nào đã kết thúc? |

Đây là các liên kết nghiệp vụ phải truy được, không phải khẳng định mọi hệ thống đã có đủ cột dữ liệu này. Nếu khảo sát thấy thiếu liên kết, BA ghi thành khoảng trống cần xử lý. Không giả định mã chứng từ của các hệ thống luôn giống nhau.

Với bằng chứng duyệt, bài chưa cho mã cụ thể. Sản phẩm BA phải nêu các thuộc tính cần lưu: người đề nghị, người duyệt, phạm vi ủy quyền, thời điểm, kết quả và phiên bản nội dung được duyệt.

### 6.3. Trạng thái theo thời điểm

Bảng dưới chỉ khẳng định các sự thật đề bài đã cho. Không tự thêm hoạt động đồng bộ CRM hoặc tự đặt tên trạng thái kỹ thuật mà hệ thống chưa có.

| Hệ thống hoặc đại lượng | 09:06 | 11:02 | 15:30 |
|---|---|---|---|
| CRM | KH8, CH42 đã được chấp nhận và có đơn phát sinh DH42 | Vẫn là nguồn khách/cơ hội; không có dữ kiện mới về cập nhật CRM | Không đủ dữ kiện để khẳng định CRM đã hiển thị trả hoặc hoàn |
| Bán hàng | DH42/L1: nghĩa vụ 2 bộ, 900.000 đồng; đã có bằng chứng thu; chưa xuất | Đã xuất 2, khách đã nhận đủ; có chứng từ và khoản thu đã đối trừ | TR42 trả 1; nghĩa vụ bán ròng 1 bộ, 450.000 đồng; HT42 hoàn xong |
| Kho | Vật lý 3; đang giữ 2; khả dụng 1 | Vật lý 1; đang giữ 0; khả dụng 1 | Tồn đạt 2; đang giữ 0; khả dụng 2 sau nhập lại 1 bộ đạt |
| Cổng thanh toán | Một giao dịch GD42 thành công, thu 900.000 đồng; E7 nhận hai lần | Thu 900.000 đồng; chưa có hoàn | Thu 900.000, hoàn HT42 450.000; tiền thu ròng 450.000 đồng |
| ERP | Đề bài chưa có chứng từ HD42/PT42 tại thời điểm này; không được xem khoản chưa ghi là không tồn tại | HD42: phải thu 900.000; PT42 đối trừ 900.000; công nợ còn 0 | DC42 giảm nghĩa vụ 450.000, hoàn đủ đã được đối soát; công nợ cuối còn 0 |

Tại 15:30, kết luận “công nợ còn 0” bao gồm cả tác động giảm nghĩa vụ và thanh toán khoản phải trả lại khách. Chỉ nhìn phép tính “900.000 phải thu − 900.000 đã thu − 450.000 điều chỉnh” sẽ còn một khoản có cho khách 450.000, chưa phản ánh việc hoàn đã hoàn tất.

Các phép kiểm tra đơn giản:

- **Kho:** 3 bộ đầu ngày − 2 xuất + 1 nhập lại đạt = 2 bộ tồn đạt cuối ca.
- **Bán ròng:** 2 bộ đã giao − 1 bộ trả = 1 bộ.
- **Nghĩa vụ ròng:** 900.000 − 450.000 = 450.000 đồng.
- **Tiền thu ròng:** 900.000 − 450.000 = 450.000 đồng.
- **Thu trùng:** hai lần nhận E7 vẫn chỉ có một tác động thu 900.000 đồng.

“Tiền thu ròng” ở đây là kết quả thu trừ hoàn của ca, không phải lợi nhuận. Bài bỏ qua thuế, phí và không đủ dữ kiện để xác định giá vốn hoặc toàn bộ bút toán kế toán.

### 6.4. Điều kiện nghiệm thu có thể kiểm tra

| Điều kiện | Kết quả mong đợi |
|---|---|
| Áp dụng E7 lần đầu rồi nhận lại cùng sự kiện | Có dấu vết hai lần nhận nhưng chỉ một giao dịch thu được áp dụng; tổng thu vẫn 900.000 đồng |
| Tra DH42/L1 sau hoàn | Truy được TR42, NK42, DC42, HT42 và GD42; số lượng trả 1, hoàn 450.000 đồng |
| Người đề nghị tự duyệt yêu cầu hoàn | Bị từ chối; không phát sinh lệnh hoàn hợp lệ từ phê duyệt đó |
| Thiếu bằng chứng duyệt hoặc người duyệt ngoài phạm vi còn hiệu lực | Chưa đủ điều kiện thực hiện hoàn; ghi rõ lý do và không bỏ qua kiểm soát |
| Chưa có xác nhận cổng hoàn thành công | Không kết luận tiền thu ròng đã giảm; giữ trạng thái chờ và đối soát |

Các điều kiện này kiểm tra trách nhiệm của năng lực, không chỉ việc giao diện có nút hoặc trường trạng thái.

## 7. Kiểm tra ranh giới bằng nhánh thu tiền đến muộn

Đây là **nhánh độc lập**, bắt đầu lại từ 09:01. Không mang kết quả xuất, trả hay hoàn của luồng chính sang nhánh này.

### Đề bài nhánh

- Không có E7 trước hạn giữ.
- Lúc 09:15, kho giải phóng quyền giữ.
- Lúc 09:16, toàn bộ hàng được bán cho người khác.
- Lúc 09:18, mới nhận được kết quả thu 900.000 đồng.
- Chính sách không cho bán âm và không chờ bổ sung hàng.

Hãy ghi trên bản đồ: năng lực nào phát hiện không thể thực hiện đơn, ai xác minh khoản thu, ai đề nghị và duyệt hoàn, ai thông báo cho khách. Không tự giả định khoản hoàn đã thành công.

### Tự đối chiếu nhánh

Kho là nguồn xác nhận quyền giữ đã hết và không còn hàng khả dụng. Bán hàng xác định không thể thực hiện cam kết của DH42 theo chính sách đã cho. Kết quả thu đến muộn không được làm sống lại GH42 hoặc tạo xuất hàng khi tồn không cho phép.

Phân công xử lý hợp lý cho bài giả lập:

1. **Kế toán hoặc vai trò thanh toán được phân quyền** tra GD42 tại cổng, xác minh số tiền, trạng thái cuối và liên kết DH42. Ghi riêng thời điểm nhận kết quả 09:18; không tự coi đây là thời điểm khách thực sự trả tiền vì đề chưa cung cấp thời điểm đó.
2. **Bán hàng** ghi nhận không thể giao, lập đề nghị hoàn đủ 900.000 đồng với mã yêu cầu riêng, liên kết GD42 và lý do hết hàng.
3. **Quản lý có thẩm quyền, khác người đề nghị** duyệt theo phạm vi còn hiệu lực. Dịch vụ hoặc vai trò thanh toán được cấp quyền thực hiện yêu cầu tại cổng; người bán không tự ghi giao dịch cổng.
4. **Bán hàng hoặc hỗ trợ khách hàng** thông báo đơn không thể giao do quyền giữ đã hết và hết hàng; nói rõ việc hoàn đang được xử lý hoặc đã được xác nhận, đúng với bằng chứng hiện có.
5. **Kế toán** theo dõi tới kết quả cuối và xử lý chứng từ, công nợ phù hợp với thực tế ghi nhận. Đề bài không cho các chứng từ ERP của nhánh, nên không tự tái sử dụng HD42/PT42/DC42 của luồng chính như thể chúng đã phát sinh.

Ở 09:18, nếu mới xác nhận thu và chưa xác nhận hoàn, tiền thu ròng vẫn là 900.000 đồng. Chỉ sau khi cổng xác nhận hoàn đủ mới kết luận tiền thu ròng bằng 0. Trong thời gian chờ, giữ một hồ sơ đang xử lý, không tạo lệnh hoàn mới chỉ vì chưa thấy kết quả.

Nội dung thông báo trong bài là bản mô phỏng, không phải yêu cầu liên hệ khách thật. Ví dụ khi chưa hoàn xong:

> Khoản thanh toán 900.000 đồng đã được xác nhận, nhưng đơn không thể giao vì hết hàng sau khi hết thời hạn giữ. Yêu cầu hoàn đủ đang được xử lý. Bộ phận hỗ trợ sẽ cập nhật khi có xác nhận hoàn.

Không hứa một thời hạn tiền về tài khoản khi chưa có dữ kiện về thời gian xử lý.

## 8. Hoàn thiện sản phẩm BA

Một bản đồ có thể dùng trong khảo sát hoặc đánh giá thay đổi nên đi kèm bốn tài liệu ngắn:

| Tài liệu | Nội dung tối thiểu |
|---|---|
| Danh mục năng lực | Tên, kết quả, phạm vi, đơn vị chịu trách nhiệm và hệ thống hỗ trợ |
| Ma trận trách nhiệm dữ liệu | Sự thật nào thuộc nguồn nào; ai có quyền tạo, sửa, xác nhận; bản sao nào chỉ để đọc |
| Danh mục bàn giao và nối mã | Yêu cầu, xác nhận, khóa liên kết, điều kiện kết thúc và cách xử lý ngoại lệ |
| Nhật ký quyết định và kiểm soát | Quy tắc đã thống nhất, người phê duyệt, bằng chứng, câu hỏi còn mở và tiêu chí nghiệm thu |

Ma trận quyền cần xét **hành động, phạm vi dữ liệu và bằng chứng**, không chỉ tên vai trò:

- Bán hàng đề nghị trả trong cửa hàng phụ trách, không tự duyệt.
- Kho xác nhận thực nhận tại kho được giao, không sửa giá hoàn hoặc tạo HT42.
- Quản lý chỉ duyệt trong phạm vi ủy quyền còn hạn và không duyệt đề nghị của mình.
- Kế toán đối soát độc lập trong đơn vị được phân quyền, không chỉnh giao dịch nguồn cho khớp.

Để đánh giá sau thay đổi, có thể theo dõi thời gian từ lúc nhận xác nhận thu tới khi ERP đối trừ, tỷ lệ giao dịch thiếu liên kết, số tác động thu bị ghi trùng và số đơn thu thành công nhưng không thể giao. Mỗi chỉ số phải ghi rõ mốc bắt đầu, kết thúc, mẫu số và cách xử lý hồ sơ còn chờ; dữ kiện của một đơn không đủ chứng minh hệ thống đã cải thiện.

### Tự kiểm tra trước khi bàn giao

- Bản đồ mô tả khả năng nghiệp vụ hay chỉ liệt kê phần mềm?
- Mỗi sự thật quan trọng đã có một nguồn có thẩm quyền chưa?
- Có phân biệt đã yêu cầu, đã xác nhận và đã đối soát không?
- Có truy được từ dòng đơn tới hàng, tiền và chứng từ không?
- Có giải thích được E7 gửi lại mà tiền không tăng không?
- Nhánh đến muộn có ngăn bán âm và theo dõi hoàn tới kết quả cuối không?
- Quyền duyệt, thực nhận và đối soát có được tách rõ không?

**Điểm cốt lõi:** bản đồ năng lực giúp BA nhìn thấy doanh nghiệp cần làm gì; lớp hệ thống, dữ liệu và kiểm soát cho biết điều đó được thực hiện và chứng minh ở đâu. Hãy kiểm tra bản đồ bằng một giao dịch đi hết vòng đời, thay vì đánh giá nó chỉ qua số ô và số mũi tên.
