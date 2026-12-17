# Đợt tuyển sinh và phạm vi ngành được tuyển

> **Trọng tâm bài học:** Mô tả đợt tuyển sinh bằng phạm vi lựa chọn được phép tuyển, phương thức, lịch và nguồn chỉ tiêu có căn cứ. **Nguyên tắc cốt lõi:** Mọi quyết định tiếp nhận hoặc xác nhận phải kiểm chứng đồng thời đúng cơ sở, phiên bản chính sách và giới hạn nguồn; tên ngành hay trạng thái “đang mở” riêng lẻ không đủ để cho phép xử lý.

## Mục tiêu học tập

- Phân biệt kế hoạch, đợt tuyển sinh, phương thức, lựa chọn tuyển sinh và khóa nhập học bằng phạm vi quyết định của từng khái niệm.
- Lập ma trận lựa chọn được tuyển theo ngành, trình độ, hình thức, địa điểm và phương thức của một đợt cụ thể.
- Kiểm chứng quyền tiếp nhận tại mốc biên thời gian, khi một lựa chọn bị đóng hoặc sau khi chính sách được sửa đổi.
- Tính số chỗ còn lại theo cả phân bổ đợt và nguồn chung; xác định kết quả tranh suất cuối mà không đếm trùng người.
- Thiết kế bộ quy tắc và dữ liệu truy vết từ tiếp nhận hồ sơ đến bàn giao người học vào khóa, chương trình áp dụng.

## 1. Phạm vi bài học

Một cơ sở đào tạo có thể tổ chức nhiều đợt tuyển sinh trong một năm, nhưng không phải đợt nào cũng nhận hồ sơ cho mọi ngành mà cơ sở đó đang đào tạo. Bài toán nghiệp vụ là xác định rõ:

- Ai tổ chức đợt tuyển sinh, tuyển cho thời điểm nhập học nào?
- Đợt này nhận hồ sơ vào những ngành, trình độ, hình thức và địa điểm nào?
- Phương thức xét tuyển nào được dùng cho từng lựa chọn?
- Chỉ tiêu lấy từ đâu, dùng chung hay phân bổ riêng?
- Khi nào được nhận hồ sơ, xét tuyển, xác nhận nhập học và đóng đợt?
- Hồ sơ đã nộp chịu tác động ra sao nếu phạm vi hoặc lịch của đợt thay đổi?

Sau bài này, người học cần mô tả được một đợt tuyển sinh mà bộ phận tuyển sinh, phòng đào tạo và hệ thống tiếp nhận hồ sơ có thể hiểu thống nhất. Trọng tâm là nghiệp vụ giáo dục và đào tạo, không trình bày lại kỹ thuật BA cơ bản.

> Các mã trường, ngành, chỉ tiêu, ngày tháng và quy định trong ví dụ là dữ liệu giả định của **Cơ sở đào tạo Minh An**, không phải quy định tuyển sinh hiện hành của một trường thật hoặc quy định pháp luật. Mỗi quyết định nghiệp vụ phải gắn với đúng cơ sở đào tạo, văn bản được phê duyệt và phiên bản chính sách áp dụng.

## 2. Đặt đợt tuyển sinh vào đúng vòng đời đào tạo

Một chuỗi nghiệp vụ điển hình có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Kế hoạch và nguồn chỉ tiêu được phê duyệt"] --> B["Duyệt và công bố phiên bản đợt"]
    B --> C{"Lựa chọn, phương thức và cửa sổ tiếp nhận hợp lệ?"}
    C -->|Không| X["Từ chối tiếp nhận, lưu căn cứ"]
    C -->|Có| D["Tiếp nhận hồ sơ"]
    D --> E["Kiểm tra điều kiện, xét và công bố kết quả đã duyệt"]
    E --> F{"Được xác nhận và còn chỗ theo chính sách?"}
    F -->|Không| Y["Thông báo lý do hoặc xử lý chờ nếu có chính sách"]
    F -->|Có| G["Ghi nhận xác nhận nhập học"]
    G --> H["Hoàn tất nhập học, gắn khóa và chương trình áp dụng"]
    H --> I["Tổ chức lớp học phần và đăng ký theo quy chế đào tạo"]
