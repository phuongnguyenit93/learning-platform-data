# Phiên bản biểu phí và nguyên tắc chốt đơn giá

> **Trọng tâm:** Chọn đúng phiên bản biểu phí theo cơ sở, chương trình áp dụng cho khóa và sự kiện chốt giá của từng nghĩa vụ. **Nguyên tắc cốt lõi:** Giữ nguyên căn cứ đã chốt; biểu phí mới hoặc trạng thái chưa thanh toán không tự cho phép viết lại giá của lần đăng ký cũ.

## Mục tiêu học tập

- Phân biệt phiên bản biểu phí với phiên bản chính sách và các mốc phê duyệt, hiệu lực, phát sinh, ghi nhận.
- Xác định nguồn nghĩa vụ từ lần đăng ký hoặc lần thi, không gộp với học phần, lớp học phần hay kỳ học.
- Lập quy tắc chọn giá duy nhất theo cơ sở, chương trình/khóa và thời điểm nghiệp vụ.
- Tính học phí, phát hiện thiếu giá hoặc chồng lấn giá và xử lý các nhánh danh sách chờ, học lại, nhập muộn.
- Thiết kế hồ sơ chốt và điều chỉnh để tái hiện được căn cứ mà không sửa đè lịch sử.

## 1. Vì sao biểu phí phải có phiên bản?

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, một người học có thể nhận thông báo mức học phí khi nhập học, đăng ký nhiều lớp học phần ở các thời điểm khác nhau, học lại một học phần và dự thi lại sau khi kết thúc kỳ. Những sự kiện này không nhất thiết dùng cùng một mức giá.

Một biểu phí đang hiển thị hôm nay chưa chắc là biểu phí phải áp dụng cho một nghĩa vụ đã phát sinh trước đó. Ngược lại, đơn giá đã chốt cho một lần đăng ký trước không tự động được dùng cho mọi lần học tiếp theo.

Bài học này phân tích hai quyết định nghiệp vụ của **Biểu phí đào tạo**:

1. **Phiên bản nào đủ điều kiện áp dụng?**
2. **Tại sự kiện nào, đơn giá trở thành căn cứ cố định của một nghĩa vụ cụ thể?**

Ví dụ và số tiền dưới đây là dữ liệu giả định để phân tích nghiệp vụ của BUSINESS_DOMAIN_EDUCATION, không phải mức thu hay quy định pháp luật áp dụng cho một trường cụ thể.

> Mỗi quyết định về mức thu phải trả lời được: cơ sở nào, đối tượng nào, chính sách phiên bản nào, biểu phí phiên bản nào và sự kiện nào đã làm giá được chốt?

## 2. Những đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong xác định mức thu |
|---|---|
| Học phần | Đơn vị trong danh mục hoặc chương trình, chẳng hạn Cơ sở dữ liệu; có số tín chỉ và cấu phần đào tạo theo phiên bản chương trình |
| Lớp học phần | Lần tổ chức giảng dạy cụ thể của học phần trong một kỳ, tại cơ sở hoặc theo hình thức xác định |
| Kỳ đào tạo | Khoảng tổ chức học tập và đăng ký; có thể là một chiều chọn giá nhưng không mặc nhiên là thời điểm chốt giá |
| Lần đăng ký | Một lần người học được tiếp nhận vào lớp học phần; mang căn cứ chốt học phí riêng theo chính sách |
| Lần thi | Một lượt dự thi hoặc được phép thi của một lần đăng ký; không mặc nhiên tạo thêm học phí học phần |
| Khoản phải thu | Nghĩa vụ tiền phát sinh từ sự kiện và quy tắc thu; có thể là học phí, lệ phí thi lại hoặc khoản khác |
| Phiên bản biểu phí | Tập mức giá có định danh và phạm vi hiệu lực xác định |
| Phiên bản chính sách | Tập quy tắc chọn biểu phí, xác định thời điểm chốt, xử lý thay đổi và ngoại lệ |

Một học phần ba tín chỉ có thể mở nhiều lớp học phần. Mỗi lớp có người học thuộc nhiều khóa tuyển sinh. Một người có thể có lần đăng ký học lại vào kỳ sau và có nhiều lần thi liên quan đến lần đăng ký đó. Không được lấy mã học phần làm khóa duy nhất để suy ra “đã thu rồi” hay “vẫn dùng giá cũ”.

Ví dụ:

- Lần đăng ký ĐK-101 vào lớp LHP-201 của học phần CSDL đã chốt học phí.
- Lần thi TH-101-2 là lần thi thứ hai gắn với ĐK-101. Chỉ phát sinh lệ phí thi lại nếu chính sách có quy định và người học thuộc diện chịu khoản thu ấy.
- Lần đăng ký ĐK-205 vào một lớp học phần ở kỳ sau là một lần học lại, không phải TH-101-3. Giá của ĐK-205 được xác định bằng quy tắc dành cho lần đăng ký mới, có xét diện học lại.

Phân biệt này ngăn hai lỗi trái ngược: thu lại học phí vì phát sinh lần thi mới, hoặc giữ đơn giá học phí cũ chỉ vì người học đã từng học cùng mã học phần.

## 3. Một phiên bản biểu phí cần thể hiện điều gì?

### 3.1. Định danh và phạm vi

Một phiên bản không chỉ là tệp có tên “Biểu phí mới nhất”. Nó cần có mã ổn định, chẳng hạn BP-A-2027-01, và các thuộc tính đủ để xác định đối tượng áp dụng:

- Đơn vị ban hành, cơ sở chịu trách nhiệm áp dụng.
- Khoản thu: học phí lý thuyết, học phí thực hành, lệ phí thi lại…
- Bậc đào tạo, chương trình, hình thức đào tạo.
- Khóa tuyển sinh hoặc nhóm người học nếu chính sách phân biệt.
- Kỳ, địa điểm tổ chức hoặc nhóm học phần nếu có ảnh hưởng đến mức thu.
- Đơn vị tính: đồng/tín chỉ, đồng/lần thi, đồng/học kỳ…
- Mức giá, tiền tệ và quy tắc làm tròn liên quan.
- Khoảng hiệu lực nghiệp vụ, thông tin phê duyệt và phiên bản bị thay thế nếu có.

Không cần đưa mọi chiều vào mọi biểu phí. Nhưng một chiều đã ảnh hưởng đến giá thì không được để người vận hành tự suy đoán.

