# Phản hồi thanh toán chậm và trạng thái chờ xác minh

> **Trọng tâm nghiệp vụ:** Chưa nhận được kết luận thanh toán không đồng nghĩa với chưa thu được tiền. Khi kết quả còn chưa rõ, cơ sở y tế phải giữ trạng thái chờ xác minh, ngăn thu trùng cho cùng phần nghĩa vụ, giao người phụ trách đối soát và chỉ ghi nhận kết luận theo minh chứng được chấp nhận. Không dùng thời gian chờ làm bằng chứng thành công hoặc thất bại.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt được trạng thái của một yêu cầu thu, tình trạng nghĩa vụ viện phí và trạng thái của hồ sơ xác minh.
2. Lập được bảng chuyển trạng thái cho phản hồi chậm, minh chứng trùng, minh chứng đến không theo thứ tự và minh chứng mâu thuẫn.
3. Đối chiếu được phần người bệnh, phần bên bảo hiểm giả lập và khoản đang chờ mà không cộng khoản chưa xác nhận vào số đã thu.
4. Xác định được ai tiếp nhận, ai đối soát, ai duyệt kết luận; thông tin nào phải bàn giao và lưu kiểm toán.
5. Viết được tiêu chí nghiệm thu để quá hạn chờ không tự sinh thất bại, thu lại, hoàn tiền hoặc thay đổi trạng thái chuyên môn.

## 1. Bối cảnh và phạm vi

Bài học thuộc chương **Thu tiền** của BUSINESS_DOMAIN_HEALTHCARE, tập trung vào sự phối hợp giữa quầy thu tiền, tiếp nhận, kế toán đối soát và bộ phận cung cấp dịch vụ. Không trình bày lại phương pháp BA cơ bản; mục tiêu là xác định đúng đối tượng, trạng thái, quyền quyết định và dấu vết trong một tình huống dễ gây thu hai lần.

Toàn bộ mã, số tiền, mốc thời gian và quy tắc xử lý trong bài là giả lập. Các sự kiện minh chứng được coi là đầu vào nghiệp vụ đã được cung cấp qua nguồn được tổ chức cho phép; không mô tả cách truyền, tạo hoặc can thiệp thông điệp thanh toán, không thực hiện giao dịch thật. Các ví dụ không phải hướng dẫn chẩn đoán, điều trị, pháp lý hay tư vấn tài chính. Thời hạn xác minh và thẩm quyền thực tế phải được cơ sở phê duyệt riêng.

## 2. Vấn đề nằm ở khoảng trống thông tin

Một nhân viên đã tiếp nhận yêu cầu thu cho lượt khám nhưng màn hình chưa có kết luận. Người bệnh cho biết mình đã hoàn tất thao tác ở phía họ. Một nhân viên khác mở cùng lượt khám và thấy số phải thu còn lại. Nếu chỉ có hai nhãn “đã thu” và “chưa thu”, người thứ hai có thể yêu cầu nộp lại; nếu tin lời trình bày là kết quả cuối cùng, cơ sở lại có thể ghi nhận khoản tiền chưa được xác nhận.

Khoảng trống đó cần một trạng thái nghiệp vụ có ý nghĩa: **đang chờ xác minh**. Trạng thái này không xóa nghĩa vụ viện phí, không xác nhận tiền đã nhận, nhưng thể hiện rằng phần nghĩa vụ đó đang có một yêu cầu thu chưa được kết luận và không được mở thu lặp trong lúc chờ.

Cần tách ba câu hỏi:

| Câu hỏi | Đối tượng trả lời | Ví dụ câu trả lời |
|---|---|---|
| Người bệnh và từng bên đang chịu bao nhiêu? | Phiên bản phân bổ viện phí | Người bệnh 900.000 đồng, bên bảo hiểm giả lập 600.000 đồng |
| Khoản thu cụ thể đã được xác nhận chưa? | Yêu cầu thu và minh chứng được chấp nhận | 700.000 đồng đang chờ xác minh |
| Ai đang xử lý và bước kế tiếp là gì? | Hồ sơ xác minh | Kế toán đối soát phụ trách; đang chờ đủ căn cứ; có hạn rà soát kế tiếp |

Một hồ sơ xác minh đã được giao người xử lý không có nghĩa là yêu cầu thu đã được xác nhận. Một yêu cầu thu được xác nhận cũng không có nghĩa là bên bảo hiểm đã chi trả phần của họ.

## 3. Tách đúng các đối tượng trong cơ sở y tế

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh `NB-2807` | Định danh hành chính giả lập | Không phải một khoản tiền hay một lượt khám |
| Lịch hẹn `LH-2807` | Một lần đặt trước | Có lịch hẹn không có nghĩa đã tiếp nhận hoặc đã thu tiền |
| Lượt khám `LK-2807` | Đợt tiếp nhận gắn các nghiệp vụ liên quan | Không dùng một trạng thái thanh toán để thay toàn bộ trạng thái lượt khám |
| Chỉ định dịch vụ `CD-01`, `CD-02` | Phạm vi dịch vụ cụ thể và liên kết tính phí | Một yêu cầu thu không tự xác nhận dịch vụ đã thực hiện |
| Kết quả `KQ-01`, phiên bản 1 hoặc 2 | Tài liệu đầu ra có lịch sử riêng | Sửa kết quả không tự tạo thêm khoản thu hoặc xóa khoản đã thu |
| Tài khoản viện phí `VP-2807` | Nơi tổng hợp nghĩa vụ, các khoản thu và điều chỉnh | Không đồng nhất với hồ sơ định danh người bệnh |
| Yêu cầu thu `YT-02` | Một yêu cầu xử lý 700.000 đồng cho phần nghĩa vụ xác định | Không phải chứng cứ đã nhận tiền |
| Minh chứng `MC-A` | Tham chiếu bằng chứng nghiệp vụ được tiếp nhận | Không tự trở thành một khoản thu mới mỗi lần xuất hiện |
| Hồ sơ xác minh `XM-2807` | Công việc giải quyết tình trạng chưa rõ hoặc chênh lệch | Đóng công việc không được thay thế quyết định ghi nhận tiền |

HL7 FHIR R4 mô tả Account như điểm liên kết các khoản phí, thanh toán và điều chỉnh, cùng trách nhiệm của các bên. Việc tách tài khoản viện phí khỏi yêu cầu thu trong bài là mô hình nghiệp vụ học tập, không phải ánh xạ triển khai bắt buộc từ tài nguyên đó. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html).

### 3.1. Phạm vi bảo vệ khỏi thu trùng

Đơn vị cần bảo vệ không chỉ là “mã người bệnh” hay “mã hóa đơn”. Một tài khoản có thể gồm phần người bệnh và phần bên bảo hiểm, nhiều dòng dịch vụ và nhiều lần thu hợp lệ. Trong bài, phạm vi của `YT-02` được xác định bởi:

- tài khoản viện phí `VP-2807`;
- phiên bản phân bổ đang được áp dụng khi lập yêu cầu;
- bên trả tiền: người bệnh;
- phần nghĩa vụ còn thiếu 700.000 đồng đã giao cho yêu cầu này;
- các dòng phân bổ kèm theo trong hồ sơ thu.

