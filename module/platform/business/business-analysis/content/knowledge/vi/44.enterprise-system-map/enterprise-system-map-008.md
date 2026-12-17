# Đặc tả xử lý thanh toán thành công đến muộn khi quyền giữ hàng đã hết

## Mục tiêu bài học

Trong bản đồ hệ thống doanh nghiệp, một đơn hàng không có một trạng thái duy nhất dùng chung cho mọi hệ thống. Cổng thanh toán có thể xác nhận đã thu tiền, trong khi kho không còn hàng dành cho đơn đó. BA phải đặc tả cách kết thúc tình huống này mà không bán âm, không mất dấu tiền và không hoàn hai lần.

Sau bài học, người học có thể:
- Phân biệt thời điểm phát sinh giao dịch, thời điểm nhận thông báo và thời điểm hết quyền giữ hàng.
- Xác định hệ thống có thẩm quyền cho từng dữ kiện và người chịu trách nhiệm xử lý ngoại lệ.
- Viết quy tắc chuyển trạng thái, điều kiện hoàn tiền, kiểm soát quyền và tiêu chí nghiệm thu có thể kiểm chứng.
- Theo dõi thời gian chờ, đối soát độc lập và bằng chứng đóng hồ sơ.

## 1. Tình huống dùng xuyên suốt

Cửa hàng bán hai bộ hàng X, mỗi bộ 450.000 đồng, tổng đơn DH42 là **900.000 đồng**. Bỏ qua phí, thuế và chiết khấu. Mọi thời điểm dưới đây cùng ngày, theo giờ Việt Nam.

Trước đó, CRM có khách KH8 và cơ hội CH42 đã được chấp nhận lúc 08:55. Hệ thống bán hàng tạo DH42, dòng L1, số lượng 2 lúc 09:00; hạn giữ hàng là 09:15. Từ 09:01, xét **nhánh độc lập** sau:

| Thời điểm | Dữ kiện |
|---|---|
| 09:01 | Kho có 3 bộ đạt, giữ 2 bộ cho DH42 qua GH42; còn 1 bộ khả dụng. |
| Trước hạn | Không nhận được sự kiện thu thành công E7 trước khi hết hạn giữ. |
| 09:15 | Kho giải phóng quyền giữ GH42. |
| 09:16 | Hàng đã bán hết cho người khác; không còn hàng khả dụng để cấp cho DH42. |
| 09:18 | Nhận được kết quả thu thành công 900.000 đồng liên quan đến GD42. |

Chính sách của bài: **không bán âm, không chờ bổ sung hàng**. Vì vậy không xuất hàng cho DH42; cần xác minh khoản thu và tổ chức hoàn đủ khi xác nhận tiền đã thu.

Đây không phải nhánh giao hàng thành công rồi trả một bộ. Không lấy phiếu xuất, hóa đơn hay khoản hoàn 450.000 đồng của nhánh đó đưa vào đây. Cũng không cộng các lần hoàn của bài thực hành khác vào GD42.

### Điều biết được và điều chưa biết

- 09:18 là lúc nhận kết quả, **chưa đủ để kết luận** cổng thực sự thu tiền lúc 09:18. Cần lưu riêng thời điểm giao dịch do cổng cung cấp.
- Không nhận được E7 trước 09:15 không chứng minh giao dịch chưa thu hoặc đã thất bại.
- “Bán hết” xác định không còn tồn khả dụng cho DH42. Nếu chưa có dữ liệu thực xuất cho đơn của người khác, không tự suy ra tồn vật lý bằng 0.
- Chưa có thời điểm phê duyệt, gửi lệnh hoàn hoặc xác nhận hoàn. Không tự đặt kết quả hoàn thành tại 09:18.

## 2. Không đồng nhất thành công thanh toán với thành công đơn hàng

Một bản đặc tả yếu thường có quy tắc: “nhận thanh toán thành công thì chuyển đơn sang đã xác nhận”. Quy tắc này bỏ qua việc quyền giữ hàng có thể đã hết.

Hãy tách tối thiểu ba trục trạng thái:

| Trục | Trạng thái phù hợp trong tình huống | Nguồn xác nhận |
|---|---|---|
| Khả năng thực hiện đơn | Hết quyền giữ, không thể cấp hàng theo chính sách | Bán hàng phối hợp kho |
| Tiền thu | Chờ xác minh, sau đó đã thu nếu GD42 được xác nhận hợp lệ | Cổng thanh toán |
| Hoàn tiền | Chưa đề nghị → chờ bổ sung/chờ duyệt → chờ kết quả → đã hoàn | Quy trình duyệt và cổng thanh toán |

Tại một thời điểm, DH42 có thể đồng thời là “không thể giao”, “đã thu 900.000” và “đang chờ hoàn”. Đây là trạng thái nghiệp vụ hợp lệ, không phải lỗi cần che đi bằng cách sửa giao dịch thu thành thất bại.

**Các bất biến cần giữ:**

1. Một kết quả thu đến muộn không phục hồi quyền giữ GH42 đã hết.
2. Không tạo xuất kho cho DH42 khi không có quyền cấp hàng hợp lệ.
3. Bằng chứng thu thật phải được lưu, kể cả khi đơn không được thực hiện.
4. Chỉ công bố đã hoàn sau xác nhận hoàn thành có thẩm quyền từ cổng.
5. Tổng tiền đã hoàn và tiền đang dành cho các yêu cầu hoàn chưa kết thúc không được vượt số tiền đã thu có thể hoàn.
6. Người đề nghị không được duyệt chính yêu cầu của mình; người bán không tự ghi giao dịch cổng.
7. CRM phản ánh kết quả để phục vụ khách, không thay thế nguồn xác nhận tiền hay tồn.

## 3. Phân định trách nhiệm giữa năm hệ thống

| Hệ thống | Có thẩm quyền đối với | Không được dùng làm căn cứ thay thế |
|---|---|---|
| CRM | Khách KH8, cơ hội CH42, lịch sử chăm sóc và nội dung thông báo | Nhãn “đã hoàn” trên CRM không chứng minh cổng đã hoàn |
| Bán hàng | DH42/L1, nghĩa vụ với khách, quyết định không tiếp tục giao theo chính sách, hồ sơ đề nghị hoàn | Không tự tuyên bố đã thu hoặc đã hoàn khi thiếu bằng chứng cổng |
| Kho | GH42, hạn giữ, lượng đang giữ và lượng khả dụng; thực xuất/thực nhập nếu có | Không sửa số tiền hoàn, không tạo giao dịch hoàn |
| Cổng thanh toán | GD42, trạng thái thu, giao dịch hoàn và kết quả cuối | Không quyết định kho còn hàng hoặc đơn có được giao không |
| ERP | Ghi nhận tiền/chứng từ theo quy trình kế toán, công nợ và đối soát | Không sửa giao dịch nguồn để làm cho số liệu khớp |

Về vai trò con người:
- **Bộ phận vận hành thanh toán** được phân quyền tra cứu GD42 tại cổng, kiểm tra số tiền và mã liên kết. Nếu đơn vị không có bộ phận riêng, phải chỉ định rõ vai trò thực hiện thay thế trong đặc tả.
- **Bán hàng/chăm sóc khách** lập hồ sơ ngoại lệ, đề nghị hoàn và thông báo cho khách bằng trạng thái đã xác minh.
- **Trưởng bộ phận** duyệt yêu cầu 900.000 đồng khi đủ điều kiện, khác người đề nghị và có thẩm quyền còn hiệu lực.
- **Kế toán** đối soát độc lập với dữ liệu nguồn và bảng kê; không tự sửa giao dịch thu/hoàn tại cổng.
- **Dịch vụ tích hợp được cấp quyền** gửi lệnh hoàn sau duyệt. Quyền lập đề nghị trên bán hàng không đồng nghĩa với quyền tự ghi giao dịch tại cổng.

## 4. Luồng xử lý chuẩn và các điểm dừng

### Bước 1: Tiếp nhận nhưng chưa kết luận quá sớm

Lưu thông báo đến muộn cùng mã nguồn, mã sự kiện nếu có, GD42, giờ nhận, giờ phát sinh do cổng cung cấp và nội dung cần đối chiếu. Xác thực nguồn theo cơ chế tích hợp đã thống nhất.

Tra giao dịch qua kênh có thẩm quyền của cổng khi thông báo chưa đủ bằng chứng. Không dựa duy nhất vào ảnh chuyển khoản, thông tin khách tự nhập hoặc trạng thái CRM.