```

Sơ đồ này không quy định một quy trình duy nhất cho mọi cơ sở. Một trường có thể tách hoặc ghép bước xác nhận nhập học và hoàn tất nhập học. Điều cần giữ là ý nghĩa của từng trạng thái và thời điểm chuyển giao dữ liệu.

### 2.1. Những khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa trong nghiệp vụ | Không đồng nghĩa với |
|---|---|---|
| Kế hoạch tuyển sinh | Phạm vi, nguồn chỉ tiêu và nguyên tắc tuyển cho một giai đoạn đã được duyệt | Một đợt mở cổng nhận hồ sơ |
| Đợt tuyển sinh | Một lần tổ chức tiếp nhận và xử lý hồ sơ theo phạm vi, lịch và chính sách xác định | Năm tuyển sinh hoặc khóa nhập học |
| Phương thức xét tuyển | Cách xác định và đánh giá điều kiện dự tuyển, ví dụ một loại kết quả học tập hoặc kết quả đánh giá được cơ sở chấp nhận | Một đợt tuyển sinh riêng |
| Lựa chọn tuyển sinh | Một đích dự tuyển đủ cụ thể, gồm ngành và các chiều tuyển sinh mà cơ sở phân biệt | Chỉ tên ngành hiển thị |
| Khóa nhập học | Nhóm người học được quản lý theo thời điểm vào học và quy tắc phân khóa của cơ sở | Tất cả người nộp hồ sơ trong một đợt |
| Chương trình áp dụng | Phiên bản chương trình làm căn cứ đào tạo cho người học hoặc khóa thuộc phạm vi được duyệt | Một nhãn quảng bá của ngành |
| Hồ sơ dự tuyển | Thông tin và minh chứng phục vụ xét tuyển vào một hoặc nhiều lựa chọn, theo chính sách của đợt | Hồ sơ sinh viên đã nhập học |

Một đợt có thể phục vụ nhiều ngành. Một ngành có thể được tuyển ở nhiều đợt. Nhiều đợt có thể cùng đưa người học vào một khóa nhập học. Một đợt có thể có nhiều phương thức xét tuyển, nhưng điều đó không tự tạo ra nhiều nguồn chỉ tiêu độc lập.

### 2.2. Tuyển sinh không phải đăng ký học phần

Cần giữ ranh giới với các khái niệm sẽ xuất hiện sau nhập học:

- **Học phần** là đơn vị nội dung đào tạo trong danh mục hoặc chương trình.
- **Lớp học phần** là một lần tổ chức giảng dạy học phần, có kỳ học, lịch và giới hạn chỗ.
- **Kỳ học** là khoảng tổ chức đào tạo; không phải thời gian mở đợt tuyển sinh.
- **Lần đăng ký học phần** ghi nhận một lần người học đăng ký vào lớp học phần. Hồ sơ dự tuyển không phải lần đăng ký này.
- **Lần thi** ghi nhận một lần đánh giá theo quy định của học phần và cơ sở. Một lần thi đầu vào, nếu có, cần được định danh trong nghiệp vụ tuyển sinh, không tự động trở thành lần thi của học phần.

Trúng tuyển ngành Công nghệ thông tin không có nghĩa người học đã có chỗ trong mọi lớp học phần của ngành. Sau nhập học, việc kiểm tra tiên quyết, trùng lịch, học lại hoặc công nhận tín chỉ còn phải căn cứ chương trình và quy chế áp dụng cho đúng người học.

## 3. Xác định đầy đủ một đợt tuyển sinh

### 3.1. Bộ thông tin cần có

Một bản mô tả đợt tối thiểu cần trả lời được các nhóm thông tin sau:

| Nhóm | Nội dung cần xác định | Ý nghĩa kiểm soát |
|---|---|---|
| Định danh | Mã đợt, tên hiển thị, cơ sở tổ chức | Tránh nhầm đợt cùng tên giữa hai đơn vị |
| Mục tiêu đầu vào | Năm tuyển, kỳ hoặc thời điểm nhập học, khóa dự kiến | Chuyển giao đúng sang quản lý đào tạo |
| Căn cứ | Kế hoạch được duyệt, quyết định phê duyệt, phiên bản chính sách | Giải thích tại sao đợt được phép hoạt động |
| Phạm vi | Các lựa chọn tuyển sinh và trạng thái của từng lựa chọn | Không nhận hồ sơ chỉ vì ngành có trong danh mục |
| Lịch | Mốc nhận hồ sơ, bổ sung, xét tuyển, xác nhận và nhập học | Tránh dùng một hạn chung cho mọi bước |
| Chỉ tiêu | Nguồn chỉ tiêu, mức phân bổ, cách dùng chung và cách ghi nhận đã dùng | Tránh cộng trùng giữa đợt hoặc phương thức |
| Trách nhiệm | Đơn vị cấu hình, phê duyệt, xét tuyển, hỗ trợ và xử lý ngoại lệ | Không để người nhập dữ liệu tự hợp thức hóa thay đổi |
| Công bố | Phiên bản thông báo, thời điểm hiệu lực, nơi công bố | Đối chiếu được nội dung thí sinh đã nhìn thấy |

Tên như “Đợt bổ sung” không đủ làm định danh. Cùng một cơ sở có thể có đợt bổ sung cho nhiều năm, trình độ hoặc thời điểm nhập học khác nhau.

### 3.2. Lịch là nhiều cửa sổ nghiệp vụ

Không nên chỉ lưu một cặp “ngày bắt đầu, ngày kết thúc” rồi dùng cho mọi thao tác.

Ví dụ một đợt có:

1. Cửa sổ tiếp nhận hồ sơ mới.
2. Cửa sổ sửa thông tin hoặc bổ sung minh chứng.
3. Thời gian kiểm tra và chốt tập hồ sơ xét tuyển.
4. Thời gian xét tuyển, duyệt và công bố kết quả.
5. Cửa sổ xác nhận nhập học.
6. Hạn hoàn tất thủ tục nhập học.

Cơ sở phải quy định rõ mốc nào được tính theo thời điểm hệ thống nhận thành công, mốc nào theo thời điểm nộp minh chứng, và mốc nào do cán bộ xác nhận. “Thí sinh bấm gửi trước hạn” có thể khác với “hệ thống đã tiếp nhận hồ sơ trước hạn”.

Khi mô tả thời gian cần có múi giờ, độ chính xác và quy tắc biên. Ví dụ trong ca học tập, cửa sổ nhận hồ sơ là **[08:00 ngày 03/05/2027, 17:00 ngày 31/05/2027)** theo UTC+07:00: nhận từ đúng mốc mở, không nhận tại đúng mốc đóng. Đây là quy ước của ca, không phải quy tắc mặc định của mọi hệ thống.

### 3.3. Trạng thái của đợt không thay thế lịch

Một vòng đời tham khảo:

```text
Nháp → Chờ duyệt → Đã duyệt → Đã công bố → Đang nhận hồ sơ
                                                   ↓
                                            Đã đóng tiếp nhận
                                                   ↓
                                              Đang xét tuyển
                                                   ↓
                                            Đã công bố kết quả
                                                   ↓
                                               Hoàn tất đợt