Nếu đổi quầy hoặc đổi ca, phạm vi này vẫn tồn tại. Đổi tên hiển thị sau hợp nhất hồ sơ cũng không làm phát sinh quyền thu lại. Với một phần nghĩa vụ khác thật sự độc lập, việc thu phải theo quy trình được duyệt riêng và không được trùng phần đang chờ.

## 4. Mô hình trạng thái đủ để vận hành

Tên trạng thái dưới đây là quy ước riêng cho tình huống giả lập, không phải mã trạng thái FHIR hay chuẩn chung cho mọi cơ sở.

### 4.1. Trạng thái của yêu cầu thu

| Trạng thái | Ý nghĩa | Điều được phép làm | Điều không được làm |
|---|---|---|---|
| Chờ kết luận | Đã có yêu cầu thu, chưa có kết luận được chấp nhận | Hiển thị khoản đang chờ; tiếp nhận minh chứng; chỉ định người theo dõi | Coi là đã thu, thất bại hoặc mở thu lại cùng phạm vi |
| Chờ xác minh | Cần đối soát do phản hồi chậm, thiếu liên kết hoặc có dấu hiệu chưa nhất quán | Mở/gắn hồ sơ xác minh; bàn giao; theo dõi hạn rà soát | Dùng hết hạn làm kết luận chưa nhận tiền |
| Đã xác nhận thu | Có minh chứng phù hợp và kết luận được duyệt theo phân quyền | Ghi nhận đúng một khoản thu, phân bổ và lưu tham chiếu | Cộng tiền lần nữa khi gặp lại cùng minh chứng |
| Đã kết luận không ghi nhận thu | Đủ căn cứ được duyệt rằng yêu cầu này không hình thành khoản thu | Giải phóng phạm vi chờ theo kết luận; đưa nghĩa vụ về quy trình thu thông thường nếu còn phải thu | Suy trạng thái này từ việc màn hình im lặng, hết ca hoặc người bệnh rời quầy |

**Minh chứng mâu thuẫn là cờ ngoại lệ gắn với hồ sơ**, không phải một lệnh đảo tiền tự động. Nếu yêu cầu chưa được kết luận, tiếp tục chờ xác minh. Nếu trước đó đã xác nhận thu, giữ dấu vết và kết luận đã ghi nhận, mở hồ sơ chênh lệch; mọi điều chỉnh sau đó phải có căn cứ và phê duyệt riêng, không âm thầm ghi đè lịch sử.

### 4.2. Trạng thái của hồ sơ xác minh

Hồ sơ `XM-2807` có thể đi qua: **mới mở → đã nhận xử lý → chờ bổ sung căn cứ → chờ duyệt kết luận → đã đóng**. “Quá hạn rà soát” là một cờ công việc để nhắc và chuyển cấp, không phải kết quả tiền.

Để đóng hồ sơ phải có:

- kết luận rõ: đã thu, không hình thành khoản thu, hoặc chuyển sang hồ sơ chênh lệch có người nhận;
- minh chứng tham chiếu và phạm vi kết luận;
- người lập, người duyệt theo thẩm quyền và thời điểm;
- ảnh hưởng tới các khoản phân bổ, chứng từ và thông báo nội bộ;
- không còn phần việc bị bỏ rơi. Nếu chuyển hồ sơ, hồ sơ kế tiếp phải được liên kết và nhận bàn giao trước khi đóng công việc cũ.

Không đóng hồ sơ chỉ để làm đẹp chỉ số xử lý đúng hạn khi bản chất khoản tiền vẫn chưa rõ.

### 4.3. Sơ đồ xử lý phản hồi chậm

```mermaid
flowchart TD
    A[Yêu cầu thu đã được ghi nhận] --> B[Chờ kết luận]
    B --> C{Đủ căn cứ kết luận?}
    C -->|Chưa đủ hoặc đến hạn rà soát| D[Chờ xác minh và giao người phụ trách]
    D --> E[Đối soát minh chứng và đúng phạm vi nghĩa vụ]
    E --> F{Kết luận đã được duyệt?}
    F -->|Chưa| D
    F -->|Đã thu| G[Ghi nhận một khoản thu và phân bổ]
    F -->|Không hình thành khoản thu| H[Đóng yêu cầu theo kết luận]
    C -->|Đủ và đã được duyệt là đã thu| G
    C -->|Đủ và đã được duyệt là không ghi nhận thu| H
    G --> I[Lưu dấu vết và thông báo trạng thái phù hợp]
    H --> I
    I --> J[Đóng hồ sơ hoặc bàn giao ngoại lệ có người nhận]
```

Đây là luồng công việc nghiệp vụ. Sơ đồ không mô tả cơ chế kết nối hệ thống thanh toán. Sau nhánh `H`, nếu còn nghĩa vụ phải thu thì một quyết định thu tiếp chỉ được xem xét theo quy trình được duyệt; không có bước tự động thu lại trong sơ đồ.

## 5. Các quy tắc không được phá vỡ khi chờ

### 5.1. Chờ không làm phát sinh tiền và không làm biến mất nghĩa vụ

Tổng cần theo dõi phải có ít nhất bốn cột: nghĩa vụ hiện hành, số đã xác nhận thu, số đang chờ và phần chênh lệch cần xử lý. Không gộp “đang chờ” vào “đã thu”; cũng không đưa phần đó vào danh sách có thể yêu cầu nộp lại ngay.

Ví dụ: người bệnh chịu 900.000 đồng, đã xác nhận thu 200.000 đồng, đang chờ xác minh 700.000 đồng. Phần chưa được số đã thu bù đắp là 700.000 đồng, nhưng toàn bộ phần đó đang có yêu cầu chờ. Màn hình quầy không được chỉ hiện “còn thu 700.000 đồng” mà thiếu cảnh báo và giới hạn thu trùng.

Có thể hiển thị:

> Nghĩa vụ người bệnh: 900.000 đồng. Đã xác nhận thu: 200.000 đồng. Đang xác minh: 700.000 đồng, yêu cầu `YT-02`. Chưa có kết luận cho khoản này. Không yêu cầu nộp lại phần đang chờ. Hồ sơ phụ trách: `XM-2807`.

Đây là thông báo tình trạng, không phải biên nhận xác nhận đã thu đủ. Không ghi “thanh toán thất bại”, “đã hoàn tiền” hoặc “đã thanh toán” khi chưa có căn cứ tương ứng.

### 5.2. Hạn rà soát chỉ thay đổi mức ưu tiên công việc

Cơ sở giả lập quy định rà soát lần đầu sau 15 phút và chuyển cấp phụ trách nếu sau 30 phút chưa có kết luận. Các mốc này phục vụ bài tập, không phải cam kết thời gian của một dịch vụ hay thời hạn pháp luật.

Khi đến mốc:

1. Giữ nguyên thực chất khoản đang chờ.
2. Kiểm tra người phụ trách và hồ sơ còn mở.
3. Cập nhật lần rà soát, nguyên nhân chưa thể kết luận, việc cần chờ và người nhận chuyển cấp.
4. Thông báo trạng thái chưa rõ bằng ngôn ngữ trung tính.
5. Chỉ đổi kết luận tiền khi có căn cứ, không khi đồng hồ đạt một ngưỡng.

### 5.3. Bất đồng về tiền không được biến thành quyết định chuyên môn