Phải kiểm tra:
- GD42 thuộc đúng DH42 và đơn vị nhận tiền.
- Trạng thái cổng thực sự là đã thu, không chỉ là yêu cầu thanh toán hoặc giao dịch đang xử lý.
- Số tiền là số nguyên dương, bằng 900.000 đồng và đúng tiền tệ VND.
- Giao dịch chưa được ghi nhận trùng, chưa có yêu cầu hoàn tương đương đang xử lý.

Nếu sai mã liên kết, sai số tiền hoặc chưa xác minh được nguồn, đưa vào hàng chờ ngoại lệ có người phụ trách. **Không tự động hoàn vào một đơn khác và không đánh dấu thanh toán thất bại.**

### Bước 2: Kiểm tra khả năng thực hiện đơn theo trạng thái có thẩm quyền

Bán hàng tra kho để xác nhận GH42 đã hết và không còn tồn khả dụng cho DH42. Lưu kết quả kiểm tra, phiên bản hoặc mốc xác nhận phù hợp với giao diện tích hợp.

Ở nhánh này, kho đã giải phóng lúc 09:15 và hàng đã bán hết lúc 09:16. Kết luận là không thể cấp hàng cho DH42. Không:
- Chuyển thẳng sang sẵn sàng giao chỉ vì vừa nhận kết quả thu.
- Lấy lại hàng đã cam kết cho khách khác.
- Tạo lượng tồn âm hoặc kéo dài GH42 ngược về quá khứ.
- Để khách chờ nhập hàng, trái với chính sách đã cho.

Với thông báo đúng sát ranh giới hết hạn, đặc tả phải yêu cầu một quyết định nhất quán giữa xử lý thanh toán và giải phóng giữ hàng. Không cho cả hai luồng cùng thành công dựa trên hai bản dữ liệu cũ. Trong ca đã cho, việc hết quyền giữ và hết hàng đã được xác nhận nên không còn lựa chọn giao hàng.

### Bước 3: Chuyển sang nghĩa vụ hoàn đủ

Giữ nguyên khoản thu GD42 đã xác minh. Bán hàng ghi nhận lý do không thể giao và lập một ý định hoàn đủ 900.000 đồng, liên kết với DH42/L1, GD42 và bằng chứng GH42 hết hạn.

Ví dụ **mã đề xuất cho thiết kế**, không phải mã đã có trong dữ liệu:
- Hồ sơ ngoại lệ: EX-DH42-MUON.
- Yêu cầu hoàn: YC-HOAN-DH42-MUON.
- Mã giao dịch hoàn: lấy mã cổng trả về khi có, không tự coi mã yêu cầu nội bộ là bằng chứng đã hoàn.

Không dùng phiếu trả hàng làm bằng chứng bắt buộc trong nhánh này vì DH42 chưa được giao. Hồ sơ cần thể hiện đúng nguyên nhân: đã thu tiền nhưng không thể cấp hàng sau khi quyền giữ hết.

### Bước 4: Kiểm tra hồ sơ trước khi chọn cấp duyệt

Thứ tự kiểm tra là một phần của yêu cầu nghiệp vụ, không chỉ là bố cục giao diện:

| Thứ tự | Điều kiện | Kết quả |
|---|---|---|
| 1 | Số tiền không phải số nguyên dương | Từ chối dữ liệu không hợp lệ, chưa chọn cấp duyệt |
| 2 | Số tiền hợp lệ nhưng thiếu chứng từ/bằng chứng bắt buộc | Trả người đề nghị bổ sung, chưa chọn cấp duyệt |
| 3 | Hợp lệ, đủ chứng từ, dưới 20.000.000 đồng | Chọn trưởng bộ phận có thẩm quyền |
| 4 | Hợp lệ, đủ chứng từ, từ 20.000.000 đồng | Chọn giám đốc có thẩm quyền |

Sau khi xác định cấp, vẫn phải kiểm tra người duyệt khác người đề nghị, phạm vi đơn vị/cửa hàng và hiệu lực ủy quyền tại giờ duyệt. Nếu không có người duyệt hợp lệ, giữ ở hàng chờ phân công đúng thẩm quyền; không bỏ qua kiểm soát.