```

Cơ sở có thể bổ sung tạm dừng hoặc hủy, nhưng phải định nghĩa hậu quả. “Tạm dừng tiếp nhận” không mặc nhiên hủy các hồ sơ đã nhận, còn “hủy đợt” cần xử lý cả hồ sơ, kết quả, khoản thu và thông báo liên quan theo chính sách riêng.

Tại một thời điểm, hệ thống chỉ nhận hồ sơ mới khi đồng thời thỏa mãn các điều kiện như:

- Đợt đã được phê duyệt, công bố và đang cho phép tiếp nhận.
- Thời điểm gửi nằm trong cửa sổ nhận hồ sơ của đúng phiên bản lịch.
- Lựa chọn tuyển sinh cụ thể đang mở.
- Phương thức thí sinh chọn được phép áp dụng cho lựa chọn đó.
- Không có lệnh tạm dừng hoặc điều kiện chặn tương ứng.

Một đợt đang mở không có nghĩa mọi ngành trong đợt đều còn mở.

## 4. Xác định “phạm vi ngành được tuyển”

### 4.1. Danh mục ngành không phải danh sách được phép nhận hồ sơ

Cần phân biệt ít nhất ba lớp:

1. **Danh mục đào tạo:** các ngành hoặc chương trình được cơ sở quản lý trong hệ thống.
2. **Phạm vi tuyển đã được phê duyệt:** những lựa chọn mà kế hoạch và căn cứ áp dụng cho phép tuyển.
3. **Phạm vi đang tiếp nhận của đợt:** những lựa chọn được công bố và còn mở tại thời điểm xử lý.

Một ngành có mặt trong danh mục không chứng minh ngành đó được phép tuyển trong năm này. Một ngành được phép tuyển trong kế hoạch cũng chưa chứng minh ngành đó được mở ở đợt hiện tại.

Nếu có căn cứ bên ngoài hoặc yêu cầu pháp lý liên quan, người phân tích phải lấy văn bản thực tế và đơn vị có thẩm quyền xác nhận. Không tự suy ra quyền tuyển sinh chỉ từ dữ liệu phần mềm.

### 4.2. Tên ngành chưa đủ để xác định đích dự tuyển

Tùy mô hình của cơ sở, một lựa chọn tuyển sinh có thể được xác định bởi tổ hợp:

```text
Cơ sở đào tạo
+ ngành hoặc chương trình tuyển sinh
+ trình độ
+ hình thức đào tạo
+ địa điểm đào tạo
+ ngôn ngữ / biến thể chương trình nếu có phân biệt
+ thời điểm nhập học
```

Không bắt buộc mọi cơ sở dùng đúng các chiều này. Cần xác định chiều nào làm thay đổi quyền dự tuyển, chỉ tiêu, học phí, nơi học hoặc chương trình được nhận.

Ví dụ hai dòng đều hiển thị “Công nghệ thông tin” nhưng một dòng tuyển bậc đại học chính quy tại cơ sở Bắc, dòng kia tuyển chương trình có yêu cầu đầu vào riêng tại cơ sở Nam. Không thể coi là một lựa chọn chỉ vì tên giống nhau.

Nếu cơ sở tuyển theo nhóm ngành rồi phân ngành sau, phải mô hình hóa đúng **nhóm ngành tuyển sinh** và chính sách phân ngành. Không hứa chắc một ngành thành viên ngay lúc nhận hồ sơ vào nhóm.

### 4.3. Ma trận phạm vi cần rõ đến từng phương thức

Một bảng phạm vi có thể gồm:

| Lựa chọn | Trình độ / hình thức / địa điểm | Thời điểm nhập học | Phương thức được dùng | Nguồn chỉ tiêu | Trạng thái |
|---|---|---|---|---|---|
| MA-IT-B | Đại học / chính quy / cơ sở Bắc | 09/2027 | PT-A, PT-B | Q-IT-2027 | Đang nhận |
| MA-ACC-B | Đại học / chính quy / cơ sở Bắc | 09/2027 | PT-A | Q-ACC-2027 | Đang nhận |
| MA-IT-N | Đại học / chính quy / cơ sở Nam | 09/2027 | Không có trong đợt | Không phân bổ cho đợt | Không mở |

Đây là ví dụ giả định. PT-A và PT-B chỉ là mã phương thức trong ca; điều kiện cụ thể phải được định nghĩa trong chính sách đính kèm.

Bảng này giúp phát hiện hai lỗi khác nhau:

- Chọn đúng ngành nhưng sai địa điểm hoặc hình thức.
- Chọn đúng lựa chọn nhưng dùng phương thức không được áp dụng.

Không nên để giao diện cho chọn mọi tổ hợp rồi chờ cán bộ loại thủ công ở cuối đợt.

### 4.4. Chương trình áp dụng cần được nối đúng, không đoán từ tên ngành

Phạm vi tuyển sinh cần có đường dẫn nghiệp vụ đến chương trình dự kiến áp dụng sau nhập học:

```text
Lựa chọn tuyển sinh → Khóa / nhóm người học nhập học
                    → Phiên bản chương trình áp dụng theo quyết định