Quầy thu tiền không tự đánh dấu dịch vụ đã thực hiện, hủy chỉ định, sửa kết quả hoặc quyết định ưu tiên chuyên môn chỉ để giải quyết một khoản chờ. Việc tiếp tục quy trình cung cấp dịch vụ trong lúc xác minh phải theo chính sách vận hành đã phê duyệt và người có thẩm quyền phù hợp; không suy ra từ màu trạng thái thu tiền.

## 6. Minh chứng bất đồng bộ: đọc theo ý nghĩa, không theo thứ tự xuất hiện

Trong bài, một sự kiện minh chứng là một thông tin nghiệp vụ được tiếp nhận độc lập, có tham chiếu, nguồn được phép, phạm vi và thời điểm liên quan. Người học không cần biết cách sự kiện được truyền đến. Không tự tạo minh chứng, không diễn giải cấu trúc kỹ thuật hay thử tác động lên nguồn.

| Tình huống | Xử lý nghiệp vụ đúng | Sai lầm cần tránh |
|---|---|---|
| Chưa có minh chứng kết luận | Giữ chờ, có hồ sơ và chủ xử lý | Suy thành không thu được tiền |
| Người bệnh trình bày đã hoàn tất thao tác | Ghi nhận như thông tin phục vụ xác minh; kiểm tra theo quy trình được phép | Coi lời trình bày hoặc ảnh chụp chưa được chấp nhận là kết luận đã thu |
| Cùng minh chứng `MC-A` được gặp lại | Liên kết lần tiếp nhận với bằng chứng đã có, không tạo khoản thu thứ hai | Cộng tiền theo số lần thông tin xuất hiện |
| Sau kết luận đã thu mới đến một thông tin “đang chờ” cũ | Lưu lịch sử phù hợp, không làm lùi kết luận đã được chấp nhận | Cho rằng bản tin đến sau luôn đúng hơn |
| Hai minh chứng khác nhau nhưng cùng số tiền | Kiểm tra đúng yêu cầu, bên trả, phạm vi và kết luận; nếu chưa rõ thì mở chênh lệch | Tự coi là trùng hoặc tự coi là hai khoản thu chỉ vì số tiền |
| Minh chứng cho thấy số tiền hoặc tài khoản liên quan không khớp | Giữ phần không khớp trong hồ sơ ngoại lệ, giao đối soát | Ép khớp vào tài khoản gần giống tên hoặc thu lại cho “chắc” |
| Có thông tin mâu thuẫn với kết luận trước | Bảo toàn lịch sử; mở xác minh chênh lệch và duyệt điều chỉnh nếu đủ căn cứ | Xóa khoản thu hoặc thay số tiền trực tiếp |

**Ngày nhận thông tin**, **ngày nghiệp vụ được bằng chứng đề cập** và **ngày duyệt ghi nhận** là ba mốc khác nhau. Cuối ngày, cần biết trường hợp nào còn chờ để bàn giao; không đẩy toàn bộ trường hợp chậm sang ngày mới bằng cách xóa yêu cầu cũ. Bài không quy định cách hạch toán theo kỳ; việc đó thuộc chính sách được duyệt ngoài phạm vi bài.

HL7 FHIR R4 phân biệt thông tin đối soát thanh toán với phản hồi quyết định của bên chi trả; một phản hồi chấp thuận quyền lợi không tự chứng minh tiền đã được thanh toán. Khái niệm này hỗ trợ việc tách “bên bảo hiểm chịu” khỏi “đã nhận từ bên bảo hiểm” trong ví dụ dưới đây. [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html).

## 7. Sản phẩm mẫu: chờ 700.000 đồng rồi hủy một dịch vụ

### 7.1. Dữ kiện ban đầu

Cơ sở giả lập `CS-28`, người bệnh `NB-2807`, lịch hẹn `LH-2807`, lượt khám `LK-2807`, tài khoản viện phí `VP-2807`. Đơn vị tiền trong toàn bộ tình huống là **đồng Việt Nam, dữ liệu giả lập**. Không có phí phát sinh, miễn giảm hay khoản trả của bên thứ ba khác ngoài các dữ kiện sau.

| Chỉ định | Giá trị ban đầu | Người bệnh chịu | Bên bảo hiểm giả lập chịu | Tình trạng nghiệp vụ |
|---|---:|---:|---:|---|
| `CD-01` | 1.200.000 | 720.000 | 480.000 | Giữ nguyên trong tình huống |
| `CD-02` | 300.000 | 180.000 | 120.000 | Sau đó có quyết định hủy được duyệt |
| **Tổng phiên bản 1** | **1.500.000** | **900.000** | **600.000** | Phân bổ giả lập đã được duyệt |

- `YT-01` đã có căn cứ và được xác nhận thu 200.000 đồng của người bệnh, phân bổ 200.000 đồng vào `CD-01`.
- `YT-02` đề nghị thu 700.000 đồng còn lại của người bệnh: 520.000 đồng cho `CD-01`, 180.000 đồng cho `CD-02`.
- Chưa nhận khoản nào từ bên bảo hiểm giả lập. Phần 600.000 đồng mới là trách nhiệm theo phân bổ, không phải tiền đã thu.
- `YT-02` chưa có kết luận; hồ sơ `XM-2807` được mở. Không có yêu cầu thu thứ ba cho cùng phần 700.000 đồng.

Các tỷ lệ trong bảng được cho sẵn để luyện đối soát, không đại diện quyền lợi của bất kỳ chương trình bảo hiểm thật nào.

### 7.2. Diễn biến chính và quyết định của từng vai trò

| Mốc giả lập cùng ngày | Sự kiện nghiệp vụ | Trạng thái và hành động đúng |
|---|---|---|
| 09:00 | Ghi nhận `YT-02` cho 700.000 đồng | Chờ kết luận; bảo vệ phần nghĩa vụ này khỏi thu lặp |
| 09:15 | Đến mốc rà soát, chưa đủ căn cứ | Chờ xác minh; kế toán đối soát nhận `XM-2807`; không kết luận thất bại |
| 09:20 | Quầy khác mở `VP-2807`, người bệnh hỏi có phải nộp lại không | Hiển thị 200.000 đồng đã thu và 700.000 đồng đang chờ; không tạo yêu cầu thu mới |
| 09:25 | Tiếp nhận minh chứng `MC-A` cho `YT-02`, số tiền 700.000 đồng | Đối soát đúng phạm vi, trình kết luận; chưa ghi lần hai chỉ vì có thêm một lần tiếp nhận thông tin |
| 09:30 | Người có thẩm quyền duyệt kết luận đã thu dựa trên `MC-A` | Ghi nhận thêm đúng 700.000 đồng, tổng từ người bệnh 900.000 đồng; đóng `XM-2807` với dấu vết đầy đủ |
| 09:35 | Gặp lại `MC-A`, đồng thời nhận thông tin đang chờ thuộc mốc trước | Không phát sinh khoản thu mới; không làm lùi kết luận đã được duyệt |
| 09:40 | Quyết định hủy `CD-02` được phê duyệt, phiên bản phân bổ 2 có hiệu lực | Giảm nghĩa vụ người bệnh 180.000 đồng, bên bảo hiểm 120.000 đồng; mở công việc xử lý phần thu thừa |
| 09:50 | Đề nghị hoàn 180.000 đồng được duyệt | Ghi trạng thái đề nghị hoàn đã duyệt; chưa coi là đã hoàn khi chưa có xác nhận hoàn |
| 10:10 | Có xác nhận hoàn được chấp nhận theo quy trình giả lập | Ghi nhận hoàn 180.000 đồng, liên kết khoản thu gốc và quyết định hủy; kết thúc công việc hoàn |