Với hồ sơ 900.000 đồng của DH42, khi đủ bằng chứng và không vượt số dư có thể hoàn, cấp đúng là **trưởng bộ phận**. Giá trị đúng 20.000.000 đồng thuộc cấp giám đốc, không thuộc cấp trưởng bộ phận.

### Bước 5: Gửi lệnh và theo dõi đến kết quả cuối

Sau phê duyệt hợp lệ, dịch vụ tích hợp gửi một lệnh hoàn cho GD42. Liên kết yêu cầu nội bộ với mã giao dịch hoàn của cổng ngay khi nhận được.

Phân biệt ba kết quả:
- **Đang xử lý/chưa rõ:** cổng đã nhận hoặc cuộc gọi bị gián đoạn, nhưng chưa có kết quả cuối. Giữ chờ và tra cứu bằng mã đã lưu.
- **Hoàn thành:** cổng xác nhận hoàn thành đúng GD42, số tiền và tiền tệ.
- **Thất bại đã xác nhận:** xử lý theo nguyên nhân, phân công người phụ trách; chỉ gửi lại theo chính sách thử lại đã thống nhất, không tạo một khoản hoàn độc lập bằng thao tác tùy ý.

Không thấy phản hồi không có nghĩa là lệnh chưa đến cổng. Trước khi thử lại, phải tra trạng thái của ý định hoàn cũ. Nếu API có khóa chống xử lý lặp, dùng đúng cam kết của cổng cho cùng ý định; nếu không có, không tự động gửi lại khi kết quả còn bất định.

### Bước 6: Đối soát và đóng hồ sơ

Kế toán đối chiếu ít nhất:
- Khoản thu GD42 được ghi nhận một lần, 900.000 đồng.
- Một ý định hoàn đủ được duyệt hợp lệ và liên kết tới giao dịch hoàn thực tế.
- Tổng hoàn thành công bằng 900.000 đồng, không vượt khoản thu.
- Không có xuất kho cho DH42 và không có yêu cầu hoàn thứ hai còn mở cho cùng nghĩa vụ.

ERP phải giữ dấu vết tiền đã nhận trong lúc chưa hoàn. Cách dùng tài khoản chờ xử lý hay khoản khách trả trước theo quy trình kế toán của đơn vị; BA không tự xóa khoản thu chỉ vì đơn không giao được. Không tự sinh chứng từ giao hàng của nhánh khác.

Chỉ đóng toàn bộ hồ sơ khi có kết quả cuối, cập nhật nghĩa vụ với khách, thông báo đúng trạng thái và hoàn tất đối soát. Có thể phân biệt “cổng đã hoàn” với “đối soát đã xong” để tránh che một việc còn dang dở.

## 5. Sơ đồ tuần tự mức nghiệp vụ

```mermaid
sequenceDiagram
    participant K as Kho
    participant B as Bán hàng / vận hành
    participant C as Cổng thanh toán
    participant D as Người duyệt
    participant E as ERP / kế toán
    participant H as Khách

    K->>K: 09:15 giải phóng GH42
    K->>K: 09:16 hàng đã bán hết cho người khác
    C-->>B: 09:18 kết quả thu 900.000, GD42
    B->>C: Xác minh GD42 khi cần
    C-->>B: Bằng chứng thu và thông tin giao dịch
    B->>K: Tra GH42 và khả năng cấp cho DH42
    K-->>B: Giữ đã hết, không còn khả dụng cho DH42
    B->>B: Không giao; lập một yêu cầu hoàn đủ
    B-->>H: Thông báo không thể giao và trạng thái xử lý tiền
    B->>B: Kiểm tra số tiền, chứng từ và chống trùng
    B->>D: Trình đúng cấp, người duyệt khác người đề nghị
    D-->>B: Phê duyệt hợp lệ
    B->>C: Tích hợp gửi lệnh hoàn cho GD42
    C-->>B: Mã hoàn / trạng thái đang xử lý
    B->>E: Cung cấp mã nối và bằng chứng để theo dõi
    C-->>B: Xác nhận hoàn thành
    C-->>E: Bảng kê thu và hoàn
    E->>E: Đối soát độc lập
    B-->>H: Thông báo kết quả hoàn đã xác nhận
```