**Cơ sở áp dụng không luôn trùng với nơi đặt phòng học.** Một lớp học tại cơ sở B có thể phục vụ người học do cơ sở A quản lý. Chính sách phải xác định dùng cơ sở quản lý người học, cơ sở tổ chức lớp hay cơ sở cung cấp dịch vụ. Khi học trực tuyến hoặc học liên cơ sở, không được mặc nhiên dùng vị trí truy cập hay địa chỉ phòng thi để chọn biểu phí.

### 3.2. Phiên bản biểu phí khác phiên bản chính sách

Biểu phí trả lời **mức tiền bao nhiêu**. Chính sách trả lời **chọn mức ấy khi nào và cho ai**.

Ví dụ:

- BP-A-2027-01: học phí lý thuyết 760.000 đồng/tín chỉ.
- CS-A-03: đơn giá được chốt khi lần đăng ký được chấp nhận chính thức; ngày được chấp nhận là ngày dùng để tìm biểu phí.
- CS-A-04: một nhóm chương trình mới được chốt đơn giá theo kỳ thay vì theo từng lần đăng ký.

Thay đổi chính sách chốt giá có thể xảy ra dù bảng đơn giá không đổi. Ngược lại, trường có thể tăng mức giá nhưng giữ nguyên quy tắc chọn giá. Vì vậy, ghi duy nhất mã biểu phí không đủ để giải thích toàn bộ quyết định.

Phiên bản chính sách cũng cần phạm vi cơ sở, đối tượng và hiệu lực. Việc chuyển từ CS-A-03 sang CS-A-04 phải chỉ rõ các lần đăng ký đang tồn tại được giữ nguyên hay thuộc một phương án chuyển tiếp.

### 3.3. Không sửa đè lịch sử đã được dùng

Có thể sửa bản dự thảo trước phê duyệt. Sau khi một phiên bản đã được dùng làm căn cứ chốt giá, thay đổi mức tiền hoặc phạm vi bằng cách sửa đè sẽ làm mất khả năng giải thích khoản thu cũ.

Cách xử lý nghiệp vụ thích hợp là:

1. Tạo phiên bản kế tiếp hoặc quyết định đính chính có liên kết đến bản trước.
2. Xác định hiệu lực và nhóm đối tượng bị ảnh hưởng.
3. Phân biệt áp dụng cho phát sinh mới với điều chỉnh nghĩa vụ đã tồn tại.
4. Giữ lại căn cứ đã dùng cho mỗi lần chốt.

Một lỗi chính tả trong phần mô tả có thể được đính chính theo quy trình lưu dấu. Sửa 700.000 thành 760.000 đồng là thay đổi nội dung tài chính, không phải thao tác “làm sạch dữ liệu”.

## 4. Thời gian hiệu lực, phê duyệt và ghi nhận

### 4.1. Các mốc không đồng nghĩa

| Mốc | Câu hỏi được trả lời |
|---|---|
| Ngày phê duyệt | Khi nào người có thẩm quyền chấp thuận phiên bản? |
| Ngày công bố | Khi nào đối tượng liên quan có thể biết thông tin? |
| Bắt đầu và kết thúc hiệu lực | Những phát sinh nào thuộc phạm vi thời gian của phiên bản? |
| Thời điểm sự kiện nghiệp vụ | Việc đăng ký được chấp nhận, dự thi hoặc sử dụng dịch vụ thực sự xảy ra khi nào? |
| Thời điểm hệ thống ghi nhận | Khi nào dữ liệu sự kiện được nhập vào hệ thống? |
| Thời điểm chốt giá | Khi nào mức giá trở thành căn cứ cố định cho nghĩa vụ đang xét? |
| Ngày lập thông báo thu hoặc chứng từ | Khi nào khoản tiền được trình bày hoặc ghi nhận theo quy trình tài chính? |

Phiên bản được phê duyệt hôm nay nhưng bắt đầu hiệu lực tháng sau không được dùng sớm chỉ vì trạng thái là “đã duyệt”. Phiên bản đã hết hiệu lực vẫn cần để giải thích các lần đăng ký trước đây.

Khoảng hiệu lực có thể biểu diễn theo nguyên tắc **bao gồm đầu, không bao gồm cuối**:

```text
BP-A-2026-02: [01/08/2026 00:00, 01/01/2027 00:00)
BP-A-2027-01: [01/01/2027 00:00, 01/08/2027 00:00)
```

Một phát sinh đúng 00:00 ngày 01/01/2027 thuộc khoảng sau, nếu đó là mốc nghiệp vụ mà chính sách sử dụng. Cần thống nhất múi giờ của cơ sở; không để cùng sự kiện bị phân vào hai khoảng vì cách hiển thị ngày khác nhau.

### 4.2. Nhập muộn không có nghĩa là phát sinh muộn

Giả sử đơn đăng ký được chấp nhận hợp lệ ngày 29/12/2026 nhưng đến 03/01/2027 mới nhập hệ thống. Nếu chính sách dùng thời điểm chấp nhận, phải dùng ngày 29/12 kèm bằng chứng được chấp thuận, không dùng ngày nhập để đẩy người học sang mức mới.

Tuy nhiên, người nhập liệu không được tự lùi ngày chỉ để hưởng giá cũ. Cần quyền xác nhận sự kiện nhập muộn, chứng cứ và lý do. Nếu không xác minh được thời điểm, hồ sơ phải chờ xử lý theo quy trình, không tự chọn ngày có lợi hoặc bất lợi cho người học.

Khi có quyết định được ban hành sau nhưng ghi hiệu lực từ trước, cần quản lý cả hai chiều:

- Quy định có hiệu lực đối với thời điểm phát sinh nào?
- Tại thời điểm ra quyết định chốt ban đầu, trường đã biết và đã phê duyệt căn cứ nào?

Điều này cho phép phân biệt một quyết định đúng theo thông tin lúc đó với một sai sót cần sửa. Hiệu lực hồi tố không được mặc nhiên suy ra từ việc nhân viên nhập ngày bắt đầu trong quá khứ.

## 5. Chọn đúng phiên bản trước khi chốt

Có thể mô tả đường đi quyết định như sau:

```mermaid
flowchart TD
    A["Sự kiện lần đăng ký hoặc lần thi"] --> B["Xác nhận nguồn nghĩa vụ và trạng thái học vụ"]
    B --> E["Xác định loại khoản thu, cơ sở, chương trình và khóa"]
    E --> F["Chọn phiên bản chính sách và mốc thời gian chọn giá"]
    F --> C{"Đã đến sự kiện chốt theo chính sách?"}
    C -->|Chưa| D["Chỉ hiển thị tạm tính nếu đủ dữ kiện; không chốt"]
    C -->|Rồi| G["Tìm biểu phí đúng phạm vi và khoảng hiệu lực"]
    G --> H{"Có đúng một căn cứ hợp lệ?"}
    H -->|Không có hoặc xung đột| I["Chặn chốt khoản chịu ảnh hưởng; chuyển xử lý căn cứ"]
    H -->|Có| J["Kiểm tra đơn vị tính, lượng tính phí và ngoại lệ được duyệt"]
    J --> K["Tính tiền, chốt và lưu ảnh chụp căn cứ"]
    K --> L["Phát thông báo thu; giữ lịch sử nếu có điều chỉnh"]
```