Đây là diễn tiến dữ liệu mẫu để phân tích, không phải chỉ dẫn thực hiện thu hoặc hoàn tiền. Không chuyển tự động từ “hủy dịch vụ” sang “đã hoàn”. Phê duyệt đề nghị hoàn cũng khác với xác nhận khoản hoàn đã hoàn tất.

### 7.3. Đối chiếu từng mốc, không trộn số phải thu với dòng tiền

| Chỉ tiêu | Khi `YT-02` còn chờ | Sau xác nhận thu, trước hủy | Sau hủy, chưa xác nhận hoàn | Sau xác nhận hoàn |
|---|---:|---:|---:|---:|
| Nghĩa vụ người bệnh hiện hành | 900.000 | 900.000 | 720.000 | 720.000 |
| Nghĩa vụ bên bảo hiểm hiện hành | 600.000 | 600.000 | 480.000 | 480.000 |
| Tổng đã xác nhận thu từ người bệnh | 200.000 | 900.000 | 900.000 | 900.000 |
| Số trong yêu cầu thu đang chờ | 700.000 | 0 | 0 | 0 |
| Tổng đã xác nhận hoàn cho người bệnh | 0 | 0 | 0 | 180.000 |
| Tiền ròng đã xác nhận từ người bệnh | 200.000 | 900.000 | 900.000 | 720.000 |
| Khoản trả thừa cần xử lý | 0 | 0 | 180.000 | 0 |
| Đã xác nhận nhận từ bên bảo hiểm | 0 | 0 | 0 | 0 |
| Phần bên bảo hiểm còn chưa nhận | 600.000 | 600.000 | 480.000 | 480.000 |

Trước khi kết luận `YT-02`, chênh lệch 900.000 − 200.000 = 700.000 đồng chưa được bù bằng tiền đã xác nhận, nhưng trùng đúng phạm vi đang chờ. **Không diễn đạt đó là khoản được thu lại ngay.**

Sau hủy và trước hoàn, 180.000 đồng đang ở phía cần trả lại theo quyết định đã duyệt; chưa được trừ khỏi tiền ròng thực nhận khi khoản hoàn chưa được xác nhận. Sau khi hoàn được xác nhận:

```text
Giá trị dịch vụ ròng = 1.500.000 - 300.000 = 1.200.000
Nghĩa vụ ròng = 720.000 người bệnh + 480.000 bảo hiểm = 1.200.000
Tiền ròng từ người bệnh = 200.000 + 700.000 - 180.000 = 720.000
Đã nhận từ bảo hiểm = 0
Phần bảo hiểm chưa nhận = 480.000
1.200.000 = 720.000 tiền ròng đã nhận + 480.000 chưa nhận
```

Không cộng thêm 700.000 đồng đang chờ ở cột đầu vào tiền đã thu. Không cộng 600.000 đồng nghĩa vụ bảo hiểm ban đầu vào số thực nhận. Không dùng tiền thu của người bệnh để đánh dấu bên bảo hiểm đã thanh toán.

### 7.4. Nhánh ngoại lệ: hủy khi yêu cầu thu vẫn chưa rõ

Giả sử quyết định hủy `CD-02` tới khi `YT-02` còn chờ. Đây là nhánh thay thế của tình huống, không cộng dồn với diễn biến chính.

- Tạo phiên bản phân bổ 2 với nghĩa vụ người bệnh 720.000 đồng, bên bảo hiểm 480.000 đồng; giữ nguyên bản chụp phân bổ của `YT-02` tại lúc lập.
- Giữ `YT-02` và `XM-2807` trong trạng thái chưa kết luận, liên kết quyết định hủy. Không sửa số 700.000 đồng gốc thành 520.000 đồng để “khớp” phiên bản mới.
- Chưa xác nhận có phần thu thừa thực nhận 180.000 đồng, vì 700.000 đồng chưa được xác nhận. Chỉ ghi nhận khả năng phát sinh phần cần trả lại nếu yêu cầu thu được kết luận đã thu.
- Nếu sau đó xác nhận đã thu 700.000 đồng: phân bổ theo kết luận có lưu vết, đối chiếu với nghĩa vụ mới và mở xử lý thu thừa 180.000 đồng theo phê duyệt.
- Nếu có kết luận được duyệt rằng `YT-02` không hình thành khoản thu: không có khoản 180.000 đồng nào từ yêu cầu này để hoàn. Với 200.000 đồng đã thu trước đó, chênh lệch nghĩa vụ người bệnh còn lại là 720.000 − 200.000 = 520.000 đồng. Việc xem xét một yêu cầu thu mới chỉ diễn ra sau khi hồ sơ đã kết luận rõ và giải phóng phạm vi chờ theo quy trình.
- Nếu căn cứ mâu thuẫn: giữ hồ sơ mở và chuyển người có thẩm quyền; không chọn nhánh thuận tiện hơn để kết thúc ca.

### 7.5. Điểm phân tích thiết kế và bộ đầu ra

Sản phẩm nghiệp vụ hoàn chỉnh của ca gồm bảng phân bổ hai phiên bản, bảng diễn biến và đối chiếu ở trên, hồ sơ xác minh có kết luận/phê duyệt, liên kết khoản thu và khoản hoàn cùng bộ tiêu chí nghiệm thu tại mục 10. Không cần dữ liệu giao dịch thật để kiểm chứng các quyết định này.

| Lựa chọn thiết kế | Vì sao chọn | Dấu hiệu nghiệm thu trong ca mẫu |
|---|---|---|
| Tách trạng thái yêu cầu thu, nghĩa vụ và hồ sơ xác minh | Tiến độ đối soát không chứng minh đã có tiền; nếu dùng chung một nhãn sẽ dẫn tới thu trùng hoặc báo đã thu sai | Tại 09:15, 700.000 đồng còn chờ, số đã thu vẫn 200.000 đồng; hồ sơ đã có người nhận |
| Bảo vệ đúng phạm vi 700.000 đồng của `YT-02` | Đổi quầy hay đổi ca không làm phần nghĩa vụ này trở thành khoản mới; không cấm nhầm mọi khoản độc lập trong tài khoản | Tại 09:20 không tạo yêu cầu trùng, nhưng vẫn tra rõ bên trả và phiên bản phân bổ gốc |
| Giữ bản chụp phân bổ lúc lập yêu cầu và lập phiên bản mới khi hủy | Minh chứng đến chậm phải đối chiếu với ý nghĩa gốc; sửa 700.000 thành 520.000 đồng sẽ làm mất lý do chênh lệch | Ở nhánh ngoại lệ vẫn tra được yêu cầu 700.000 đồng và nghĩa vụ người bệnh mới 720.000 đồng |
| Tách duyệt đề nghị hoàn khỏi xác nhận hoàn | Một quyết định xử lý chưa phải dòng tiền đã hoàn tất | Sau 09:50, tiền ròng còn 900.000 đồng; chỉ về 720.000 đồng sau xác nhận ở 10:10 |

## 8. Những liên kết dễ gây sai trong chuỗi khám chữa bệnh

### 8.1. Đặt trùng lịch không phải hai nghĩa vụ thu mặc định