Sơ đồ biểu diễn đường thành công của việc khắc phục, không có nghĩa mọi bước diễn ra ngay lúc 09:18. Nhánh thiếu chứng từ dừng trước khi trình duyệt; nhánh cổng chưa rõ kết quả dừng trước khi thông báo đã hoàn.

## 6. Hợp đồng dữ liệu và chống xử lý lặp

### 6.1. Bảng nối mã tối thiểu

| Nhóm dữ liệu | Nội dung cần lưu | Mục đích |
|---|---|---|
| Khách và cơ hội | KH8, CH42 | Tìm đúng người cần chăm sóc, không tạo cơ hội bán thành công lần nữa |
| Đơn và dòng | DH42, L1, số lượng 2 | Xác định nghĩa vụ hàng hóa ban đầu |
| Quyền giữ | GH42, hạn 09:15, kết quả giải phóng | Chứng minh không còn quyền cấp theo giữ cũ |
| Khoản thu | GD42, 900.000, VND, trạng thái cổng | Xác định tiền thật đã thu |
| Sự kiện | Nguồn, mã sự kiện nếu có, giờ phát sinh, giờ nhận | Phát hiện gửi lại và nhận muộn |
| Ngoại lệ và yêu cầu hoàn | Mã riêng, lý do, số tiền, người đề nghị, trạng thái | Giữ một ý định xử lý cho một nghĩa vụ |
| Phê duyệt | Người duyệt, cấp, phạm vi, phiên bản ủy quyền, giờ duyệt | Chứng minh đúng cấp và tách nhiệm vụ |
| Giao dịch hoàn | Mã cổng, mã yêu cầu, GD42 gốc, số tiền, trạng thái cuối | Tra cứu khi thông báo thiếu hoặc gửi lặp |
| Đối soát | Mã dòng bảng kê/chứng từ, người đối soát, giờ và kết luận | Chứng minh đóng hồ sơ bằng nguồn độc lập |

Đặc tả phải phân biệt **mã thông báo** với **mã giao dịch**. Một thông báo gửi lại không tạo khoản thu mới; nhiều thông báo khác mã về cùng GD42 cũng không tự động tạo nhiều khoản thu.

### 6.2. Các hàng rào chống trùng

- Chống lặp tiếp nhận theo cặp nguồn và mã sự kiện khi hợp đồng có mã ổn định.
- Chống lặp nghiệp vụ theo GD42 và loại kết quả thu, ngay cả khi cổng phát nhiều thông báo khác nhau.
- Chỉ có một ý định hoàn đủ đang hoạt động cho ngoại lệ này. Kiểm tra đồng thời khi hai người hoặc hai luồng cùng lập yêu cầu.
- Dành trước hạn mức hoàn cho yêu cầu đã được chấp nhận để xử lý; tính cả khoản đang chờ kết quả, không chỉ khoản đã hoàn thành công.
- Khi nhận lại kết quả cuối, cập nhật hồ sơ cũ; không tạo giao dịch tiền hoặc gửi tin xác nhận mới một cách mù quáng.
- Thông báo cũ đến sau không được làm trạng thái “đã hoàn thành” lùi về “đang xử lý”. Kết quả mâu thuẫn phải tra cổng và ghi ngoại lệ.

Với nhánh này, nếu chưa có hoàn nào khác, mức hoàn đủ là 900.000 đồng. Sau khi một yêu cầu 900.000 đồng đang xử lý được ghi nhận, không còn hạn mức để mở một yêu cầu hoàn độc lập thứ hai. Chỉ giải phóng phần dành trước khi đã xác định yêu cầu cũ không thể phát sinh khoản hoàn, theo bằng chứng và quy trình đã thống nhất.

## 7. Bảng quyết định cho ngoại lệ đến muộn

Tách hai quyết định theo giai đoạn. Trong mỗi bảng, đọc từ trên xuống và dừng ở dòng đầu tiên phù hợp. Kiểm tra nguồn hợp lệ trước khi áp dụng quy tắc chống trùng cho một thông báo.

### 7.1. Tiếp nhận kết quả thu