### 5.1. Không dùng quy tắc “lấy phiên bản mới nhất”

Trước hết phải thu hẹp đúng phạm vi: cơ sở, chương trình, khóa, diện học, loại khoản thu và mốc hiệu lực. Trong phạm vi đã phù hợp, phiên bản hợp lệ phải được xác định rõ.

Nếu có cả biểu phí chung và biểu phí riêng cho một chương trình, chính sách cần ghi thứ tự ưu tiên hoặc ngoại lệ cụ thể. Không tự đặt quy tắc “càng nhiều điều kiện càng ưu tiên” nếu văn bản áp dụng không quy định.

Ba kết quả có thể xảy ra:

| Kết quả tìm giá | Cách xử lý |
|---|---|
| Có đúng một căn cứ hợp lệ | Tiếp tục kiểm tra và chốt |
| Không có căn cứ | Báo thiếu biểu phí, chặn việc chốt khoản chịu ảnh hưởng |
| Có nhiều căn cứ nhưng không có quy tắc phân giải | Báo xung đột phạm vi/hiệu lực, không tự chọn giá cao nhất, thấp nhất hoặc bản nhập sau cùng |

“Không tìm thấy giá” khác “miễn thu”. Mức 0 chỉ hợp lệ nếu có căn cứ miễn hoặc mức giá 0 được quy định rõ.

### 5.2. Kiểm tra trước khi đưa phiên bản vào sử dụng

Người phụ trách biểu phí cần kiểm tra ít nhất:

- Có chồng lấn với phiên bản đang áp dụng trong cùng phạm vi không?
- Có khoảng trống ở thời điểm chuyển tiếp không?
- Mức giá mới có được dùng đúng loại tín chỉ hoặc loại khoản thu không?
- Các nhóm được bảo lưu giá theo khóa còn được bao phủ không?
- Các cơ sở khác có bị ảnh hưởng ngoài ý định không?
- Có bản dự thảo hoặc bản chưa đến hiệu lực bị chọn nhầm không?
- Các mức tăng, giảm hoặc ngoại lệ đã có căn cứ phê duyệt chưa?

Phê duyệt biểu phí và cho phép điều chỉnh các khoản đã chốt là hai quyền nghiệp vụ khác nhau. Một người được cập nhật giá mới không mặc nhiên có quyền thay giá của mọi nghĩa vụ trong quá khứ.

## 6. Nguyên tắc chốt đơn giá

### 6.1. Chọn một sự kiện đủ rõ và có thể chứng minh

Các mô hình thường gặp gồm:

| Mô hình | Sự kiện hoặc mốc chọn giá | Điều phải quy định thêm |
|---|---|---|
| Theo lần đăng ký | Lần đăng ký được chấp nhận chính thức | Bản nháp, danh sách chờ và đăng ký lại sau hủy được xử lý thế nào? |
| Theo kỳ | Một mốc chốt giá của kỳ áp dụng cho nhóm người học | Đăng ký bổ sung giữa kỳ, học kỳ phụ có dùng cùng giá không? |
| Theo khóa tuyển sinh | Nhóm người học được bảo lưu mức hoặc lộ trình giá | Thời hạn bảo lưu, học chậm tiến độ, chuyển chương trình, học lại |
| Theo dịch vụ/lần thi | Sự kiện được phép dự thi hoặc phát sinh dịch vụ | Vắng thi, hủy thi, thi bù và thi lại có chịu phí không? |

Không có mô hình nào đúng cho mọi trường. Trong một cơ sở, học phí và lệ phí thi lại cũng có thể có mốc chọn giá khác nhau.

“Bấm đăng ký” chưa chắc đã là chốt giá. Nếu đơn còn chờ duyệt, thiếu điều kiện tiên quyết hoặc đang ở danh sách chờ, cần phân biệt **giá tạm tính** với **giá đã chốt**. Giao diện phải cho biết trạng thái để người học không nhầm một con số tham khảo là cam kết.

### 6.2. Chốt đơn giá không đồng nghĩa chốt tất cả số tiền

Với khoản tính theo tín chỉ:

```text
Học phí gốc = Đơn giá đã chốt × Số tín chỉ tính phí đã xác định
```

Nếu học phần có cấu phần tính giá riêng:

```text
Học phí gốc
  = Tín chỉ lý thuyết tính phí × Giá lý thuyết
  + Tín chỉ thực hành tính phí × Giá thực hành
```

Số tín chỉ tích lũy để tốt nghiệp không mặc nhiên bằng số tín chỉ tính phí. Học phần miễn học, công nhận tương đương hoặc học lại có thể có cách tính riêng. Phải lưu cơ sở xác định lượng tính phí và phiên bản học phần/chương trình liên quan, không đọc số tín chỉ hiện tại trong danh mục để tính lại mọi khoản cũ.

Sau khi chốt đơn giá, số lượng tính phí vẫn chỉ được thay đổi theo quy trình được phép. Nếu chính sách cho chốt giá nhưng chưa chốt lượng, trạng thái phải thể hiện rõ. Không nên tuyên bố “đã chốt học phí cuối cùng” khi một đầu vào còn tạm tính.

Các khoản miễn giảm, học bổng, hỗ trợ, thanh toán và hoàn tiền phải được phân biệt với giá gốc:

- Miễn giảm làm thay đổi phần nghĩa vụ phải trả theo căn cứ riêng, không âm thầm đổi đơn giá biểu phí.
- Đã nộp tiền là trạng thái thanh toán, không phải một phiên bản giá.
- Số dư phải nộp có thể thay đổi do thanh toán mà giá gốc không đổi.
- Lập thông báo thu hoặc chứng từ trễ không phải lý do dùng mức giá ở ngày lập.

Nếu một khoản giảm có điều kiện được hưởng tại thời điểm sau, hệ thống có thể ghi nhận điều chỉnh theo chính sách ấy mà không viết lại lịch sử giá gốc.

### 6.3. Lưu “ảnh chụp căn cứ” cho từng lần chốt

Một lần chốt cần đủ thông tin để giải thích mà không phụ thuộc vào trạng thái mới nhất của danh mục:

| Nhóm dữ kiện | Ví dụ cần giữ |
|---|---|
| Nguồn nghĩa vụ | Mã lần đăng ký hoặc lần thi; loại khoản thu |
| Bối cảnh đào tạo | Người học, chương trình/khóa, kỳ, lớp học phần, cơ sở được dùng để chọn giá |
| Quy tắc | Mã và phiên bản chính sách, nhánh áp dụng, căn cứ ngoại lệ nếu có |
| Giá | Mã phiên bản biểu phí, dòng giá, đơn giá, đơn vị và tiền tệ |
| Lượng | Tín chỉ/số lần chịu phí, cách phân loại và phiên bản dữ kiện nguồn |
| Thời gian | Mốc sự kiện dùng để chọn giá, thời điểm chốt và thời điểm ghi nhận |
| Kiểm soát | Người/quy trình thực hiện, lý do, liên kết quyết định phê duyệt |
| Kết quả | Số tiền gốc, cách làm tròn, trạng thái và liên kết bản điều chỉnh nếu có |

Giữ tham chiếu đến biểu phí và giữ giá trị đã áp dụng bổ trợ cho nhau. Chỉ giữ một con số thì khó giải thích; chỉ giữ tham chiếu mà cho sửa đè biểu phí thì không tái hiện được quyết định.

Chốt lại cùng một sự kiện không được tự tạo thêm khoản học phí. Cần nhận diện một nghĩa vụ theo nguồn phát sinh và loại khoản thu; trường hợp tính lại phải phân biệt với một nghĩa vụ mới.

## 7. Sản phẩm mẫu: đổi biểu phí giữa giai đoạn đăng ký

### 7.1. Dữ kiện giả định

Cơ sở A quản lý chương trình Cử nhân hệ chính quy khóa 2026. Kỳ K2026-2 cho phép đăng ký chính thức và bổ sung qua thời điểm chuyển năm. Các khoản dưới đây chỉ xét học phí lý thuyết, không có miễn giảm.

**Chính sách CS-A-03** đang áp dụng cho toàn bộ các lần đăng ký trong ví dụ:

- Chọn cơ sở theo đơn vị quản lý chương trình của người học.
- Đơn giá được chốt theo thời điểm từng lần đăng ký được chấp nhận chính thức.
- Chuyển lớp cùng học phần trong cùng kỳ, cùng lượng tính phí và cùng phạm vi giá được giữ lần đăng ký cùng căn cứ chốt.
- Hủy rồi tạo một lần đăng ký mới được xem là phát sinh mới; việc giải quyết nghĩa vụ của lần bị hủy theo chính sách hủy riêng.
- Thay biểu phí không tự điều chỉnh các khoản đã chốt.

| Phiên bản | Phạm vi | Hiệu lực | Giá/tín chỉ |
|---|---|---|---:|
| BP-A-2026-02 | Cơ sở A, chương trình và khóa nêu trên, lý thuyết | 01/08/2026 đến trước 01/01/2027 | 700.000 đồng |
| BP-A-2027-01 | Cùng phạm vi | 01/01/2027 đến trước 01/08/2027 | 760.000 đồng |
| BP-B-2027-01 | Cơ sở B, phạm vi riêng của B | 01/01/2027 đến trước 01/08/2027 | 680.000 đồng |

Các phiên bản đều đã được phê duyệt trước thời điểm bắt đầu hiệu lực.

### 7.2. Các phát sinh và kết quả

| Phát sinh | Cách xác định | Kết quả |
|---|---|---:|
| ĐK-01, học phần 3 tín chỉ, chấp nhận 28/12/2026; lập thông báo thu 04/01/2027 | Dùng BP-A-2026-02, không dùng ngày lập thông báo | 3 × 700.000 = 2.100.000 đồng |
| ĐK-02, học phần 2 tín chỉ, chấp nhận 05/01/2027 | Dùng BP-A-2027-01 dù cùng kỳ với ĐK-01 | 2 × 760.000 = 1.520.000 đồng |
| ĐK-01 chuyển sang lớp khác ngày 06/01, thỏa điều kiện giữ lần đăng ký | Không phát sinh lần chốt mới chỉ vì đổi lớp | Giữ 2.100.000 đồng |
| ĐK-03, 3 tín chỉ, chấp nhận 08/01; người học do A quản lý nhưng lớp học đặt tại B | CS-A-03 chọn cơ sở A | 3 × 760.000 = 2.280.000 đồng |
| ĐK-04, 2 tín chỉ, chấp nhận hợp lệ 30/12; nhập dữ liệu 03/01, có chứng cứ được xác nhận | Dùng ngày sự kiện 30/12, không dùng ngày nhập | 2 × 700.000 = 1.400.000 đồng |

ĐK-01 và ĐK-02 có hai đơn giá trong cùng một kỳ là kết quả đúng **theo CS-A-03 của ví dụ**. Nếu trường lựa chọn mô hình chốt theo kỳ, kết quả có thể khác; không được dùng ví dụ này để khẳng định mọi trường phải thu hai mức trong một kỳ.

Cũng không dùng BP-B-2027-01 chỉ vì lớp của ĐK-03 đặt tại B. Giá của B không phải giá dự phòng khi thiếu dòng giá của A.

### 7.3. Khi phát sinh lần thi

Sau đó ĐK-01 có lần thi thứ hai TH-01-2. Muốn tính lệ phí, phải xác định:

1. Đây là thi lại, thi bù hay một loại lần thi khác?
2. Người học có thuộc diện chịu lệ phí không?
3. Chính sách lệ phí thi dùng mốc nào để chọn giá?
4. Biểu phí cho loại lần thi đó tại cơ sở tương ứng là phiên bản nào?

Không thể lấy 700.000 đồng/tín chỉ của ĐK-01 làm lệ phí thi. Cũng không nhân lại ba tín chỉ để thu thêm học phí chỉ vì số thứ tự lần thi bằng hai.

### 7.4. Hồ sơ đầu-cuối và bộ quy tắc nghiệm thu

Bổ sung định danh cho ĐK-01: người học SV-01 thuộc chương trình **CT-CN-2026-v1** áp dụng khóa 2026 tại A; đăng ký học phần **HP-CSDL-v2**, lớp **LHP-CSDL-01**, kỳ K2026-2. Chương trình xác định 3 tín chỉ lý thuyết tính phí. Theo quy chế học vụ giả định **HV-A-2026-v1**, học phần tiên quyết HP-LT đã đạt, lịch lớp không trùng với các lần đăng ký còn hiệu lực và lớp còn suất tại thời điểm chấp nhận. CS-A-03 và HV-A-2026-v1 đều được cơ sở A phê duyệt cho phạm vi này; chúng là dữ kiện của ví dụ, không phải quy tắc chung cho mọi trường.