```

Cần ghi rõ việc ánh xạ đã được phê duyệt hay mới là dự kiến, ai chịu trách nhiệm hoàn tất trước khi bàn giao sang đào tạo.

Ví dụ “MA-IT-B, nhập học 09/2027” dự kiến thuộc khóa K27 và áp dụng chương trình “IT-K27 phiên bản 1”. Sau nhập học, không được tự thay bằng chương trình đang mới nhất của ngành khi kiểm tra tiên quyết, điều kiện học lại, công nhận tín chỉ hoặc tốt nghiệp. Việc đổi chương trình phải có quyết định và phạm vi chuyển đổi riêng.

Được tuyển vào ngành cũng không đồng nghĩa các học phần từng học sẽ tự động được công nhận. Công nhận tín chỉ là một quyết định khác, dựa trên hồ sơ và chính sách của cơ sở.

## 5. Chỉ tiêu: cần biết nguồn, phạm vi và sự kiện làm tiêu hao

### 5.1. Các con số thường bị trộn lẫn

| Đại lượng | Câu hỏi mà nó trả lời |
|---|---|
| Nguồn chỉ tiêu được phê duyệt | Kế hoạch cho phép tuyển bao nhiêu trong phạm vi nào? |
| Phân bổ cho đợt | Đợt này được dùng tối đa bao nhiêu từ nguồn đó? |
| Phân bổ theo phương thức | Có chia phần riêng cho từng phương thức không? |
| Số hồ sơ đã nộp | Có bao nhiêu hồ sơ được tiếp nhận? |
| Số người đủ điều kiện xét | Bao nhiêu người vượt qua kiểm tra điều kiện của đợt? |
| Số quyết định / thông báo trúng tuyển | Bao nhiêu kết quả trúng tuyển đã được phê duyệt, theo cách đếm của cơ sở? |
| Số đã xác nhận nhập học | Bao nhiêu người hoàn tất bước xác nhận được cơ sở quy định? |
| Số hoàn tất nhập học | Bao nhiêu người hoàn thành các thủ tục để chuyển sang quản lý người học? |

Không dùng số hồ sơ để suy ra số chỗ đã sử dụng. Cũng không suy ra số người nhập học bằng cách đếm số thông báo được phát hành.

Chính sách phải chỉ rõ **đếm người hay hồ sơ**, **đếm tại sự kiện nào**, **có giữ chỗ tạm thời không**, và **khi nào hoàn trả chỗ**. Một thí sinh có thể xuất hiện trong nhiều hồ sơ hoặc phương thức, nên tổng các dòng thống kê không mặc nhiên bằng số người duy nhất.

### 5.2. Quan hệ giữa đợt và nguồn chỉ tiêu

Có hai cách tổ chức thường gặp trong mô hình nghiệp vụ:

- **Phân bổ riêng:** mỗi đợt có phần được giao; muốn chuyển phần chưa dùng phải có thẩm quyền và quyết định điều chỉnh.
- **Dùng chung nguồn:** nhiều đợt cùng tiêu thụ một nguồn; không được coi phần còn lại tại mỗi màn hình là phần riêng của từng đợt.

Nếu chia theo phương thức, cần biết đó là phân bổ cứng, mức dự kiến hay tỷ trọng để xét. Một con số trên thông báo không đủ để kết luận phương thức được tự động mượn chỉ tiêu của nhau.

Trong phạm vi mô hình dùng chung của ca học tập:

```text
Đã sử dụng nguồn + Giữ chỗ còn hiệu lực ≤ Giới hạn nguồn được duyệt
Đã sử dụng của đợt + Giữ chỗ còn hiệu lực của đợt ≤ Phân bổ đợt
```

Hai bất biến này chỉ có nghĩa khi đã định nghĩa sự kiện “đã sử dụng” và “giữ chỗ”. Không được lấy nguyên công thức để áp vào trường có cách ghi nhận chỉ tiêu khác.

### 5.3. Tranh suất cuối giữa hai đợt

Giả sử hai đợt cùng dùng nguồn còn một chỗ và có hai yêu cầu xác nhận đến gần như đồng thời. Nếu mỗi đợt tự đọc “còn 1” rồi đều chấp nhận, nguồn chỉ tiêu bị vượt.

Kết quả nghiệp vụ cần bảo đảm:

1. Chỉ một yêu cầu được ghi nhận thành công cho chỗ cuối.
2. Yêu cầu còn lại nhận kết quả rõ ràng theo chính sách, không hiển thị thành công giả.
3. Gửi lại cùng một yêu cầu do mất kết nối không được tính thêm một chỗ.
4. Quyết định ưu tiên và kết quả được lưu để giải thích khi có khiếu nại.
5. Nếu có giữ chỗ, phải xác định thời hạn, điều kiện hết hiệu lực và cách giải phóng.

Đây là yêu cầu về tính nhất quán nghiệp vụ, không phải chỉ là vấn đề tốc độ của cổng tuyển sinh.

Danh sách chờ, nếu cơ sở có, cũng phải có chính sách riêng: điều kiện vào danh sách, thứ tự, thời hạn phản hồi và quyền chấp nhận. Không tự chuyển một hồ sơ sang “trúng tuyển” chỉ vì có người rút.

## 6. Chính sách và phiên bản có hiệu lực

### 6.1. Mỗi quyết định cần một bộ căn cứ xác định

Một hồ sơ nên truy lại được ít nhất:

- Đợt tuyển sinh và phiên bản đợt đã áp dụng.
- Lựa chọn và phương thức dự tuyển.
- Phiên bản chính sách điều kiện đầu vào.
- Phiên bản lịch và thông báo đã công bố liên quan.
- Nguồn chỉ tiêu và quyết định phân bổ.
- Thời điểm nộp, thời điểm hợp lệ hóa, thời điểm xét và thời điểm xác nhận.
- Quyết định điều chỉnh hoặc ngoại lệ, nếu có.

Không chỉ lưu một ô “quy chế hiện tại”. Chính sách hiện tại có thể không phải chính sách đã dùng để xét hồ sơ trước đó.

### 6.2. Thay đổi sau công bố không chỉ là sửa một trường dữ liệu

| Thay đổi | Câu hỏi cần giải quyết trước khi có hiệu lực |
|---|---|
| Gia hạn nhận hồ sơ | Gia hạn cho mọi lựa chọn hay một phần? Hồ sơ bị từ chối vì quá hạn trước đó có được nộp lại? |
| Thêm ngành vào đợt | Có căn cứ cho phép tuyển, phân bổ chỉ tiêu và ngày hiệu lực chưa? |
| Dừng nhận một lựa chọn | Hồ sơ đã nộp vẫn được xét hay phải xử lý theo quyết định riêng? |
| Thêm phương thức | Điều kiện, cách đếm chỉ tiêu và tương tác với hồ sơ cũ ra sao? |
| Điều chỉnh điều kiện dự tuyển | Áp dụng cho hồ sơ mới, hồ sơ cũ hay cả hai? Căn cứ chuyển tiếp là gì? |
| Điều chuyển chỉ tiêu | Ai phê duyệt? Có ảnh hưởng các chỗ đang giữ và người đã xác nhận không? |
| Đổi địa điểm học | Thí sinh được thông tin, chấp thuận hoặc xử lý quyền lợi như thế nào? |

Cách quản lý an toàn là phát hành bản sửa đổi có phạm vi, thời điểm hiệu lực và quyết định xử lý hồ sơ chuyển tiếp. Không sửa đè khiến hệ thống không còn biết thí sinh đã nộp theo nội dung nào.

Không mặc định rằng “nộp theo phiên bản cũ thì luôn xét theo phiên bản cũ”, cũng không mặc định “phiên bản mới tự áp dụng hồi tố”. Đây phải là quy tắc được phê duyệt của cơ sở trong từng tình huống.

### 6.3. Giới hạn quyền thay đổi

Có thể phân trách nhiệm theo nghiệp vụ:

- Bộ phận tuyển sinh lập phạm vi và lịch.
- Đơn vị đào tạo xác nhận đích nhập học và chương trình dự kiến.
- Đơn vị có thẩm quyền xác nhận căn cứ, phân bổ và điều chỉnh.
- Người được phân quyền công bố phiên bản đã duyệt.
- Cán bộ xử lý hồ sơ thực hiện theo phiên bản hiệu lực, không tự mở ngành ngoài phạm vi.

Quyền sửa cấu hình kỹ thuật không thay thế quyền phê duyệt nghiệp vụ. Trường hợp ngoại lệ phải có người quyết định, căn cứ, lý do và phạm vi ảnh hưởng.

## 7. Sản phẩm mẫu: hai đợt, một nguồn chỉ tiêu

### 7.1. Dữ kiện được dùng trong ca

Cơ sở đào tạo Minh An ban hành bộ dữ liệu học tập sau:

| Căn cứ giả định | Nội dung |
|---|---|
| KH-2027 v1 | Kế hoạch nhập học tháng 09/2027 |
| TS-MA-2027 v1 | Chính sách tuyển sinh áp dụng cho hai đợt dưới đây |
| Q-IT-2027 | Nguồn 100 chỗ cho MA-IT-B, đại học chính quy tại cơ sở Bắc |
| CT-IT-K27 v1 | Chương trình dự kiến áp dụng cho khóa K27 của lựa chọn MA-IT-B |
| D1-2027 v1 | Phân bổ tối đa 80 chỗ từ Q-IT-2027 |
| D2-2027 v1 | Phân bổ tối đa 30 chỗ từ cùng Q-IT-2027 |

Việc tổng phân bổ 80 + 30 lớn hơn 100 là **cấu hình có chủ đích của riêng ca này**: TS-MA-2027 v1 cho phép hai đợt dùng chung nguồn và bắt buộc kiểm tra đồng thời giới hạn đợt lẫn nguồn. Đây không phải phép cộng tạo thêm 10 chỗ. Nếu chính sách trường yêu cầu tổng phân bổ không vượt nguồn thì cấu hình như vậy phải bị chặn ngay lúc duyệt.

Lịch nhận hồ sơ:

| Đợt | Cửa sổ nhận hồ sơ mới, UTC+07:00 | Phạm vi phương thức |
|---|---|---|
| D1-2027 | [03/05/2027 08:00, 31/05/2027 17:00) | PT-A, PT-B cho MA-IT-B |
| D2-2027 | [20/05/2027 08:00, 15/06/2027 17:00) | Chỉ PT-A cho MA-IT-B |

Để có thể tự giải bài, ca còn quy định:

- D2 đang mở tại thời điểm các tình huống D2 bên dưới xảy ra, trừ tình huống đúng mốc đóng.
- Các ứng viên được nêu đã đạt điều kiện đầu vào của phương thức và có hồ sơ hợp lệ; không cần tính điểm xét tuyển.
- MA-IT-N tại cơ sở Nam có trong danh mục nhưng không được mở trong cả D1 và D2.
- Các đợt không có cơ chế giữ chỗ tạm thời.
- Một chỗ được tính là đã sử dụng khi **xác nhận nhập học được ghi nhận thành công**.
- Một người chỉ được có một xác nhận còn hiệu lực trong Q-IT-2027, dù đã dự tuyển nhiều phương thức.
- Cả hai đợt chỉ được chấp nhận xác nhận khi chưa vượt giới hạn đợt và nguồn chung.
- Nếu hai yêu cầu tranh chỗ cuối, hệ thống xét theo thứ tự tiếp nhận được ghi nhận tại điểm xử lý chung của nguồn, không theo giờ trên thiết bị thí sinh.
- Hết chỗ thì từ chối yêu cầu xác nhận với lý do cụ thể; ca này không có danh sách chờ.
- Một xác nhận chỉ hoàn trả chỗ khi có quyết định rút được phê duyệt. Bấm gửi đề nghị rút chưa làm tăng số chỗ còn lại.

Quy tắc “xác nhận thành công mới dùng chỗ” chỉ dùng để học cách phân biệt các mốc trong ca. Không suy ra rằng mọi trường đều cho phép phát hành kết quả trúng tuyển mà không kiểm soát số lượng trước đó; khâu xét và phê duyệt kết quả phải có chính sách riêng.

### 7.2. Bộ quy tắc vận hành đầu-cuối

Đầu ra bàn giao cho bộ phận tuyển sinh và đội xây dựng cổng là đặc tả sau. Các dòng kiểm soát phải được áp dụng cùng nhau, không chọn một dòng thuận lợi để bỏ qua các dòng còn lại.

| Mã | Điều kiện / sự kiện | Kết quả bắt buộc và dữ liệu chứng minh |
|---|---|---|
| TS-01 | Hồ sơ mới gửi vào một đợt | Chỉ tiếp nhận nếu phiên bản đợt đã công bố, đang nhận, nằm trong cửa sổ nhận mới và không bị tạm dừng; lưu thời điểm hệ thống tiếp nhận và bản lịch |
| TS-02 | Kiểm tra đích dự tuyển | D1 cho MA-IT-B với PT-A hoặc PT-B; D2 chỉ cho MA-IT-B với PT-A; từ chối MA-IT-N trong cả hai đợt, không tự đổi địa điểm hoặc phương thức |
| TS-03 | Hồ sơ đã tiếp nhận | Kiểm tra điều kiện theo TS-MA-2027 v1 và phương thức; chỉ công bố kết quả sau phê duyệt, lưu quyết định và kết quả. Tiếp nhận không tự sinh trạng thái trúng tuyển |
| TS-04 | Người có kết quả được phép xác nhận gửi yêu cầu trong hạn xác nhận | Kiểm tra người chưa có xác nhận hiệu lực trong Q-IT-2027, mức dùng đợt nhỏ hơn 80 hoặc 30 tương ứng, mức dùng nguồn nhỏ hơn 100; chỉ ghi thành công khi tất cả cùng đạt tại điểm xử lý chung |
| TS-05 | Gửi lại yêu cầu xác nhận đã thành công | Trả kết quả gốc gắn định danh yêu cầu, không tăng số dùng; yêu cầu mới của người đã xác nhận phải bị chặn theo TS-04 |
| TS-06 | Nhận đề nghị rút | Ghi nhận đề nghị nhưng giữ nguyên chỗ đã dùng; chỉ khi quyết định rút được phê duyệt mới hết hiệu lực xác nhận và hoàn trả một chỗ cho đúng đợt, đúng nguồn |
| TS-07 | Hoàn tất thủ tục nhập học | Bàn giao định danh người học, hồ sơ gốc, kết quả, xác nhận, MA-IT-B, K27 và chương trình được quyết định áp dụng; thiếu căn cứ gắn chương trình thì chuyển xử lý thiếu dữ liệu, không chọn bản mới nhất |

**Một lượt vận hành mẫu, độc lập với các bài thực hành:** D2 v1 đang nhận hồ sơ ngày 25/05/2027; D1 dùng 60 và D2 dùng 20 chỗ. Người P101 chưa xác nhận ở nguồn chung, nộp H101 vào MA-IT-B bằng PT-A lúc 10:00 UTC+07:00, đạt điều kiện đầu vào. Dữ kiện bổ sung chỉ cho lượt mẫu: lịch D2 v1 cho phép xác nhận trong **[26/05/2027 08:00, 28/05/2027 17:00)**; kết quả của H101 đã được duyệt ngày 26/05 trước khi P101 xác nhận; các thủ tục nhập học và quyết định gắn chương trình được hoàn tất ngày 29/05. Không có yêu cầu khác làm đổi số dùng trong lượt mẫu.

| Bước | Kết quả của lượt mẫu | Số dùng sau bước: D1 / D2 / nguồn |
|---|---|---|
| Tiếp nhận H101 ngày 25/05 | Phạm vi, phương thức và giờ nhận đạt TS-01, TS-02; ghi hồ sơ đã nhận, chưa xác nhận | 60 / 20 / 80 |
| Xét và duyệt ngày 26/05 | Ghi quyết định kết quả cho P101 theo TS-MA-2027 v1; chưa chuyển thành người học đang học | 60 / 20 / 80 |
| Xác nhận lúc 10:00 ngày 26/05 | Trong hạn; người chưa có xác nhận; D2 còn 10 và nguồn còn 20 nên tạo XN101 thành công | 60 / 21 / 81 |
| Mất phản hồi rồi gửi lại đúng yêu cầu | Trả lại XN101, không tạo XN102 và không tiêu hao thêm chỗ | 60 / 21 / 81 |
| Bàn giao ngày 29/05 | Tạo liên kết người học với H101, quyết định kết quả, XN101, K27 và CT-IT-K27 v1 đã được quyết định áp dụng | 60 / 21 / 81 |

**Nhánh ngoại lệ:** Nếu cùng thời điểm ban đầu người P102 nộp H102 vào D2 bằng PT-B, hồ sơ bị từ chối tiếp nhận theo TS-02 dù ngành và cửa sổ thời gian đều đúng. Lưu tổ hợp yêu cầu, D2 v1 và lý do “phương thức không mở”; không âm thầm chuyển sang PT-A, không tăng số dùng. Nếu P101 đã xác nhận nhưng mới gửi đề nghị rút, TS-06 giữ số dùng ở 81 cho đến quyết định được phê duyệt.

### 7.3. Vì sao chọn thiết kế này?

1. **Ma trận theo đợt thay cho danh mục ngành:** MA-IT-N và PT-B trong D2 bị chặn ngay khi nhận, tránh để người dự tuyển theo một tổ hợp không được công bố.
2. **Hai giới hạn và một điểm quyết định chung:** Phân bổ 80/30 không biến nguồn 100 thành 110. Kiểm tra và ghi kết quả nhất quán ở cả đợt lẫn nguồn là điều kiện nghiệm thu khi tranh suất cuối.
3. **Tách hồ sơ, kết quả và xác nhận:** Số dùng của ca chỉ tăng ở xác nhận, nên có thể giải thích tại sao tiếp nhận H101 chưa làm giảm chỗ. Gửi lại được nhận biết bằng định danh yêu cầu và người trong phạm vi nguồn.
4. **Giữ phiên bản và liên kết bàn giao:** Khóa K27 nối với CT-IT-K27 v1 bằng quyết định, không suy từ tên ngành; nhờ đó các kiểm tra học vụ sau nhập học có đúng căn cứ mà không trộn với điều kiện tuyển sinh.

## 8. Dữ liệu cần lưu để đối chiếu và bàn giao

### 8.1. Quan hệ nghiệp vụ cốt lõi

```text
Cơ sở đào tạo
 ├─ Kế hoạch tuyển sinh / phiên bản
 │   ├─ Nguồn chỉ tiêu
 │   └─ Đợt tuyển sinh / phiên bản
 │       └─ Lựa chọn được mở trong đợt
 │           ├─ Phương thức được phép
 │           ├─ Phân bổ và nguồn chỉ tiêu
 │           ├─ Lịch và trạng thái phạm vi
 │           └─ Hồ sơ / nguyện vọng dự tuyển
 └─ Khóa nhập học
     └─ Chương trình áp dụng theo quyết định