| Ưu tiên | Tình trạng | Xử lý bắt buộc |
|---|---|---|
| 1 | Nguồn, mã nối, số tiền hoặc trạng thái thu chưa xác minh được | Hàng chờ xác minh; chưa kết luận đã thu, chưa tự động hoàn |
| 2 | Kết quả thu hợp lệ nhưng thông báo/khoản thu GD42 đã xử lý | Ghi vết lần nhận; trả kết quả đã có; không ghi thu hay tạo ý định hoàn thêm |
| 3 | Thu được xác nhận lần đầu; quyền giữ đã hết; không còn khả dụng cho DH42 | Ghi thu một lần; không giao; tạo hoặc liên kết ý định hoàn đủ theo kiểm soát chống trùng |

Bảng này dành cho nhánh không thể cấp hàng đã xác nhận, không thay thế quy trình xử lý thanh toán của các đơn còn quyền giữ hợp lệ.

### 7.2. Theo dõi ý định hoàn đã tồn tại

| Ưu tiên | Tình trạng | Xử lý bắt buộc |
|---|---|---|
| 1 | Cổng xác nhận hoàn thành đúng yêu cầu | Cập nhật hoàn thành một lần; chuyển đối soát và thông báo kết quả |
| 2 | Cổng xác nhận thất bại cuối | Giao người xử lý nguyên nhân; không nói đã hoàn, không tạo khoản hoàn độc lập tùy ý |
| 3 | CRM nói đã hoàn nhưng cổng còn chờ hoặc chưa rõ | Điều chỉnh thông tin theo nguồn đã xác minh; giữ dòng chờ đối soát, không gửi lệnh thứ hai |
| 4 | Chưa có kết quả cuối, không thuộc các dòng trên | Giữ trạng thái chờ; tra mã hoàn hoặc mã yêu cầu cũ, không mở ý định hoàn mới |

Thông báo hoàn phải được xác minh và khớp với yêu cầu trước khi dùng bảng 7.2. Nếu thông tin cổng mâu thuẫn với kết quả cuối đã lưu, giữ bằng chứng và chuyển tra soát, không tự ghi đè trạng thái theo thứ tự nhận.

## 8. Thông báo khách và quy tắc không hứa quá mức

Người chịu trách nhiệm thông báo là bán hàng/chăm sóc khách, sử dụng thông tin được vận hành thanh toán xác minh. Ghi lại kênh, thời điểm, nội dung và hồ sơ liên quan trong CRM.

**Mẫu khi đã xác minh thu nhưng chưa hoàn xong:**

> Đơn DH42 không thể giao vì thời hạn giữ hàng đã kết thúc và hàng không còn khả dụng. Chúng tôi đã xác nhận khoản thanh toán 900.000 đồng và đang xử lý hoàn đủ. Chúng tôi sẽ cập nhật khi có xác nhận kết quả hoàn tiền.

Chỉ nói “đã gửi yêu cầu hoàn tới cổng” khi lệnh thực sự đã được gửi, không dùng câu đó khi hồ sơ còn chờ duyệt. Không công bố ngày tiền về nếu chưa có chính sách hoặc thời hạn đáng tin cậy áp dụng cho giao dịch.

**Mẫu sau khi cổng xác nhận hoàn thành:**

> Cổng thanh toán đã xác nhận hoàn 900.000 đồng cho giao dịch GD42 của đơn DH42. Mã tham chiếu hoàn là [mã đã xác minh]. Nếu tài khoản của bạn chưa hiển thị, chúng tôi sẽ tra soát theo mã này.

Không khẳng định khách đã thấy tiền trong tài khoản chỉ từ một nhãn thành công nội bộ.

## 9. Tiêu chí nghiệm thu cần có