Luồng đầu-cuối: tiếp nhận yêu cầu → kiểm chứng học vụ theo CT-CN-2026-v1 và HV-A-2026-v1 → xác nhận suất và chấp nhận ĐK-01 ngày 28/12/2026 → chọn BP-A-2026-02 theo CS-A-03 → chốt 3 × 700.000 → phát thông báo thu ngày 04/01/2027. Sản phẩm bàn giao là hồ sơ sau, kèm bộ quy tắc kiểm chứng bên dưới:

| Trường hồ sơ | Giá trị đã chốt |
|---|---|
| Nguồn và loại nghĩa vụ | ĐK-01; học phí lý thuyết; không phải nguồn TH-01-2 |
| Định danh nghĩa vụ | NV-ĐK-01-HP; duy nhất cho nguồn ĐK-01 và loại học phí này |
| Bối cảnh | SV-01; A; CT-CN-2026-v1; khóa 2026; K2026-2; HP-CSDL-v2; LHP-CSDL-01 |
| Căn cứ học vụ | HV-A-2026-v1; tiên quyết đạt; không trùng lịch; suất đã được xác nhận |
| Quy tắc chọn giá | CS-A-03; chọn cơ sở quản lý chương trình; mốc chấp nhận ĐK-01 |
| Thời điểm chọn giá và chốt | 28/12/2026 10:00, múi giờ của A là Asia/Ho_Chi_Minh; cùng thời điểm chấp nhận |
| Biểu phí và dòng giá | BP-A-2026-02; dòng học phí lý thuyết đúng chương trình/khóa |
| Giá và lượng | 700.000 VND/tín chỉ; 3 tín chỉ lý thuyết tính phí từ CT-CN-2026-v1 |
| Kết quả | 2.100.000 VND; số tiền nguyên đồng, không phát sinh làm tròn; đã chốt giá và lượng |
| Ghi nhận và truy vết | Ghi nhận 28/12/2026 10:00; tiến trình chốt học phí; liên kết quyết định phê duyệt CS-A-03 và BP-A-2026-02 |
| Thanh toán và điều chỉnh | Chưa thanh toán tại lúc chốt; chưa có bản điều chỉnh; thông báo thu lập 04/01/2027 |

**Bộ quy tắc nghiệm thu:**

| Mã | Given: dữ kiện | When: sự kiện | Then: kết quả cần quan sát |
|---|---|---|---|
| AC-01 | ĐK-01 hợp lệ, có đúng một giá và chưa có nghĩa vụ học phí | Chấp nhận và chốt ngày 28/12 | Một NV-ĐK-01-HP bằng 2.100.000 đồng với đủ căn cứ trong hồ sơ |
| AC-02 | ĐK-01 đã có NV-ĐK-01-HP | Tiến trình nhận lại cùng sự kiện | Trả hồ sơ hiện có, không tạo khoản thu thứ hai |
| AC-03 | ĐK-01 đã chốt, chưa nộp tiền | Lập thông báo thu ngày 04/01 hoặc công bố giá mới | Giữ 2.100.000 đồng, không chọn lại theo ngày lập thông báo |
| AC-04 | Lần đăng ký hợp lệ nhưng không có giá, hoặc có hai giá chưa phân giải | Yêu cầu chốt | Chặn chốt, lưu lý do thiếu/xung đột; không mặc định 0 và không chọn giá tùy ý |
| AC-05 | ĐK-01 chuyển lớp, vẫn thỏa CS-A-03 và điều kiện học vụ của lớp nhận | Ghi nhận chuyển lớp | Giữ nguồn nghĩa vụ và 2.100.000 đồng; lưu lịch sử lớp cũ/mới |
| AC-06 | ĐK-02 đã bị ghi sai 1.400.000 đồng | Phê duyệt sửa căn cứ sang BP-A-2027-01 | Giữ khoản gốc, thêm điều chỉnh tăng 120.000 đồng; chạy lại không tăng thêm lần nữa |

**Bốn lựa chọn thiết kế và lý do:**

1. Dùng lần đăng ký cùng loại khoản thu làm nguồn nghĩa vụ để hai người học cùng học phần không bị gộp, đồng thời xử lý lặp một sự kiện không thu hai lần.
2. Lưu cả phiên bản chính sách, biểu phí và giá trị áp dụng để giải thích được lý do chọn 700.000 đồng ngay cả khi biểu phí hiện hành đã đổi.
3. Lưu phiên bản chương trình theo khóa và lượng tính phí riêng để cập nhật tín chỉ danh mục hoặc công nhận tín chỉ sau này không âm thầm tính lại khoản cũ.
4. Tách thời điểm chấp nhận, ghi nhận và thông báo thu để nhập muộn có chứng cứ và phát hành thông báo trễ không làm dịch chuyển giá.

**Nhánh biên tranh suất cuối:** Hai yêu cầu ĐK-05 và ĐK-06 cùng xin suất cuối của một lớp 3 tín chỉ ngày 31/12. Cả hai đã qua kiểm chứng tiên quyết và trùng lịch theo chương trình/khóa; HV-A-2026-v1 chỉ cho một yêu cầu nhận suất theo thứ tự được xác nhận. ĐK-05 được chấp nhận 31/12 nên chốt 2.100.000 đồng; ĐK-06 chỉ vào danh sách chờ, chưa có nghĩa vụ đã chốt. Khi có suất mới ngày 02/01, phải kiểm tra lại điều kiện học vụ; chỉ nếu ĐK-06 được chấp nhận khi đó mới chốt 2.280.000 đồng. Giá tạm tính ngày 31/12 không giữ giá cũ và không cho phép cả hai cùng chiếm suất cuối.

Với nhánh học lại, phải tạo lần đăng ký của kỳ mới và xét diện học lại theo chính sách đúng phạm vi; không sao chép giá của ĐK-01. Nếu kết quả phúc khảo hoặc quyết định công nhận tín chỉ thay đổi điều kiện học vụ, xử lý quyết định học vụ có thẩm quyền trước, rồi xác định nghĩa vụ nào được điều chỉnh theo chính sách tài chính của A. Phúc khảo không tự sinh một lần thi mới; công nhận tín chỉ cũng không tự bằng một lần đăng ký có thu học phí. Khoản phí phúc khảo hoặc công nhận, nếu có, phải có loại khoản thu và biểu phí riêng.

## 8. Xử lý thay đổi sau khi đã chốt

### 8.1. Biểu phí mới áp dụng cho phát sinh tương lai