Hai lịch hẹn giả lập có cùng thời điểm cần được bộ phận tiếp nhận kiểm tra. Trước khi làm rõ lịch nào còn hiệu lực và lượt khám nào thực sự phát sinh, không nhân đôi yêu cầu thu chỉ vì tồn tại hai bản ghi lịch hẹn. Nếu đã có một yêu cầu đang chờ, người xử lý lịch hẹn phải thấy chỉ báo nghiệp vụ cần phối hợp, không được xóa lịch để làm mất liên kết khoản chờ.

### 8.2. Hợp nhất hồ sơ người bệnh phải giữ nguồn gốc khoản thu

Nếu phát hiện `NB-2807` và một hồ sơ khác có khả năng trùng, quầy thu tiền chỉ lập yêu cầu rà soát theo thẩm quyền. Không tự hợp nhất để giải quyết trạng thái chờ. Sau quyết định hợp nhất được duyệt, cần tra được mã hồ sơ gốc, mã hiện hành, `LK-2807`, `VP-2807`, `YT-02` và `XM-2807`. Một khoản thu không trở thành hai khoản chỉ vì được nhìn thấy từ hai mã cũ/mới, và việc hợp nhất không cho phép kết luận tiền khi chưa có bằng chứng.

### 8.3. Điều chỉnh kết quả phải giữ phiên bản riêng

Nếu `KQ-01` có phiên bản 2 thay thế phiên bản 1, quy trình quản lý kết quả phải giữ quan hệ thay thế, người duyệt và quyền xem. Quầy thu tiền không cần nội dung chuyên môn để xác minh 700.000 đồng. Việc sửa kết quả không tự làm dịch vụ được thực hiện lại, không tự hủy phí và không tự mở yêu cầu thu mới; nếu có ảnh hưởng viện phí thì phải có quyết định điều chỉnh riêng, liên kết được với nguyên nhân và phiên bản liên quan.

## 9. Phân quyền, bàn giao và dấu vết kiểm toán

### 9.1. Phân quyền theo phần việc

| Vai trò giả lập | Được xem/làm | Giới hạn |
|---|---|---|
| Nhân viên thu tiền | Xem danh tính tối thiểu cần đối chiếu, nghĩa vụ theo bên trả, yêu cầu chờ và mã hồ sơ; lập yêu cầu xác minh | Không tự kết luận thiếu tiền từ phản hồi chậm; không tự duyệt phần điều chỉnh ngoài thẩm quyền |
| Nhân viên tiếp nhận | Xem chỉ báo đang xác minh và người liên hệ nội bộ phù hợp để bàn giao | Không xem toàn bộ minh chứng tài chính hay nội dung kết quả nếu không cần cho nhiệm vụ |
| Kế toán đối soát | Xem minh chứng được phép, đối chiếu yêu cầu/phân bổ, lập đề xuất kết luận | Không sửa hồ sơ người bệnh hay kết quả để tạo ra sự khớp giả |
| Người duyệt được phân quyền | Duyệt kết luận, chênh lệch, điều chỉnh hoặc xử lý thu thừa trong phạm vi được giao | Phải có căn cứ và tuân thủ tách người lập/người duyệt đối với quyết định được quy định như vậy |
| Nhân sự cung cấp dịch vụ | Xem trạng thái nghiệp vụ tối thiểu cần cho phối hợp theo chính sách | Không nhận toàn bộ lịch sử thanh toán hoặc quyền tự thay đổi khoản thu |
| Người bệnh/người được ủy quyền hợp lệ | Nhận thông tin phù hợp về phần nghĩa vụ và trạng thái của mình | Không thấy hồ sơ của người khác, ghi chú đối soát nội bộ hay thông tin bên trả ngoài phạm vi được phép |

Bài tập giả định kết luận của hồ sơ xác minh và xử lý thu thừa đều do người khác với người lập phê duyệt. Đây là quy tắc kiểm soát của tình huống, không khẳng định mọi quyết định tại mọi cơ sở đều có cùng cơ cấu duyệt.

### 9.2. Phiếu bàn giao tối thiểu

Khi đổi ca, phiếu bàn giao cho `XM-2807` phải đủ để người sau tiếp tục mà không bắt người bệnh làm lại:

- mã yêu cầu thu, tài khoản viện phí, lượt khám và mã hồ sơ hiện hành/gốc nếu có thay đổi;
- bên trả tiền, số tiền, đơn vị tiền, phiên bản phân bổ và phạm vi đang chờ;
- số đã xác nhận thu, số đang chờ, quyết định điều chỉnh liên quan;
- tham chiếu minh chứng đã tiếp nhận và những điểm chưa thể kết luận;
- người đang chịu trách nhiệm, người nhận bàn giao và thời điểm nhận;
- lần rà soát gần nhất, mốc tiếp theo và cấp xử lý khi quá hạn;
- nội dung đã thông báo cho người bệnh, không hứa kết quả chưa có căn cứ.

Một danh sách chỉ ghi “chưa thu, theo dõi tiếp” không đạt vì làm mất sự khác biệt giữa chưa từng yêu cầu thu và đã có yêu cầu chưa kết luận.

### 9.3. Dấu vết cần giữ

Mỗi thay đổi quan trọng phải tra được: ai thực hiện, vai trò, thời điểm, đối tượng, trạng thái trước/sau, lý do, minh chứng tham chiếu, người duyệt và công việc nối tiếp. Lưu cả việc mở hồ sơ, nhận bàn giao, quá hạn rà soát, duyệt kết luận, nhận lại thông tin trùng, mở chênh lệch và điều chỉnh sau kết luận.

Không xóa lịch sử để chỉ còn một dòng “đã thu”. Giới hạn người được xem nhật ký; tránh sao chép số tài khoản đầy đủ, thông tin xác thực hoặc nội dung chuyên môn vào ghi chú tự do. Tham chiếu hồ sơ được kiểm soát quyền truy cập thay cho việc phát tán bản sao minh chứng.

HL7 FHIR R4 AuditEvent cung cấp mô hình ghi nhận sự kiện phục vụ kiểm toán, có thông tin tác nhân, thời điểm và đối tượng liên quan. Việc áp dụng các yếu tố đó vào nhật ký thu tiền là lựa chọn thiết kế của bài; nhật ký không thay cho chứng cứ tài chính và không phải dữ liệu mở cho mọi vai trò. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 10. Tiêu chí nghiệm thu của sản phẩm mẫu