```

Trong sơ đồ, “hồ sơ / nguyện vọng” cần tách thành thực thể riêng nếu một hồ sơ chứa nhiều lựa chọn hoặc thứ tự nguyện vọng. Không dùng một trường “ngành dự tuyển” trên hồ sơ để mô tả một chính sách có nhiều lựa chọn có thứ tự.

### 8.2. Bộ dữ liệu bàn giao sau tuyển sinh

Dữ liệu chuyển sang quản lý đào tạo cần gồm:

- Định danh người học và liên kết về hồ sơ tuyển sinh gốc.
- Kết quả được phê duyệt, lựa chọn trúng tuyển và trạng thái nhập học thực tế.
- Ngành, trình độ, hình thức, địa điểm và thời điểm nhập học đã xác nhận.
- Khóa hoặc quy tắc phân khóa, phiên bản chương trình đã được quyết định áp dụng.
- Những điều kiện còn phải hoàn tất, người chịu trách nhiệm và hạn xử lý.
- Các quyết định ngoại lệ hoặc chuyển tiếp thực sự liên quan.

Không biến tất cả hồ sơ được tiếp nhận thành sinh viên đang học. Cũng không xóa dấu vết đợt tuyển sinh sau khi đã cấp mã người học.

Bộ phận tuyển sinh có thể thu nhiều minh chứng, nhưng chỉ bàn giao dữ liệu cần cho mục đích đào tạo và người được phân quyền. Việc lưu, truy cập và thời hạn giữ hồ sơ phải theo chính sách dữ liệu của cơ sở và yêu cầu pháp lý áp dụng đã được xác minh.

## 9. Các tình huống cần kiểm chứng trước khi mở cổng

| Tình huống | Kết quả nghiệp vụ cần xác định |
|---|---|
| Đợt đã mở nhưng một lựa chọn chưa công bố | Không nhận hồ sơ vào lựa chọn chưa công bố |
| Ngành có trong danh mục nhưng không thuộc đợt | Không cho dự tuyển chỉ dựa vào danh mục |
| Đúng ngành, sai trình độ hoặc địa điểm | Phát hiện sai phạm vi; không âm thầm chuyển sang lựa chọn khác |
| Phương thức được mở ở đợt trước nhưng không mở ở đợt này | Áp dụng ma trận của đúng đợt |
| Hai đợt cùng truy cập một nguồn còn một chỗ | Không vượt nguồn; lưu được thứ tự và kết quả xử lý |
| Một người gửi lại yêu cầu đã thành công | Trả kết quả gốc hoặc xử lý theo quy tắc lặp, không tiêu hao thêm chỗ |
| Hết phân bổ đợt nhưng nguồn chung còn chỗ | Chỉ tiếp tục sau điều chỉnh được phê duyệt nếu chính sách yêu cầu |
| Đúng thời điểm đóng tiếp nhận | Xử lý theo quy tắc biên đã công bố, nhất quán ở mọi kênh |
| Tạm dừng một ngành trong đợt | Xác định riêng hồ sơ mới, hồ sơ đã nhận và kết quả đã duyệt |
| Gia hạn hoặc thêm lựa chọn sau công bố | Lưu bản sửa đổi và cách xử lý chuyển tiếp |
| Người đã xác nhận xin rút | Không tự hoàn trả chỗ trước sự kiện mà chính sách quy định |
| Nhập học hoàn tất nhưng ánh xạ chương trình còn trống | Chặn hoặc đưa vào luồng xử lý thiếu thông tin được phê duyệt; không tự chọn bản mới nhất |

Đối với điều kiện đầu vào thực tế, bộ kiểm chứng phải dùng tài liệu và chính sách của đúng cơ sở. Không lấy điều kiện tiên quyết của một học phần làm điều kiện dự tuyển ngành nếu cơ sở không quy định như vậy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ có “năm 2027”, không có mã đợt | Gộp đợt chính và bổ sung nên không phân biệt lịch, phương thức, nguồn hoặc bản thông báo | Sai: gắn hồ sơ với năm. Đúng: gắn với D1-2027 v1 hoặc D2-2027 v1, cùng kế hoạch KH-2027 v1 |
| Dùng tên “Công nghệ thông tin” làm khóa duy nhất | Bỏ chiều địa điểm, hình thức nên báo cáo đúng tên mà sai đối tượng | Sai: chọn mọi dòng cùng tên. Đúng: nhận MA-IT-B trong D2; MA-IT-N không mở phải bị chặn |
| Mỗi phương thức sao chép toàn bộ chỉ tiêu | Nhầm chỉ tiêu tham chiếu với phần phân bổ độc lập, làm tăng giả khả năng tuyển | Sai: PT-A có 100 và PT-B có thêm 100. Đúng: cả hai tham chiếu Q-IT-2027 có giới hạn 100 nếu không có quyết định chia nguồn khác |
| Đóng tiếp nhận là khóa mọi thao tác | Dùng một cửa sổ chung khiến thí sinh không bổ sung hoặc xác nhận được trong hạn riêng | Sai: hết hạn nộp thì khóa cả xác nhận. Đúng: kiểm tra riêng cửa sổ của đúng hành động và phiên bản lịch |
| Sửa đè thông báo đã công bố | Không có lịch sử nên không chứng minh được hồ sơ đã được nhận theo căn cứ nào | Sai: đổi ngày trên D2 v1 và xóa lịch cũ. Đúng: phát hành bản sửa đổi, lưu thời điểm hiệu lực, người duyệt và quy tắc chuyển tiếp |
| Tự cho đăng ký học phần ngay khi trúng tuyển | Nhảy qua nhập học, khóa và chương trình; người học có thể bị kiểm tra học vụ sai căn cứ | Sai: kết quả trúng tuyển tự tạo lần đăng ký. Đúng: hoàn tất điều kiện nhập học, xác định người học, khóa, chương trình rồi áp dụng quy chế đăng ký riêng |

## Bài thực hành

Dùng dữ kiện Minh An ở mục 7.1. **Bảy bài độc lập**, không cộng dồn số dùng; các yêu cầu xác nhận ở bài 4–7 đều đang trong hạn, có kết quả được phép xác nhận, hồ sơ hợp lệ và không bị tạm dừng. Không thêm chính sách giữ chỗ hoặc danh sách chờ.

1. **Kiểm tra phương thức:** Ngày 25/05, ứng viên chọn MA-IT-B trong D2 bằng PT-B. Xuất một dòng quyết định gồm được/không được tiếp nhận, tổ hợp bị kiểm tra và căn cứ phương thức.
2. **Kiểm tra địa điểm:** Ngày 25/05, ứng viên chọn MA-IT-N trong D2 bằng PT-A. Xuất quyết định và giải thích vì sao cùng tên ngành không làm lựa chọn hợp lệ.
3. **Kiểm tra mốc đóng:** Hồ sơ D2 được hệ thống nhận đúng 17:00 ngày 15/06/2027 theo UTC+07:00, không có gia hạn. Xác định trong/ngoài cửa sổ nhận mới và viết quy tắc cận dùng để giải thích.
4. **Xử lý đề nghị rút:** D1 dùng 60, D2 dùng 20; một người đã xác nhận trong D2 gửi đề nghị rút chưa được phê duyệt. Tính số dùng và số còn của D2, nguồn; xác định sự kiện nào mới làm thay đổi chúng.
5. **Đối chiếu hai giới hạn:** D1 dùng 60, D2 dùng 30; một người mới gửi xác nhận vào D2. Lập dòng đối chiếu số còn của đợt và nguồn, quyết định chấp nhận/từ chối, lý do và điều kiện để có thể xét lại sau điều chỉnh.
6. **Chống đếm trùng:** P201 đã xác nhận trong D1 gửi yêu cầu mới qua một hồ sơ D2 cho cùng Q-IT-2027. Viết kết quả mong đợi và tiêu chí nghiệm thu phân biệt yêu cầu mới này với việc gửi lại đúng yêu cầu đã thành công.
7. **Thiết kế kiểm chứng tranh suất cuối:** D1 dùng 79, D2 dùng 20; hai người khác nhau, một thuộc D1 và một thuộc D2, gửi xác nhận cạnh tranh. Thiết kế bảng trước/sau cho cả hai thứ tự xử lý có thể xảy ra, nêu kết quả của từng yêu cầu và dữ liệu cần lưu để giải thích. Không suy người thắng từ thứ tự kể trong đề.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

| Bài | Kết quả và giải thích |
|---|---|
| 1 | Không tiếp nhận D2 / MA-IT-B / PT-B: D2 chỉ mở PT-A. Phương thức được dùng trong D1 không tự có hiệu lực ở D2 |
| 2 | Không tiếp nhận: MA-IT-N không thuộc phạm vi của đợt. Mã lựa chọn phân biệt địa điểm, tên ngành giống nhau không thay thế căn cứ mở lựa chọn |
| 3 | Ngoài cửa sổ: khoảng nhận mới có cận đóng loại trừ, nên thời điểm nhận phải nhỏ hơn 17:00 ngày 15/06; đúng mốc đóng không đạt |
| 4 | Chưa đổi: D2 dùng 20, còn 10; nguồn dùng 60 + 20 = 80, còn 20. Chỉ khi quyết định rút được phê duyệt thì D2 dùng 19, nguồn dùng 79, số còn tương ứng 11 và 21, nếu không có sự kiện khác |
| 5 | D2 còn 0, nguồn còn 10 nên từ chối vì hết phân bổ D2. Nguồn còn chỗ không tự tăng phân bổ đợt; chỉ xét lại nếu có điều chỉnh đúng thẩm quyền có hiệu lực và kiểm tra lại mọi điều kiện tại lần xử lý mới |
| 6 | Không tạo thêm xác nhận hiệu lực cho P201 trong nguồn, dù mã hồ sơ khác. Nghiệm thu phải kiểm tra người + nguồn: yêu cầu mới bị chặn vì đã xác nhận; gửi lại đúng yêu cầu thành công trả kết quả gốc và không tăng số dùng |
| 7 | Tối đa một yêu cầu thành công vì nguồn đã dùng 99/100. Cả D1 lẫn D2 còn khả năng theo phân bổ nhưng cùng tranh một chỗ nguồn; xem bảng dưới. Lưu định danh yêu cầu, người, đợt, nguồn, thứ tự tiếp nhận ở điểm xử lý chung, phiên bản chính sách và kết quả từng yêu cầu |

| Thứ tự tại điểm xử lý chung | Trước: D1 / D2 / nguồn | Sau yêu cầu thứ nhất | Kết quả yêu cầu thứ hai |
|---|---|---|---|
| D1 trước D2 | 79 / 20 / 99 | D1 thành công: 80 / 20 / 100 | D2 hết chỗ nguồn; vẫn 80 / 20 / 100 |
| D2 trước D1 | 79 / 20 / 99 | D2 thành công: 79 / 21 / 100 | D1 hết chỗ nguồn; vẫn 79 / 21 / 100 |

Không đủ dữ kiện để gọi tên người thắng. Sau khi một yêu cầu thành công, yêu cầu còn lại phải nhận kết quả hết chỗ, không hiển thị thành công giả. Gửi lại yêu cầu đã thành công cũng không làm số dùng thành 101.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một ngành đã có trong danh mục vẫn có thể không nhận hồ sơ ở đợt hiện tại?
2. Nhiều đợt cùng đưa người học vào K27 có bắt buộc mỗi đợt tạo một chương trình đào tạo riêng không?
3. Tại sao “đang nhận hồ sơ” của đợt không thay thế kiểm tra lịch và trạng thái của từng lựa chọn?
4. Số hồ sơ, số thông báo trúng tuyển và số người xác nhận khác nhau như thế nào khi báo cáo chỉ tiêu?
5. Nếu cơ sở bổ sung danh sách chờ, vì sao không thể chỉ bật một cờ “tự nhận khi còn chỗ”?
6. Khi ban hành chính sách mới, điều gì quyết định hồ sơ cũ được áp dụng bản nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Danh mục chỉ mô tả đối tượng được quản lý; còn phải có căn cứ cho phép tuyển, nằm trong phạm vi đợt đã công bố và đang mở tại thời điểm nhận. Ba lớp này có mục đích kiểm soát khác nhau.
2. Không. Đợt là lần tổ chức tuyển, K27 là nhóm nhập học; các đợt có thể cùng nối về CT-IT-K27 v1 nếu quyết định áp dụng cho phép. Không tạo bản chương trình chỉ để phản ánh số đợt.
3. Một lựa chọn có thể bị dừng hoặc chưa mở dù đợt chung đang nhận; thao tác cũng có thể nằm ngoài cửa sổ của nó. Kiểm tra kết hợp mới ngăn tiếp nhận ngoài phạm vi đã công bố.
4. Hồ sơ đo khối lượng dự tuyển, thông báo phản ánh kết quả được phát hành theo quy tắc đếm, còn người xác nhận là người duy nhất đã hoàn tất sự kiện tương ứng. Một người có thể có nhiều hồ sơ; chính sách phải chọn đúng sự kiện làm dùng chỗ, không cộng ba đại lượng này.
5. Danh sách chờ cần điều kiện tham gia, thứ tự ưu tiên, phạm vi nguồn, hạn phản hồi và sự kiện giữ hoặc dùng chỗ. Chỗ được hoàn trả không tự trao quyền trúng tuyển cho một người chưa có quyết định hợp lệ.
6. Quyết định có thẩm quyền phải nêu phạm vi, thời điểm hiệu lực và quy tắc chuyển tiếp. Không mặc định giữ bản cũ mãi hoặc áp bản mới hồi tố; phải lưu bản đã dùng để giải thích từng quyết định.

</details>

## Checklist nghiệm thu

Trước khi xác nhận một đợt sẵn sàng tiếp nhận, cần trả lời được:

- [ ] Đợt thuộc cơ sở nào, kế hoạch nào, phục vụ thời điểm nhập học nào?
- [ ] Có căn cứ cho phép mở từng lựa chọn, không chỉ có tên trong danh mục?
- [ ] Các chiều ngành, trình độ, hình thức, địa điểm và biến thể chương trình đã được tách đúng?
- [ ] Mỗi lựa chọn có danh sách phương thức được phép, lịch và trạng thái rõ ràng?
- [ ] Nguồn chỉ tiêu, phân bổ và sự kiện sử dụng / hoàn trả chỗ đã được định nghĩa?
- [ ] Nếu dùng chung nguồn, mọi đợt cùng bảo vệ giới hạn đó khi xử lý đồng thời?
- [ ] Phân biệt được người, hồ sơ, nguyện vọng, kết quả và xác nhận nhập học?
- [ ] Có quy tắc biên thời gian, múi giờ và thời điểm hệ thống ghi nhận?
- [ ] Các thay đổi sau công bố có phiên bản, thẩm quyền và cách xử lý hồ sơ chuyển tiếp?
- [ ] Có đầu mối xử lý đợt bị tạm dừng, hủy hoặc lựa chọn bị đóng?
- [ ] Sau nhập học, khóa và chương trình áp dụng được xác định bằng căn cứ cụ thể?
- [ ] Hồ sơ có thể được giải thích lại bằng đúng chính sách và dữ liệu tại thời điểm quyết định?

## Kết luận

Đợt tuyển sinh là một phạm vi vận hành có thời hạn và căn cứ, không chỉ là bộ lọc theo năm. Phạm vi ngành được tuyển phải được xác định đến đúng lựa chọn mà thí sinh dự tuyển, phương thức được áp dụng và nguồn chỉ tiêu được sử dụng.

Mô hình tốt giúp trả lời đồng thời bốn câu hỏi: **được tuyển vào đâu, trong đợt nào, theo chính sách nào, và chỗ đó lấy từ nguồn nào**. Sau nhập học, câu trả lời này được nối với khóa và chương trình áp dụng, nhưng không thay thế các quy tắc riêng của đăng ký học phần, tổ chức thi hay công nhận tín chỉ.

## Tài liệu tham khảo

Các tài liệu dưới đây dùng để tra cứu căn cứ, **không biến quy tắc giả định Minh An thành quy định pháp luật**. Khi xây dựng đợt thực tế, xác minh phạm vi điều chỉnh, hiệu lực, văn bản sửa đổi và hướng dẫn của đúng năm tuyển sinh; không coi danh sách này là kết luận pháp lý cho năm 2027.

1. **Bộ GDĐT, Thông tư 06/2026/TT-BGDĐT về quy chế tuyển sinh đại học và cao đẳng Giáo dục Mầm non.** Tra cứu quy chế để đối chiếu phương thức, tổ chức đợt và công bố thông tin tuyển sinh. [Bản văn tại Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=217071&pageid=27160).
2. **Bộ GDĐT, Thông tư 34/2026/TT-BGDĐT về xác định số lượng tuyển sinh.** Tra cứu căn cứ xác định số lượng tuyển sinh của cơ sở trước khi thiết kế nguồn và phân bổ trong hệ thống. [Bản văn tại Cổng Chính phủ](https://chinhphu.vn/?docid=217907&orggroupid=4&pageid=27160).
3. **Bộ GDĐT, Thông tư 95/2026/TT-BGDĐT sửa đổi các quy định về tuyển sinh và đào tạo.** Tra cứu nội dung sửa đổi, điều khoản hiệu lực và chuyển tiếp cùng các văn bản gốc để lựa chọn đúng phiên bản chính sách. [Bản văn tại Cổng Chính phủ](https://chinhphu.vn/?docid=220267&pageid=27160).