Đây là trường hợp thông thường trong mô hình chốt theo sự kiện. Bổ sung phiên bản mới, xác định ranh giới hiệu lực và giữ nguyên các lần chốt trước. Không chạy “đồng bộ giá hiện hành” trên toàn bộ khoản phải thu chưa thanh toán.

Người chưa nộp tiền không tự động bị đổi giá. Nếu trường có quy định việc thanh toán đúng hạn là điều kiện được giữ giá, điều kiện ấy phải được quy định rõ trong phiên bản chính sách và được xét bằng sự kiện hạn thanh toán, không phải bằng phỏng đoán của nhân viên.

### 8.2. Sửa sai căn cứ hoặc đơn giá

Nếu ĐK-02 bị chốt nhầm 700.000 đồng/tín chỉ:

- Giá đúng: 2 × 760.000 = 1.520.000 đồng.
- Giá đã ghi: 2 × 700.000 = 1.400.000 đồng.
- Chênh lệch cần xử lý: tăng 120.000 đồng.

Cần lưu khoản gốc và điều chỉnh có lý do “chọn sai phiên bản biểu phí”, liên kết ĐK-02, người phê duyệt và căn cứ đúng. Cách thực hiện chứng từ theo quy trình tài chính của cơ sở; không biến việc cập nhật một trường dữ liệu thành thay thế toàn bộ lịch sử.

Nếu người học đã thanh toán, phần chênh lệch được xử lý như nghĩa vụ hoặc số dư theo quy trình phù hợp, không sửa số tiền đã nộp để làm dữ liệu khớp giả tạo.

### 8.3. Điều chỉnh có hiệu lực cho nghĩa vụ cũ

Một quyết định tăng, giảm hoặc đính chính hồi tố phải nêu rõ:

- Cơ sở và phiên bản chính sách cho phép điều chỉnh.
- Nhóm người học, khoản thu và khoảng phát sinh nằm trong phạm vi.
- Có bao gồm khoản đã thanh toán, đã hoàn, đã miễn giảm hoặc đã khóa sổ không.
- Phương pháp tính chênh lệch và xử lý các khoản giảm liên quan.
- Người có thẩm quyền, thời điểm thực hiện và cách thông báo kết quả.

Không coi việc “thay thế biểu phí” là đủ căn cứ hồi tố. Trước khi thực hiện, cần có danh sách tác động: số nghĩa vụ bị ảnh hưởng, tổng tăng, tổng giảm, trường hợp chưa thể tính và mẫu đối chiếu. Việc thực hiện lại không được ghi trùng điều chỉnh.

### 8.4. Chuyển cơ sở, chuyển chương trình, hủy và học lại

| Tình huống | Điều cần quyết định trước |
|---|---|
| Chuyển cơ sở quản lý sau chốt | Giữ giá cho nghĩa vụ hiện có hay áp dụng quy tắc chuyển tiếp? Chuyển có hiệu lực từ mốc nào? |
| Chuyển chương trình | Các học phần đang học và lần đăng ký tương lai có thuộc phạm vi biểu phí mới không? |
| Hủy đăng ký | Nghĩa vụ được hủy toàn bộ, giữ một phần hay cần hoàn tiền theo mốc hủy? |
| Hủy rồi đăng ký lại | Có tạo nguồn nghĩa vụ mới không? Có được bảo lưu giá cũ theo ngoại lệ được duyệt không? |
| Học lại ở kỳ sau | Có giá riêng cho diện học lại hoặc chính sách bảo lưu theo khóa không? |
| Lớp bị nhà trường hủy | Có chuyển sang lớp thay thế và giữ nghĩa vụ, hay phải kết thúc lần đăng ký cũ rồi xử lý lại? |

Kết thúc đăng ký học vụ và kết thúc nghĩa vụ tài chính là hai kết quả cần phối hợp, không được giả định luôn xảy ra đồng thời. Một lần đăng ký đã hủy có thể vẫn còn phần phí phải chịu theo chính sách; việc hoàn tiền cần xét cả nghĩa vụ sau điều chỉnh và tiền đã thực nộp.

## 9. Ngoại lệ và khả năng giải thích

Ngoại lệ giữ giá hoặc áp dụng mức riêng phải gắn với người có thẩm quyền và phạm vi cụ thể. Không nhập trực tiếp một mức giá tùy ý rồi gắn nhãn “theo biểu phí”.

Một hồ sơ ngoại lệ cần chỉ ra:

- Quy tắc chuẩn lẽ ra được áp dụng.
- Điều gì được phép khác: giá, mốc chọn giá hay phạm vi đối tượng.
- Đối tượng và nguồn nghĩa vụ được hưởng ngoại lệ.
- Thời hạn và giới hạn sử dụng.
- Căn cứ phê duyệt, người thực hiện và liên kết lần chốt.

Khi người học hỏi “Vì sao hai người học cùng lớp nhưng đóng khác nhau?”, câu trả lời cần dựa trên khác biệt được chính sách cho phép, chẳng hạn khóa tuyển sinh hoặc diện học, thay vì chỉ trả lời “hệ thống tính như vậy”. Không cần tiết lộ hồ sơ cá nhân của người học khác để giải thích căn cứ áp dụng cho chính người hỏi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng giá mới nhất cho mọi khoản chưa nộp | Gộp hiệu lực giá với trạng thái thanh toán, làm tăng nghĩa vụ cũ trái CS-A-03 | Sai: ĐK-01 đổi sang 760.000. Đúng: giữ 700.000 đã chốt; chỉ điều chỉnh khi có căn cứ riêng được duyệt |
| Chọn giá theo ngày nhập hoặc ngày lập thông báo | Không lưu sự kiện được chấp nhận, khiến hồ sơ nhập muộn chịu giá sai | Lưu và xác minh cả thời điểm sự kiện, ghi nhận và chứng cứ; ĐK-04 dùng ngày 30/12, không dùng 03/01 |
| Thấy hai dòng giá thì chọn dòng rẻ hơn hoặc dòng nhập sau | Thiếu thứ tự ưu tiên, che giấu xung đột và tạo đối xử tùy ý | Chặn chốt khoản chịu ảnh hưởng, yêu cầu phân giải phạm vi bằng quyết định có thẩm quyền rồi mới chọn |
| Không có dòng giá thì ghi giá 0 | Nhầm thiếu cấu hình với miễn thu, bỏ sót nghĩa vụ | Phân loại thiếu biểu phí; chỉ dùng 0 nếu có dòng giá 0 hoặc căn cứ miễn hợp lệ, lưu căn cứ đó |
| Dùng mã học phần để nhận diện khoản thu duy nhất | Lẫn học phần với lần đăng ký/lần thi, bỏ thu học lại hoặc thu trùng học phí thi lại | Khóa nguồn theo lần đăng ký và loại khoản thu; lệ phí lần thi có nguồn riêng, không nhân lại học phí học phần |
| Sửa đè biểu phí hoặc số tiền đã nộp để chữa sai giá | Mất căn cứ lịch sử và làm lệch đối soát tiền thực nhận | Giữ bản gốc, thêm phiên bản/điều chỉnh có liên kết; ĐK-02 tăng 120.000 nhưng không sửa giao dịch thanh toán |
| Giữ giá tạm tính cho người còn danh sách chờ | Coi yêu cầu đăng ký là chấp nhận chính thức, tạo cam kết sai và có thể thu khi chưa có suất | Ghi rõ tạm tính; chỉ chốt khi chấp nhận hợp lệ sau kiểm tra lại suất, tiên quyết và lịch theo quy chế áp dụng |