| Mã | Cho trước và sự kiện | Kết quả cần kiểm chứng |
|---|---|---|
| AC01 | GH42 hết lúc 09:15, không còn khả dụng; 09:18 nhận kết quả thu đúng GD42, 900.000 VND | Sau xác minh: ghi thu một lần, không xuất cho DH42, mở quy trình hoàn đủ |
| AC02 | Cùng kết quả thu được gửi lại nhiều lần | Một khoản thu và một ý định hoàn; giữ được vết các lần nhận |
| AC03 | Hai thông báo khác mã cùng báo một khoản thu GD42 | Không tạo thêm khoản thu hoặc yêu cầu hoàn chỉ vì mã thông báo khác |
| AC04 | Thông báo thiếu mã nối hoặc chưa xác thực được nguồn | Chuyển hàng chờ có người xử lý; không tự ghép đơn và hoàn |
| AC05 | Yêu cầu có số tiền 0, âm hoặc có phần lẻ VND | Từ chối dữ liệu trước khi kiểm tra cấp duyệt |
| AC06 | Số tiền 900.000 hợp lệ nhưng thiếu chứng từ bắt buộc | Trả bổ sung trước khi chọn cấp duyệt |
| AC07 | Hồ sơ đủ; số tiền 900.000; người duyệt là trưởng bộ phận hợp lệ, khác người đề nghị | Cho phép duyệt; lưu bằng chứng thẩm quyền tại thời điểm duyệt |
| AC08 | Người đề nghị cũng là người duyệt, hoặc ủy quyền đã hết | Chặn duyệt dù đúng cấp theo số tiền |
| AC09 | Hai luồng cùng tạo yêu cầu hoàn đủ cho một GD42 | Chỉ một ý định được chấp nhận; không dành hoặc hoàn vượt 900.000 |
| AC10 | Gửi lệnh hoàn bị hết thời gian chờ phản hồi | Giữ “chưa rõ kết quả”, tra mã cũ; không kết luận thất bại hoặc gửi lệnh độc lập thứ hai |
| AC11 | CRM báo đã hoàn nhưng cổng đang xử lý | Không đóng hồ sơ; hỗ trợ tra mã hoàn; kế toán giữ dòng chờ đối soát |
| AC12 | Cổng xác nhận hoàn đủ; kết quả cuối bị gửi lại | Hoàn thành một lần; tiền thu ròng bằng 0 sau xác nhận, chờ/hoàn tất đối soát theo bằng chứng |
| AC13 | Sau khi đơn đã chuyển sang hoàn, kho lại có hàng | Không tự phục hồi DH42 và đảo ý định hoàn; tình huống mới phải theo quy trình được chấp thuận |
| AC14 | Xử lý thu và giải phóng giữ cùng chạy sát hạn | Không có kết quả vừa giải phóng quyền giữ cho đơn khác vừa cho phép DH42 xuất theo quyền giữ cũ |

AC13 không thay chính sách của bài bằng phương án chờ hàng; nó kiểm tra hệ thống không tự ý đảo ngược quyết định sau đó.

## 10. Đo thời gian chờ và chất lượng xử lý

BA cần đặc tả mốc bắt đầu, kết thúc và trường hợp chưa kết thúc cho từng chỉ số:

| Chỉ số | Cách đo | Lưu ý |
|---|---|---|
| Độ muộn khi nhận so với hạn giữ | Giờ nhận kết quả − giờ hết giữ | Ca này là 3 phút; không phải thời gian xử lý tại cổng |
| Chờ xác minh | Giờ xác minh xong − giờ nhận kết quả | Chưa xác minh xong thì hiển thị tuổi hàng chờ |
| Chờ duyệt | Giờ quyết định duyệt − giờ hồ sơ hợp lệ, đủ chứng từ được trình | Thời gian bổ sung chứng từ báo riêng, không giấu vào chờ duyệt |
| Chờ gửi hoàn | Giờ gửi lệnh − giờ được duyệt hợp lệ | Phân biệt tắc nghẽn nội bộ với chờ cổng |
| Chờ kết quả hoàn | Giờ xác nhận cuối − giờ gửi lệnh | Hồ sơ chưa có kết quả vẫn nằm trong thống kê tồn chờ |
| Thời gian khắc phục toàn trình | Giờ xác nhận hoàn đủ − giờ nhận kết quả thu muộn | Báo riêng thời gian đến đối soát đóng hồ sơ |
| Tỷ lệ sai cấp | Số hồ sơ hợp lệ, đủ chứng từ được định tuyến lần đầu sai cấp / tổng hồ sơ hợp lệ, đủ chứng từ được định tuyến lần đầu | Nêu kỳ đo; mẫu số bằng 0 thì không tính tỷ lệ |

Theo dõi thêm số vi phạm tự duyệt, số ý định hoàn trùng, số trường hợp tuyên bố đã hoàn khi cổng chưa xác nhận và số hồ sơ chưa khớp bảng kê. Đây là các lỗi khác với “sai cấp”, nên không gộp chung một chỉ số.