| Mã | Đầu vào/điều kiện | Kết quả nghiệp vụ cần quan sát |
|---|---|---|
| AC-01 | `YT-02` chờ, hết mốc rà soát | Hồ sơ được nhắc/chuyển cấp; không đổi sang không thu được tiền; không tăng số đã thu |
| AC-02 | Quầy khác đề nghị thu cùng phần 700.000 đồng đang chờ | Không hình thành yêu cầu thu lặp; thấy lý do và người phụ trách |
| AC-03 | Kết luận đã thu 700.000 đồng được duyệt với `MC-A` | Chỉ tăng số đã thu thêm 700.000 đồng, phân bổ đúng 520.000 và 180.000 đồng |
| AC-04 | Gặp lại `MC-A` sau AC-03 | Tổng đã thu từ người bệnh vẫn là 900.000 đồng; có dấu vết tiếp nhận phù hợp |
| AC-05 | Sau AC-03 mới tiếp nhận thông tin đang chờ cũ | Không làm lùi kết luận; giữ được lịch sử |
| AC-06 | Bằng chứng mới mâu thuẫn kết luận đã thu | Mở chênh lệch có người phụ trách; không xóa hoặc tự đảo khoản thu |
| AC-07 | Hủy `CD-02` khi `YT-02` vẫn chờ | Có phân bổ phiên bản 2; bảo toàn yêu cầu gốc; chưa đánh dấu hoàn 180.000 đồng |
| AC-08 | Đã duyệt đề nghị hoàn nhưng chưa có xác nhận hoàn | Hiển thị công việc hoàn chưa hoàn tất; tiền ròng đã xác nhận chưa giảm |
| AC-09 | Nhận bàn giao sau đổi ca | Tra đủ khoản chờ, phạm vi, người nhận, bước tiếp theo; không bắt đầu lại từ yêu cầu thu mới |
| AC-10 | Nhân viên tiếp nhận không có quyền xem minh chứng chi tiết | Chỉ thấy thông tin cần phối hợp, không lộ minh chứng hoặc nội dung kết quả ngoài quyền |

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ có “đã thu/chưa thu”, hiện còn thu 700.000 đồng mà không có cảnh báo | Trộn khoản chưa từng yêu cầu với khoản chưa có kết luận; quầy khác dễ yêu cầu nộp lại | Tách cột đã thu/đang chờ; gắn `YT-02`, `XM-2807` và bảo vệ đúng phần 700.000 đồng |
| Hết 15 phút tự ghi thất bại rồi mở yêu cầu thu mới | Coi đồng hồ là bằng chứng tiền; người bệnh có thể bị thu hai lần | Mốc 15 phút chỉ kích hoạt rà soát, 30 phút chuyển cấp theo giả định; giữ chờ đến khi có kết luận được duyệt |
| Thông tin đến sau luôn ghi đè thông tin trước | Nhầm thời điểm tiếp nhận với thời điểm nghiệp vụ; thông tin chờ cũ có thể làm lùi khoản đã xác nhận | Đối chiếu ý nghĩa, phạm vi và mốc liên quan; gặp lại `MC-A` không tăng số thu, thông tin chờ cũ không hạ kết luận đã duyệt |
| Đối soát chỉ theo tên hoặc số tiền giống nhau | Tên và số tiền không xác định duy nhất khoản thu; có thể gắn bằng chứng của người khác | Đối chiếu hồ sơ, lượt khám, tài khoản, yêu cầu và bên trả; thiếu liên kết thì giữ ngoại lệ có người xử lý, không ép khớp |
| Đóng ca bằng cách xóa yêu cầu chờ | Muốn làm sạch danh sách việc nhưng mất phạm vi đang được bảo vệ; ca sau có thể thu lại | Giữ yêu cầu, lịch sử và hồ sơ; ghi rõ người nhận, thời điểm nhận và bước kế tiếp theo phiếu bàn giao mục 9.2 |
| Hủy dịch vụ là đánh dấu đã hoàn tiền | Trộn thay đổi nghĩa vụ với dòng tiền; báo tiền ròng thấp hơn thực tế khi chưa hoàn | Lập phiên bản nghĩa vụ mới và công việc thu thừa; chỉ giảm tiền ròng khi có xác nhận hoàn được chấp nhận |
| Bảo hiểm chấp thuận là ghi đã nhận tiền | Nhầm phần bên chịu với khoản thực nhận; che khuất phần cần đối soát với bên bảo hiểm | Tách nghĩa vụ bảo hiểm và tiền nhận từ bảo hiểm: sau hủy ca mẫu, nghĩa vụ 480.000 đồng nhưng thực nhận vẫn 0 đồng |

## Bài thực hành

Bốn bài sau là **bốn ca độc lập**, tăng dần từ đọc trạng thái đến xử lý ngoại lệ và thiết kế bàn giao. Mỗi mã và số tiền chỉ dùng trong chính bài đó, không cộng vào `VP-2807` hay bài khác. Mọi minh chứng là dữ liệu nghiệp vụ giả lập được cung cấp sẵn.

### Bài 1. Phân biệt ba lớp trạng thái

`VP-C` có nghĩa vụ người bệnh 800.000 đồng và bảo hiểm 400.000 đồng. Người bệnh đã được xác nhận thu 300.000 đồng; `YT-C` cho 500.000 đồng đang chờ kết luận; bảo hiểm chưa trả. `XM-C` đã được kế toán nhận xử lý nhưng chưa có kết luận.

Yêu cầu đầu ra: lập một dòng đối chiếu gồm nghĩa vụ từng bên, tiền đã xác nhận thu từng bên, khoản đang chờ và chênh lệch người bệnh chưa được tiền đã thu bù đắp. Viết một thông báo quầy tối đa ba câu, trả lời có được yêu cầu nộp lại phần 500.000 đồng ngay hay không và giải thích vì sao trạng thái “đã nhận xử lý” chưa đủ để ghi đã thu.

### Bài 2. Minh chứng trùng, đến muộn và mâu thuẫn

`VP-D` chỉ có nghĩa vụ người bệnh 420.000 đồng, không có bên trả khác. `YT-D` cho toàn bộ số tiền này đã được duyệt kết luận đã thu từ `MC-D` lúc 14:00, chưa có hoàn hay điều chỉnh. Sau đó lần lượt tiếp nhận: (a) lại `MC-D`; (b) thông tin chờ có mốc nghiệp vụ 13:40; (c) `MC-X` khác tham chiếu, chưa xác định được có cùng khoản tiền hay không, mâu thuẫn với kết luận hiện có.

Yêu cầu đầu ra: bảng ba dòng, mỗi dòng ghi số đã xác nhận thu có thể khẳng định, cách xử lý kết luận hiện tại và công việc cần mở/lưu. Giải thích vì sao không cộng thêm 420.000 đồng ở (a), không làm lùi kết luận ở (b), không tự đảo tiền hoặc coi `MC-X` là trùng ở (c).

### Bài 3. Ngoại lệ quá hạn qua ca và giới hạn quyền xem

`VP-E` có người bệnh chịu 1.000.000 đồng, đã thu xác nhận 400.000 đồng và `YT-E` cho 600.000 đồng đang chờ. Không có bảo hiểm, hoàn hay điều chỉnh. `XM-E` thiếu căn cứ kết luận; mốc chuyển cấp giả lập là 30 phút. Phút 35, quầy đổi ca; kế toán `KT-01` đang phụ trách, dự kiến bàn giao cho `KT-02`. Nhân viên tiếp nhận `TN-01` chỉ cần phối hợp tình trạng; họ không được xem minh chứng tài chính chi tiết hoặc nội dung kết quả.

Yêu cầu đầu ra: (1) phiếu bàn giao tối thiểu tám trường và điều kiện để xác nhận đã bàn giao; (2) hai dòng phân quyền cho `KT-02` và `TN-01`; (3) ba tiêu chí Đã có–Khi–Thì, lần lượt cho quá hạn, người nhận chưa xác nhận và người không đủ quyền xem. Chỉ ra số tiền đã thu/đang chờ phải được giữ nguyên trong cả ba tình huống.

### Bài 4. Tổng hợp hủy dịch vụ trong lúc chờ