## Bài thực hành

### Đề bài

Tiếp tục dùng đầy đủ phạm vi và quy tắc CS-A-03 cùng hai biểu phí của cơ sở A ở mục 7. Tất cả học phần trong bài tập tính học phí lý thuyết, không miễn giảm, và từng tình huống dưới đây độc lập.

1. **Chọn mốc cơ bản.** ĐK-10 có 4 tín chỉ, được chấp nhận ngày 31/12/2026; hạn nộp và ngày lập thông báo thu đều là 10/01/2027. Xuất mã biểu phí, phép tính học phí và mốc thời gian được dùng.
2. **Danh sách chờ qua ranh giới hiệu lực.** ĐK-11 có 3 tín chỉ, mới ở danh sách chờ ngày 31/12/2026, được chấp nhận chính thức ngày 02/01/2027. Con số 2.100.000 đồng hiển thị ngày 31/12 được ghi là tạm tính. Xuất giá đã chốt, số tiền và lời giải thích thay đổi so với tạm tính.
3. **Chống cập nhật tự động.** ĐK-12 có 2 tín chỉ, chấp nhận ngày 29/12/2026. Một biểu phí mới được phê duyệt ngày 04/01/2027 và ghi bắt đầu áp dụng ngày 01/02/2027. Viết kết luận có được tự cập nhật giá cho ĐK-12 chỉ vì chưa thanh toán không, kèm mức tiền được giữ và hai căn cứ kiểm chứng.
4. **Giá xung đột.** ĐK-13 có 3 tín chỉ, chấp nhận ngày 05/01/2027. Có hai dòng biểu phí cùng phạm vi, cùng hiệu lực, một dòng 760.000 đồng và một dòng 800.000 đồng/tín chỉ, không có thứ tự ưu tiên hoặc quyết định thay thế. Xuất quyết định chốt/chặn, lý do và yêu cầu xử lý trước khi tiếp tục.
5. **Thiếu căn cứ lệ phí thi lại.** ĐK-14 đã chốt đúng 2.100.000 đồng cho 3 tín chỉ theo giá 700.000 đồng. Một lần thi lại gắn với ĐK-14 được mở sau đó. Kết luận có xác định được lệ phí không, liệt kê thông tin cần bổ sung và nêu khoản học phí hiện có có tự bị thu lại không.
6. **Thiết kế điều chỉnh.** ĐK-15 có 3 tín chỉ được chấp nhận ngày 06/01/2027 nhưng bị chốt nhầm mức 700.000 đồng/tín chỉ. Tính phần điều chỉnh, lập danh sách căn cứ cần lưu và quy tắc ngăn xử lý lặp làm tăng nghĩa vụ hai lần.

<details>
<summary>Đáp án gợi ý 6 bài thực hành</summary>