Không tự đặt thời hạn cam kết với khách từ các mốc giả lập. Khi xây dựng SLA thực tế, cần thống nhất với vận hành, kế toán và điều kiện xử lý của cổng; luôn có người nhận việc khi hồ sơ quá hạn.

## 11. Bài thực hành

Dùng riêng nhánh DH42 ở mục 1. Chưa có dữ kiện về giờ hoàn thành hoàn tiền.

Nộp một bản đặc tả ngắn gồm:
1. Bảng trách nhiệm theo dữ kiện: ai xác nhận tiền thu, ai xác nhận không còn hàng, ai lập đề nghị, ai duyệt, ai đối soát và ai thông báo.
2. Bảng trạng thái tại 09:15, 09:18 sau khi xác minh GD42, và sau khi cổng xác nhận hoàn đủ. Tách khả năng giao, tiền thu và hoàn.
3. Bảng nối từ DH42/L1 và GH42 sang GD42, yêu cầu hoàn và mã hoàn do cổng cấp.
4. Bốn tình huống kiểm thử bổ sung: thông báo thu trùng, thiếu chứng từ, người duyệt là người đề nghị, gửi lệnh hoàn không nhận được phản hồi.
5. Công thức đo thời gian chờ và cách giữ các hồ sơ chưa có kết quả trong báo cáo.

Không tự thêm giờ xác nhận hoàn, mã giao dịch cổng hay chuyển động kho ngoài đề bài. Nếu cần mã nội bộ để minh họa, ghi rõ đó là mã đề xuất.

## 12. Tự đối chiếu

### Trạng thái đúng theo các mốc

| Mốc | Kho và khả năng giao DH42 | Tiền thu | Hoàn và thông tin khách |
|---|---|---|---|
| 09:15 | GH42 được giải phóng; DH42 không còn quyền giữ cũ | Chưa có xác nhận thu trong hệ thống tiếp nhận, không đồng nghĩa chưa thu | Chưa đủ căn cứ nói đã hoàn hoặc thanh toán đã thất bại |
| 09:18, sau xác minh | Không còn hàng khả dụng cho DH42; không xuất | Xác nhận GD42 đã thu 900.000 một lần | Có nghĩa vụ hoàn đủ; hồ sơ đi theo kiểm tra và duyệt, chưa được gọi là đã hoàn |
| Sau xác nhận hoàn đủ | Vẫn không thực hiện DH42; không phục hồi GH42 | Giữ khoản thu gốc 900.000 và khoản hoàn 900.000 | Thu ròng 0; thông báo kết quả có mã tham chiếu, đối soát rồi đóng theo quy trình |

Ở 09:18 sau xác minh, khi chưa có khoản hoàn thành công nào, tiền thu ròng vẫn là 900.000 đồng. Nghĩa vụ phải hoàn 900.000 đồng không làm dòng tiền ròng tự động thành 0. Sau hoàn đủ được xác nhận mới có 900.000 − 900.000 = 0 đồng, theo giả định bỏ qua phí.

### Dấu hiệu bản đặc tả còn thiếu

- Chỉ viết “hủy đơn và hoàn tiền” mà không giữ bằng chứng khoản thu gốc.
- Không phân biệt giờ nhận thông báo với giờ cổng thu.
- Không chỉ định ai xác minh GD42 và ai thông báo khách.
- Chọn người duyệt ngay khi chứng từ còn thiếu.
- Cho người bán tự ghi giao dịch cổng hoặc tự duyệt yêu cầu của mình.
- Tạo lệnh hoàn mới mỗi khi hết thời gian chờ phản hồi.
- Kết luận đã hoàn từ CRM hoặc từ việc cổng chỉ mới nhận yêu cầu.
- Dùng số liệu giao và trả hàng của nhánh khác để đối soát nhánh không giao được.

**Kết luận:** xử lý thanh toán đến muộn là một quy trình bù trừ có kiểm soát. Bán hàng quyết định nghĩa vụ với khách, kho xác nhận khả năng cấp, cổng chứng minh tiền và kế toán đối soát độc lập. Bản đặc tả tốt phải giữ các sự thật đó đồng thời, thay vì ép mọi hệ thống cùng mang nhãn “thành công” hoặc “thất bại”.