Dùng dữ kiện dưới đây như một ca độc lập, không cộng vào tình huống `VP-2807` hay ba bài trước.

Tài khoản giả lập `VP-B` có nghĩa vụ người bệnh 650.000 đồng, bên bảo hiểm 350.000 đồng. Người bệnh đã có khoản thu xác nhận 150.000 đồng; yêu cầu thu 500.000 đồng còn chờ. Bên bảo hiểm chưa thanh toán. Một dòng dịch vụ 200.000 đồng được hủy theo quyết định đã duyệt, gồm phần người bệnh 120.000 đồng và phần bảo hiểm 80.000 đồng. Khi quyết định hủy có hiệu lực, yêu cầu thu 500.000 đồng vẫn chưa có kết luận.

Yêu cầu:

1. Tính nghĩa vụ mới của mỗi bên. Xác định những số nào có thể khẳng định ngay và số nào vẫn chưa biết.
2. Lập hai nhánh sau xác minh: xác nhận đã thu đủ 500.000 đồng; hoặc kết luận được duyệt rằng yêu cầu không hình thành khoản thu. Trong mỗi nhánh, tính phần còn thiếu hoặc phần thu thừa cần xử lý.
3. Nêu hành động tại mốc quá hạn rà soát khi vẫn chưa đủ căn cứ. Có được yêu cầu người bệnh nộp lại 500.000 đồng hay không?
4. Sau khi xác nhận đã thu, cùng minh chứng xuất hiện lại rồi tới một thông tin đang chờ cũ. Viết kết quả mong đợi cho số đã thu và trạng thái kết luận.
5. Nêu tối thiểu sáu trường thông tin cần chuyển cho ca sau nếu hồ sơ vẫn chưa kết luận.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

#### Bài 1

| Nghĩa vụ người bệnh | Nghĩa vụ bảo hiểm | Đã thu người bệnh | Đã nhận bảo hiểm | Đang chờ từ người bệnh | Chênh lệch người bệnh chưa bù bằng tiền đã thu |
|---:|---:|---:|---:|---:|---:|
| 800.000 | 400.000 | 300.000 | 0 | 500.000 | 500.000 |

Thông báo mẫu: “Người bệnh chịu 800.000 đồng, đã xác nhận thu 300.000 đồng và 500.000 đồng đang chờ tại `YT-C`/`XM-C`. Không yêu cầu nộp lại phần đang chờ; kế toán đang xác minh.” Đã nhận xử lý chỉ nói ai chịu trách nhiệm công việc, không có nghĩa đã đủ minh chứng và phê duyệt kết luận tiền.

#### Bài 2

| Đầu vào | Số thu có thể khẳng định | Kết luận và công việc |
|---|---:|---|
| (a) Gặp lại `MC-D` | 420.000 | Giữ đã thu; liên kết dấu vết tiếp nhận lại với minh chứng đã có, không sinh khoản thu thứ hai |
| (b) Thông tin chờ của 13:40 | 420.000 | Giữ kết luận đã duyệt 14:00; lưu mốc nghiệp vụ và mốc tiếp nhận để giải thích vì sao thông tin này không làm lùi kết luận |
| (c) `MC-X` mâu thuẫn | 420.000 đã ghi nhận, kèm ngoại lệ chưa giải quyết | Giữ lịch sử và số đã ghi nhận; mở hồ sơ chênh lệch có người nhận, đối soát phạm vi/nguồn được phép và trình duyệt nếu cần điều chỉnh |

Việc lặp cùng bằng chứng không tạo tiền mới, thông tin cũ đến muộn không thay thế kết luận có căn cứ, còn tham chiếu khác chưa đủ để khẳng định trùng hay có thêm khoản tiền. Không được tự xóa/đảo khoản 420.000 đồng để giải quyết mâu thuẫn.

#### Bài 3

Phiếu mẫu: `VP-E`/lượt khám liên quan; `YT-E` và `XM-E`; người bệnh là bên trả, đơn vị đồng; nghĩa vụ 1.000.000; đã thu 400.000 và chờ 600.000; phiên bản phân bổ/phạm vi 600.000; tham chiếu căn cứ đã có và căn cứ còn thiếu; `KT-01` giao, `KT-02` dự kiến nhận; mốc 35 phút và cờ quá hạn; người nhận chuyển cấp/mốc rà soát kế tiếp; thời điểm nhận thực tế; nội dung đã thông báo. Chỉ xác nhận bàn giao khi `KT-02` đủ quyền và xác nhận nhận việc; trước đó không đóng `XM-E` hay bỏ trách nhiệm của bên giao theo quy trình giả lập.

| Vai trò | Thông tin và quyền phù hợp |
|---|---|
| `KT-02` | Xem minh chứng/phân bổ được phép, nhận việc và đề xuất kết luận; không tự duyệt đề xuất của mình theo quy tắc tách người lập/người duyệt của bài |
| `TN-01` | Xem chỉ báo đang xác minh, mã liên hệ nội bộ và thông tin tối thiểu cần phối hợp; không thấy minh chứng chi tiết hoặc nội dung kết quả |

- Đã có `XM-E` chưa đủ căn cứ, khi vượt 30 phút, thì bật cờ quá hạn và chuyển cấp có người nhận; không đổi kết luận tiền.
- Đã có đề nghị giao cho `KT-02`, khi chưa được xác nhận nhận việc, thì giữ việc mở và trách nhiệm bàn giao; không đánh dấu hoàn tất chỉ vì đã gửi phiếu.
- Đã có `TN-01` không đủ quyền, khi xem hồ sơ, thì chỉ hiển thị thông tin phối hợp được phép và không lộ minh chứng chi tiết.

Cả ba tình huống vẫn là 400.000 đồng đã thu, 600.000 đồng đang chờ; việc chuyển cấp, bàn giao hoặc giới hạn quyền không tạo ra bằng chứng tiền mới.

#### Bài 4