1. **BP-A-2026-02; 2.800.000 đồng**, từ 4 × 700.000. Mốc chọn giá là ngày chấp nhận 31/12/2026 theo CS-A-03, không phải hạn nộp hoặc ngày lập thông báo.
2. **BP-A-2027-01; 760.000 đồng/tín chỉ; 2.280.000 đồng**, từ 3 × 760.000. Ngày ở danh sách chờ chưa phải sự kiện chốt; giá ngày 31/12 chỉ tạm tính nên không trở thành cam kết giữ giá.
3. **Không; giữ 1.400.000 đồng**, từ 2 × 700.000 theo BP-A-2026-02. Biểu phí mới chưa đến hiệu lực tại sự kiện 29/12 và CS-A-03 không cho thay nghĩa vụ đã chốt chỉ vì chưa thanh toán; cần cả căn cứ thời gian lẫn quy tắc bảo toàn khoản cũ.
4. **Chặn chốt, chưa chọn mức nào.** Có xung đột căn cứ phải xử lý theo thẩm quyền; không chọn giá cao hơn, thấp hơn hoặc bản nhập sau cho tiện. Lưu hai dòng xung đột và phạm vi tác động, yêu cầu quyết định phân giải/đính chính được phê duyệt, kiểm tra lại còn đúng một căn cứ rồi mới chốt.
5. **Chưa xác định được.** Cần loại lần thi cụ thể, diện chịu lệ phí, cơ sở và phiên bản chính sách, mốc chọn giá, biểu phí cùng đơn vị tính cho lần thi ấy. Không thu lại 2.100.000 đồng học phí chỉ vì phát sinh thi lại, vì nguồn lệ phí lần thi khác nguồn học phí của lần đăng ký.
6. Giá đúng là **2.280.000 đồng**, giá đã ghi **2.100.000 đồng**, cần điều chỉnh tăng **180.000 đồng**. Giữ căn cứ gốc; liên kết ĐK-15, CS-A-03, BP-A-2027-01, cơ sở/chương trình/khóa, lượng 3 tín chỉ, thời điểm chấp nhận, lý do sửa sai và phê duyệt xử lý. Gắn một định danh điều chỉnh duy nhất với nghĩa vụ gốc và quyết định sửa sai; khi xử lý lại cùng quyết định, trả kết quả đã có thay vì cộng thêm 180.000 đồng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ lưu mã biểu phí mà không lưu phiên bản chính sách vẫn chưa giải thích được giá đã chốt?
2. Học phần, lớp học phần và lần đăng ký khác nhau thế nào khi nhận diện nguồn học phí?
3. Khi nào mức 0 là căn cứ thu hợp lệ, và khi nào nó đang che giấu lỗi thiếu giá?
4. Vì sao đã chốt đơn giá chưa đủ để tuyên bố học phí cuối cùng đã cố định?
5. Nếu người học chuyển cơ sở quản lý sau chốt, có được mặc nhiên dùng giá của cơ sở mới cho nghĩa vụ cũ không?
6. Quyết định phúc khảo thay đổi điểm có tự đổi học phí hoặc biến thành lần đăng ký học lại không?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Biểu phí cho biết mức tiền; chính sách quyết định cơ sở, đối tượng, sự kiện và mốc chọn giá. Cùng một bảng giá có thể cho kết quả khác dưới hai chính sách chốt theo kỳ hoặc theo lần đăng ký, nên cần lưu cả hai phiên bản.
2. Học phần là đơn vị trong chương trình; lớp học phần là một lần tổ chức dạy trong kỳ; lần đăng ký gắn một người học với việc học cụ thể. Nguồn học phí cần nhận diện lần đăng ký và loại khoản thu để phân biệt học lại, chuyển lớp và xử lý lặp.
3. Mức 0 hợp lệ khi có giá 0 hoặc quyết định miễn đúng phạm vi được lưu. Không tìm thấy giá là thiếu căn cứ chứ không phải miễn thu; mặc định 0 sẽ giấu lỗi và có thể bỏ sót nghĩa vụ.
4. Số tiền còn phụ thuộc lượng tính phí, cách làm tròn và các khoản điều chỉnh/miễn giảm theo căn cứ riêng. Nếu lượng chưa chốt, phải thể hiện trạng thái tạm tính thay vì cam kết tổng cuối cùng.
5. Không mặc nhiên đổi. Phải xét chính sách chuyển tiếp của cơ sở cùng phạm vi và hiệu lực đối với khoản đang tồn tại; nếu không có căn cứ điều chỉnh thì giữ hồ sơ đã chốt để không đánh đồng việc chuyển quản lý với phát sinh mới.
6. Không tự động. Phúc khảo là quyết định đối với kết quả học vụ, không phải lần đăng ký hoặc lần thi mới; nếu làm thay đổi điều kiện học lại hay quyền lợi tài chính thì phải xử lý quan hệ đó theo chương trình của khóa và phiên bản chính sách có thẩm quyền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng giá có mã phiên bản, đơn vị tính, tiền tệ, phê duyệt và khoảng hiệu lực xác định.
- [ ] Phạm vi cơ sở, chương trình áp dụng cho khóa và diện học được chọn theo đúng phiên bản chính sách.
- [ ] Phân biệt nguồn học phí của lần đăng ký với nguồn lệ phí của lần thi hoặc dịch vụ khác.
- [ ] Kiểm thử ngay trước, đúng tại và ngay sau ranh giới hiệu lực bằng múi giờ của cơ sở.
- [ ] Bản dự thảo, chưa có hiệu lực và dòng giá khác cơ sở không được dùng làm giá dự phòng.
- [ ] Thiếu giá hoặc nhiều giá chưa phân giải đều chặn chốt, không tự chọn 0/cao nhất/thấp nhất.
- [ ] Chốt sau khi chấp nhận học vụ hợp lệ; danh sách chờ và tranh suất cuối không tạo hai suất hay hai nghĩa vụ đã chốt.
- [ ] Lưu phiên bản học phần/chương trình, nguồn lượng tính phí và phân biệt với tín chỉ tích lũy được công nhận.
- [ ] Nhập muộn có chứng cứ; ngày thông báo thu và trạng thái thanh toán không tự dịch mốc giá.
- [ ] Xử lý lặp cùng sự kiện hoặc cùng quyết định điều chỉnh không phát sinh khoản thu trùng.
- [ ] Thay biểu phí, chuyển lớp, học lại và phúc khảo có kết quả được kiểm chứng theo chính sách đúng phạm vi, không sửa đè lịch sử.
- [ ] Hồ sơ điều chỉnh giữ khoản gốc, chênh lệch, lý do, phê duyệt và quan hệ với tiền thực nộp.

## Những điểm cần giữ vững

- Một lần chốt phải gắn với cơ sở và phiên bản chính sách, không chỉ với một con số đơn giá.
- Chọn biểu phí theo phạm vi và mốc nghiệp vụ đã quy định; “mới nhất” không phải tiêu chí đủ.
- Tách giá tạm tính, giá đã chốt, lượng tính phí, miễn giảm và thanh toán.
- Không sửa đè mức đã dùng để làm mất căn cứ lịch sử; điều chỉnh phải có liên kết và lý do.
- Học phần, lớp học phần, kỳ, lần đăng ký và lần thi là các đối tượng khác nhau; xác định đúng nguồn nghĩa vụ trước khi tính tiền.
- Không có giá hoặc có giá xung đột là vấn đề cần giải quyết, không phải quyền tự chọn một mức thu.

## Tài liệu tham khảo

Các văn bản chính thống dưới đây dùng để tra phạm vi, hiệu lực và quy định chuyển tiếp trước khi xây dựng chính sách cho một cơ sở cụ thể; không thay thế quyết định biểu phí và quy chế tài chính đã được cơ sở phê duyệt. Cần kiểm tra bản sửa đổi/thay thế tại thời điểm áp dụng. Các quy tắc CS-A-03, HV-A-2026-v1 và mức tiền trong bài vẫn hoàn toàn giả định.

1. **Chính phủ, Nghị định 238/2025/NĐ-CP về học phí, miễn giảm và giá dịch vụ giáo dục**: [Văn bản chính thức](https://vanban.chinhphu.vn/?classid=1&docid=215169&pageid=27160&typegroupid=4). Tra phạm vi chính sách học phí và khoản miễn giảm trước khi cụ thể hóa biểu phí của cơ sở; không lấy mức tiền giả định của bài làm mức thu theo nghị định.
2. **Quốc hội, Luật Giáo dục đại học 125/2025/QH15**: [Văn bản chính thức](https://vanban.chinhphu.vn/?classid=1&docid=216506&pageid=27160&typegroupid=3). Tra khung pháp lý của cơ sở và hoạt động giáo dục đại học khi xác định căn cứ ban hành quy chế, quyết định biểu phí cho chương trình; không dùng tên luật thay cho phiên bản quy tắc chốt giá của trường.
3. **Chính phủ, Nghị định 271/2026/NĐ-CP về miễn học phí/giáo trình môn Giáo dục quốc phòng và an ninh**: [Văn bản chính thức](https://vanban.chinhphu.vn/?docid=218744&pageid=27160). Tra đúng phạm vi môn học và khoản được miễn để kiểm chứng nhánh giá 0/miễn thu; không mở rộng một chính sách miễn có phạm vi riêng thành miễn học phí toàn kỳ hoặc mọi khoản dịch vụ.