1. Nghĩa vụ người bệnh mới là 650.000 − 120.000 = 530.000 đồng. Nghĩa vụ bên bảo hiểm mới là 350.000 − 80.000 = 270.000 đồng. Đã xác nhận thu từ người bệnh 150.000 đồng, bên bảo hiểm 0 đồng. Chưa biết yêu cầu 500.000 đồng có hình thành khoản thu hay không; không ghi nhận tiền thừa thực nhận hoặc hoàn tiền từ khoản chưa rõ.
2. Nếu xác nhận đã thu đủ: tổng thu người bệnh 150.000 + 500.000 = 650.000 đồng; vượt nghĩa vụ mới 120.000 đồng, cần xử lý thu thừa theo phê duyệt. Trước xác nhận hoàn, tiền ròng đã thu vẫn là 650.000 đồng. Nếu đã có xác nhận hoàn 120.000 đồng thì tiền ròng còn 530.000 đồng. Nếu kết luận không hình thành khoản thu: đã thu vẫn là 150.000 đồng, chênh lệch nghĩa vụ 530.000 − 150.000 = 380.000 đồng; không có khoản 120.000 đồng từ yêu cầu này để hoàn. Chỉ xem xét quy trình thu tiếp sau khi kết luận rõ và giải phóng phạm vi chờ, không tự tạo yêu cầu mới.
3. Giữ chờ xác minh, nhắc/chuyển cấp và bàn giao có người nhận. Không yêu cầu nộp lại phần đang chờ. Quá hạn không chứng minh tiền chưa nhận.
4. Không cộng thêm 500.000 đồng khi gặp lại minh chứng; tổng đã thu vẫn 650.000 đồng trước khoản hoàn. Thông tin chờ cũ không làm lùi kết luận đã được duyệt; lịch sử vẫn được giữ.
5. Ví dụ: mã yêu cầu thu, tài khoản viện phí/lượt khám, bên trả tiền, số tiền và đơn vị tiền, phạm vi/phiên bản phân bổ, tham chiếu minh chứng, điểm chưa rõ, người nhận hồ sơ, lần rà soát và mốc kế tiếp, quyết định hủy liên quan.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chờ xác minh” không xóa nghĩa vụ viện phí nhưng cũng không có nghĩa có thể thu lại ngay?
2. Một quyết định chấp thuận quyền lợi của bên bảo hiểm khác với xác nhận đã nhận tiền ở điểm nào?
3. Khi hợp nhất hai hồ sơ người bệnh đã được duyệt, những liên kết nào phải giữ để một khoản chờ không xuất hiện như hai khoản độc lập?
4. Minh chứng mâu thuẫn cần xử lý khác nhau thế nào khi yêu cầu chưa kết luận và khi đã xác nhận thu?
5. Vì sao phê duyệt đề nghị hoàn chưa đủ để giảm tiền ròng đã xác nhận thu?
6. Điều chỉnh `KQ-01` từ phiên bản 1 sang 2 có tự tạo thêm lần thu không? Quầy cần biết gì thay vì xem toàn bộ nội dung kết quả?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Nghĩa vụ vẫn theo phân bổ hiện hành, còn chờ xác minh diễn tả việc chưa biết kết quả của một yêu cầu cụ thể. Phần đang chờ được bảo vệ khỏi thu lặp, bởi chưa đủ căn cứ khẳng định tiền chưa được nhận; cũng chưa được tính là đã thu.
2. Chấp thuận quyền lợi cho biết trách nhiệm/quyết định của bên chi trả đối với phạm vi dịch vụ, không chứng minh khoản tiền tương ứng đã được nhận. Vì vậy bảng đối chiếu phải có hai cột nghĩa vụ và thực nhận riêng cho từng bên.
3. Giữ mã người bệnh gốc/hiện hành, lượt khám, tài khoản viện phí, yêu cầu thu, hồ sơ xác minh cùng phạm vi/phân bổ và minh chứng liên quan. Như vậy có thể tra cùng một câu chuyện từ hai mã định danh mà không nhân đôi yêu cầu hoặc mất lịch sử; hợp nhất không tự kết luận tiền.
4. Khi chưa kết luận, giữ chờ xác minh và làm rõ căn cứ trước khi duyệt. Khi đã xác nhận thu, bảo toàn kết luận/lịch sử đã ghi nhận, mở hồ sơ chênh lệch và chỉ điều chỉnh theo căn cứ được duyệt riêng; không tự quay về chờ hoặc xóa tiền cũ.
5. Phê duyệt là quyền tiến hành xử lý, còn xác nhận hoàn mới là căn cứ cho khoản hoàn đã xảy ra theo quy trình giả lập. Trước xác nhận, chỉ ghi công việc cần hoàn và giữ tiền ròng chưa giảm để không báo sai số thực nhận.
6. Không. Kết quả có lịch sử phiên bản riêng, không tự xác định thay đổi nghĩa vụ hay một lần cung cấp dịch vụ mới. Quầy chỉ cần tham chiếu phiên bản/quyết định điều chỉnh viện phí nếu có và trạng thái phối hợp được phép; nội dung chuyên môn không cần thiết cho đối soát tiền.

</details>

## Checklist trước khi xuất bản

- [ ] Tách rõ hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và tài khoản viện phí; không dùng một trạng thái thu tiền thay cho tất cả.
- [ ] Quầy khác nhìn thấy riêng số đã xác nhận thu, số đang chờ, chênh lệch chưa bù đắp và mã hồ sơ/người phụ trách.
- [ ] Tình huống đổi quầy không tạo được yêu cầu thu trùng phần nghĩa vụ đang chờ; không cấm nhầm khoản độc lập ngoài phạm vi đó.
- [ ] Quá hạn tạo nhắc/chuyển cấp và mốc tiếp theo, không tự ghi thất bại, thu lại hoặc xác nhận tiền.
- [ ] Có kết quả mong đợi riêng cho minh chứng trùng, thông tin cũ đến muộn và minh chứng mâu thuẫn trước/sau kết luận.
- [ ] Quyết định hủy giữ phân bổ gốc và phiên bản mới; đề nghị hoàn, phê duyệt hoàn và xác nhận hoàn được phân biệt rõ.
- [ ] Hợp nhất hồ sơ được duyệt vẫn tra được mã gốc, lượt khám, tài khoản, yêu cầu và hồ sơ chờ; không nhân đôi khoản thu.
- [ ] Điều chỉnh kết quả giữ quan hệ phiên bản và người duyệt riêng; không tự tạo lần thu hoặc làm lộ nội dung ngoài quyền.
- [ ] Mỗi hồ sơ chờ có chủ xử lý, người nhận bàn giao đã xác nhận và bước kế tiếp; không đóng việc khi trách nhiệm chưa được nhận.
- [ ] Đối chiếu nghĩa vụ và thực nhận theo từng bên; các tổng của ca mẫu khớp 1.200.000 = 720.000 + 480.000 đồng sau hoàn.
- [ ] Kiểm thử quyền xem minh chứng của quầy, tiếp nhận, kế toán và người duyệt; dấu vết chỉ chứa thông tin cần thiết, có tham chiếu được kiểm soát.
- [ ] Chỉ dùng dữ liệu và minh chứng giả lập cho bài tập, không thực hiện giao dịch, không cung cấp hướng dẫn chẩn đoán/điều trị hoặc tư vấn tài chính/pháp lý.

## Tổng kết

Chờ xác minh là cách mô hình hóa một điều chưa biết, không phải một nhãn thất bại tạm thời. Một quy trình thu tiền đáng tin cậy phải bảo vệ khoản đang chờ khỏi thu lặp, tiếp nhận minh chứng theo đúng phạm vi, kết luận có phê duyệt và giữ nguyên dấu vết khi điều chỉnh. Chỉ khi những điều này rõ ràng thì quầy, kế toán và các bộ phận liên quan mới có thể tiếp tục cùng một câu chuyện nghiệp vụ qua nhiều ca làm việc.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng để tra cứu khái niệm, không quy định trực tiếp trạng thái chờ, mốc 15/30 phút hoặc cơ cấu duyệt của ca giả lập. Bài cố định tham chiếu FHIR R4 (4.0.1), không khẳng định đây là phiên bản mới nhất.

1. [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html): tra vai trò tài khoản làm điểm liên kết phí, thanh toán, điều chỉnh và các bên chịu trách nhiệm; không coi bản thân Account là danh sách đầy đủ các khoản thu.
2. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): tra phân bổ khoản thanh toán và ranh giới với ClaimResponse; quyết định chấp thuận quyền lợi không đồng nghĩa khoản tiền đã được thanh toán.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra thông tin sự kiện, tác nhân, thời điểm, đối tượng và mục đích nhật ký kiểm toán; dùng để tham khảo dấu vết/giới hạn truy cập, không thay chứng cứ tài chính.
