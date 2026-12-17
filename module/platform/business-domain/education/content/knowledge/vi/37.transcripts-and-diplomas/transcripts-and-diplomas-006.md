# Số hiệu, số vào sổ và đợt cấp văn bằng

> **Trọng tâm bài học:** Tách số hiệu văn bằng, số vào sổ và đợt cấp để truy được từng lần cấp từ căn cứ tốt nghiệp đến phôi và mục sổ. **Nguyên tắc cốt lõi:** Chỉ xác nhận đã cấp khi đủ căn cứ theo chính sách áp dụng, đồng thời giữ nguyên lịch sử số hủy, thay phôi và yêu cầu lặp thay vì tạo thêm quyền được cấp.

## Mục tiêu học tập

- Phân biệt số hiệu, số vào sổ, mã hồ sơ, mã đợt và mốc bàn giao trong một hồ sơ cụ thể.
- Xác định phạm vi duy nhất của số và kiểm chứng hai đợt cấp đồng thời mà không cấp trùng.
- Lập chuỗi hồ sơ, mục sổ, phôi và lần in khi in hỏng hoặc dừng trước khi cấp.
- Tính các phương trình đối soát và chỉ ra chênh lệch khiến một đợt chưa được đóng.
- Thiết kế tiêu chí nghiệm thu cho gửi lại yêu cầu, chuyển đợt và xử lý thay đổi trước hoặc sau cấp.

## 1. Ba câu hỏi cần trả lời riêng

Trong nghiệp vụ đào tạo, việc một người học được công nhận tốt nghiệp chưa trả lời hết các câu hỏi về văn bằng:

- **Số hiệu:** văn bằng hoặc phôi nào đã được dùng cho hồ sơ này?
- **Số vào sổ:** lần cấp được ghi nhận ở đâu trong sổ quản lý cấp văn bằng?
- **Đợt cấp:** hồ sơ được tổ chức xử lý, đối soát và hoàn tất trong đợt nào?

Nếu gộp cả ba thành một trường “mã bằng”, cơ sở đào tạo dễ gặp các lỗi: cấp trùng phôi, hai người dùng chung số vào sổ, hủy cả một đợt làm mất dấu những văn bằng đã cấp, hoặc in lại tạo thêm một lần cấp ngoài ý muốn.

Bài học tập trung vào phân tích nghiệp vụ quản lý bảng điểm và văn bằng, không trình bày lại kỹ thuật BA cơ bản. Sau bài học, người học cần phân biệt được các định danh, thiết kế quy tắc cấp số, phân tích cấp đồng thời, và truy vết một hồ sơ từ căn cứ tốt nghiệp đến khi cấp văn bằng.

> Các tên cơ sở, mã số và chính sách dưới đây là **giả lập để học**, không phải quy định pháp luật hay hướng dẫn áp dụng chung. Khi triển khai thực tế, phải xác nhận quy định áp dụng cho đúng cơ sở đào tạo, loại văn bằng, thời điểm và phiên bản chính sách. Không tự suy ra mọi cơ sở đều đánh số theo năm, đều dùng số phôi làm số hiệu, hoặc đều cho phép cấp lại bản chính.

## 2. Bối cảnh chính sách của ví dụ

Bài sử dụng **Học viện Minh Hải**, mã cơ sở `MH`, hoàn toàn giả lập. Phạm vi là văn bằng đại học, mã loại `DH`.

| Thành phần | Quy tắc giả lập dùng xuyên suốt |
|---|---|
| Chính sách cấp văn bằng | `VB-MH-2027.1`, có hiệu lực từ 01/01/2027 |
| Số hiệu | Chính là số đã in sẵn trên phôi của loại văn bằng này, ví dụ `MH-DH-A00812` |
| Phạm vi duy nhất của số hiệu | Toàn cơ sở MH, trong hệ mã số hiệu đang quản lý; không được gán một phôi cho hai hồ sơ |
| Sổ cấp | Sổ tách theo cơ sở, loại văn bằng và năm cấp; không tách theo khoa hoặc đợt |
| Số vào sổ hiển thị | Ví dụ `MH/DH/2027/00421`; phần thứ tự duy nhất trong phạm vi sổ |
| Thời điểm giữ số | Sau phê duyệt đợt, khi hồ sơ đủ điều kiện đưa vào cấp |
| Số đã giữ nhưng bị hủy | Ghi trạng thái hủy và lý do; không tái sử dụng |
| In hỏng trước khi cấp | Được thay phôi có kiểm soát cho cùng hồ sơ, giữ số vào sổ; lưu đầy đủ lịch sử phôi |
| Mốc “đã cấp” | Văn bằng đã hoàn tất ký và hồ sơ ghi sổ được người có thẩm quyền xác nhận theo chính sách |
| Bàn giao cho người học | Theo dõi riêng; không dùng trạng thái nhận bằng để thay mốc đã cấp |
| Hồ sơ có tranh chấp kết quả học tập chưa xử lý | Chưa đưa vào cấp; phải giải quyết hoặc có quyết định xử lý đúng thẩm quyền trước |

Giả sử người học khóa 2023 ngành CNTT được xét theo chương trình `CT-CNTT-K2023.2` và quy chế học vụ `HV-MH-2023.3`. Hai phiên bản này là căn cứ đánh giá quá trình học; `VB-MH-2027.1` là căn cứ tổ chức cấp văn bằng. Chúng có mục đích và phạm vi hiệu lực khác nhau.

Khi chính sách mới có hiệu lực, cần đọc cả điều khoản chuyển tiếp để xác định hồ sơ nào áp dụng phiên bản nào. Không chọn chính sách chỉ bằng “phiên bản mới nhất” hoặc ngày chạy tác vụ.

## 3. Phân biệt các khái niệm gần nhau

| Khái niệm | Ý nghĩa nghiệp vụ | Không nên dùng thay cho |
|---|---|---|
| Mã người học | Định danh hồ sơ người học trong cơ sở | Số hiệu văn bằng, vì một người có thể có nhiều văn bằng |
| Mã hồ sơ cấp | Định danh nội bộ ổn định của hồ sơ cấp cụ thể | Số hiệu phôi, vì phôi có thể phải thay trước khi cấp |
| Số phôi | Định danh vật mang nội dung, nếu cơ sở quản lý phôi vật lý có đánh số | Số vào sổ |
| Số hiệu văn bằng | Định danh thể hiện trên văn bằng theo chính sách áp dụng | Mã đợt hoặc số quyết định |
| Số vào sổ | Định danh lần ghi nhận cấp trong một sổ xác định | Vị trí trong danh sách in hoặc số thứ tự Excel |
| Mã đợt cấp | Nhóm hồ sơ được điều hành chung cho công việc cấp | Định danh từng văn bằng |
| Số quyết định tốt nghiệp | Căn cứ công nhận kết quả tốt nghiệp của danh sách người học | Bằng chứng văn bằng đã được cấp |
| Mã lần in | Định danh một lần thực hiện in, kể cả in hỏng | Một lần cấp văn bằng mới |
| Mã bàn giao | Giao dịch chuyển giao văn bằng cho người nhận | Mốc phát sinh quyền được công nhận tốt nghiệp |

Trong ví dụ MH, số phôi và số hiệu có cùng giá trị vì chính sách nói rõ như vậy. Đây là một **quan hệ theo chính sách**, không phải hai khái niệm mặc nhiên đồng nghĩa. Với văn bằng điện tử hoặc cơ sở dùng số hiệu độc lập với số phôi, mô hình cần tách chúng.

Một trường “năm tốt nghiệp” cũng không đủ để xác định sổ cấp. Người học được công nhận tốt nghiệp cuối một năm nhưng hoàn tất cấp vào năm sau có thể thuộc sổ khác theo chính sách của cơ sở.

### 3.1. Ví dụ đọc một hồ sơ

```text
Cơ sở: MH
Hồ sơ cấp: HS-2027-0098
Người học: SV-230018
Chương trình áp dụng: CT-CNTT-K2023.2
Căn cứ tốt nghiệp: QD-TN-MH-2027-02, dòng danh sách 18
Đợt cấp: DOT-MH-2027-03
Sổ: SO-MH-DH-2027
Số vào sổ: MH/DH/2027/00421
Số hiệu: MH-DH-A00812
Chính sách cấp: VB-MH-2027.1
```

Đổi ngày nhận bằng không làm thay đổi số hiệu hay số vào sổ. Chuyển lịch in trước khi cấp cũng không được tự tạo hồ sơ cấp thứ hai cho cùng căn cứ. Nếu có quyết định thu hồi sau này, hồ sơ cũ vẫn phải truy vết được bằng các định danh ban đầu.

## 4. Đợt cấp là đơn vị điều hành, không phải căn cứ duy nhất của quyền được cấp

Đợt cấp giúp cơ sở tập hợp công việc: chốt danh sách, phân công kiểm tra, chuẩn bị phôi, cấp số, in, ký, đối soát và bàn giao.

Cần phân biệt ít nhất bốn danh sách:

1. **Danh sách được công nhận tốt nghiệp:** thuộc quyết định và phiên bản danh sách đã duyệt.
2. **Danh sách đề nghị cấp của đợt:** có thể chưa qua kiểm tra hồ sơ.
3. **Danh sách được duyệt đưa vào cấp:** đã xử lý các điều kiện chặn theo chính sách.
4. **Danh sách thực tế đã cấp:** có thể nhỏ hơn danh sách được duyệt do in hỏng, hồ sơ bị dừng hoặc chưa hoàn tất ký.

Số lượng của bốn danh sách không nhất thiết bằng nhau. Ví dụ một quyết định có 120 người nhưng đợt đầu chỉ xử lý 100 hồ sơ đủ điều kiện, 20 hồ sơ còn lại được giải quyết trong đợt sau. Không được suy ra 120 văn bằng đã cấp từ số lượng người trong quyết định.

Ngược lại, một đợt có thể tổng hợp hồ sơ từ nhiều quyết định nếu chính sách cơ sở cho phép. Khi đó từng dòng vẫn phải dẫn về đúng quyết định và đúng dòng danh sách của người học; không chỉ lưu một số quyết định ở đầu đợt rồi áp cho tất cả.

### 4.1. Cấu trúc một đợt cần làm rõ

- Cơ sở cấp, loại văn bằng và đơn vị chịu trách nhiệm.
- Mã đợt, tên đợt, các mốc dự kiến và người phê duyệt.
- Phiên bản danh sách đã duyệt và các điều chỉnh có thẩm quyền.
- Những sổ nào được dùng, phiên bản chính sách áp dụng cho từng hồ sơ.
- Tổng hồ sơ dự kiến, đủ điều kiện, tạm dừng, đã cấp, chưa cấp.
- Tổng phôi đã nhận, đang giữ, đã dùng, hỏng, trả lại và chênh lệch chưa giải thích.

Không cần buộc một đợt chỉ có một sổ nếu thực tế cơ sở cấp nhiều loại văn bằng. Tuy nhiên, mọi dòng phải xác định được chính xác sổ nào nhận lần cấp của nó. Trong ví dụ MH, đợt đang xét chỉ chứa loại DH thuộc sổ năm 2027.

## 5. Mô hình thông tin để bảo toàn dấu vết

Mô hình sau là gợi ý nghiệp vụ; tên trường không phải yêu cầu về công nghệ.

| Đối tượng | Dữ liệu quan trọng | Quan hệ cần giữ |
|---|---|---|
| Hồ sơ cấp | Mã hồ sơ, người học, văn bằng/chương trình, trạng thái, căn cứ tốt nghiệp | Một hồ sơ dự kiến có một lần cấp bản chính ban đầu trong phạm vi ví dụ |
| Bản chốt căn cứ | Quyết định, phiên bản danh sách, chương trình theo khóa, quy chế học vụ, kết quả kiểm tra | Gắn với hồ sơ và có thời điểm chốt, người xác nhận |
| Sổ cấp | Mã cơ sở, loại văn bằng, kỳ/năm sổ, quy tắc định dạng, phiên bản chính sách | Chứa nhiều mục ghi sổ |
| Mục ghi sổ | Mã mục, số thứ tự, số hiển thị, hồ sơ, trạng thái giữ/cấp/hủy | Mỗi số gắn với đúng một hồ sơ; giữ cả mục đã hủy |
| Phôi | Mã phôi, số hiệu in sẵn, loại, tình trạng, nơi giữ | Có lịch sử nhập, cấp phát, thu hồi nội bộ và tiêu hủy |
| Lần gán phôi | Hồ sơ, phôi, thời gian bắt đầu/kết thúc, lý do thay, người duyệt | Không ghi đè số hiệu cũ khi thay phôi |
| Đợt và dòng đợt | Mã đợt, hồ sơ, trạng thái xử lý dòng, quyết định nguồn | Có lịch sử thêm, dừng, chuyển đợt |
| Lần in/ký | Hồ sơ, phôi, phiên bản nội dung, kết quả, thời điểm, người thực hiện | Một hồ sơ có thể có nhiều lần in trước khi cấp |
| Bàn giao | Hồ sơ, người nhận hoặc căn cứ ủy quyền, thời điểm, biên nhận | Tách khỏi việc xác nhận đã cấp |
| Sự kiện điều chỉnh | Loại điều chỉnh, căn cứ, quan hệ cũ/mới, người quyết định | Không phá mất hồ sơ cấp ban đầu |

Phạm vi chống cấp trùng cần dựa trên **quyền được cấp cụ thể**, ví dụ cơ sở + người học + chương trình/văn bằng được công nhận + căn cứ công nhận + loại nghiệp vụ cấp. Dùng mỗi mã người học sẽ chặn nhầm người tốt nghiệp hai chương trình; dùng mỗi mã đợt sẽ bỏ lọt việc một hồ sơ bị đưa vào hai đợt.

Không nên coi chuỗi hiển thị là khóa nghiệp vụ duy nhất có thể thay thế mọi thứ. Hệ thống vẫn cần mã nội bộ ổn định, vì định dạng hiển thị có thể thay đổi giữa các chính sách.

### 5.1. Chụp lại dữ liệu tại thời điểm cấp

Một hồ sơ đã cấp cần đọc lại được những gì đã được xác nhận tại thời điểm đó:

- Họ tên và thông tin cần in theo hồ sơ đã duyệt.
- Tên ngành, văn bằng, chương trình áp dụng cho khóa, kết quả/xếp loại theo căn cứ được duyệt.
- Số hiệu, số vào sổ, cơ sở cấp và các ngày nghiệp vụ.
- Phiên bản nội dung in và bản chốt căn cứ.
- Người kiểm tra, người ký/xác nhận, thời điểm và quyết định điều chỉnh nếu có.

Không dùng cách mỗi lần xem văn bằng lại lấy họ tên hoặc tên ngành mới nhất từ hồ sơ hiện hành. Nếu dữ liệu nguồn thay đổi sau khi cấp, cần quy trình đối chiếu, đính chính hoặc xử lý được phép; không âm thầm làm thay đổi lịch sử.

## 6. Quy tắc cấp số và các bất biến

### 6.1. Xác định phạm vi trước khi thiết kế bộ đếm

Một số câu hỏi phải có câu trả lời từ cơ sở:

- Số hiệu do nơi in phôi, đơn vị cấp hay hệ thống tạo? Có tiền tố theo loại hoặc lô không?
- Hai cơ sở thành viên dùng chung sổ hay tách sổ?
- Sổ liên tục nhiều năm hay mở lại mỗi năm? Năm lấy theo ngày nào?
- Có phạm vi riêng cho từng loại văn bằng, ngôn ngữ hoặc hình thức cấp không?
- Số được giữ khi duyệt, khi in, khi ký hay khi xác nhận ghi sổ?
- Khi hồ sơ bị dừng, số đã giữ có được dùng lại không?
- Có chuyển đổi dữ liệu sổ cũ hoặc cấp số ngoài hệ thống không?

Trong MH, khóa phạm vi bộ đếm là `(MH, DH, 2027)`. Khoa CNTT và khoa Kinh tế cùng dùng sổ này; mã đợt không tham gia phạm vi. Vì vậy hai đợt đồng thời phải đi qua cùng cơ chế cấp số.

### 6.2. Những điều không được phá vỡ

1. Một số hiệu phôi không được đang gán đồng thời cho hai hồ sơ.
2. Một số vào sổ chỉ xuất hiện một lần trong đúng phạm vi sổ, kể cả khi mục đó đã hủy.
3. Một hồ sơ không được xác nhận cấp bản chính ban đầu hai lần do thao tác lặp.
4. Hồ sơ đã cấp phải có căn cứ, số vào sổ đã chốt và số hiệu hợp lệ theo chính sách áp dụng.
5. Phôi hỏng, mất, tiêu hủy hoặc không đúng loại không được chuyển thành phôi dùng cấp.
6. Một lần in hỏng không tự tạo thêm một lần cấp.
7. Ngày cấp, ngày ký, ngày ghi sổ và ngày bàn giao phải có định nghĩa riêng, không tự đồng nhất.
8. Đóng đợt không được che khuất hồ sơ còn treo hoặc phôi còn chênh lệch.
9. Mọi điều chỉnh sau cấp phải có căn cứ và dấu vết; không xóa hồ sơ để “làm sạch” sổ.

**Liên tục về thứ tự không đồng nghĩa không có số hủy.** Trong ví dụ, nếu 00422 đã được giữ rồi hủy, sổ phải giải thích được 00422. Tái cấp số đó cho người khác để báo cáo “đẹp” sẽ phá dấu vết.

### 6.3. Chống trùng khi nhiều người thao tác

Tình huống: hai nhân viên cùng thấy số cuối là 00420 rồi cùng cấp 00421 cho hai hồ sơ khác nhau. Kiểm tra trên màn hình trước khi lưu không đủ ngăn lỗi này.

Yêu cầu nghiệp vụ phải nêu rõ:

- Giữ số là một thao tác nguyên vẹn trong đúng phạm vi sổ.
- Chỉ một yêu cầu được nhận số tiếp theo tại thời điểm tranh chấp; yêu cầu còn lại nhận số khác hoặc kết quả chờ/thử lại có kiểm soát.
- Có ràng buộc duy nhất làm lớp bảo vệ cuối cho số trong sổ và số hiệu đang sử dụng.
- Mỗi yêu cầu cấp có mã chống xử lý lặp. Gửi lại cùng yêu cầu phải trả về kết quả đã có, không ăn thêm số.
- Việc nhận số, gắn hồ sơ và ghi lịch sử phải nhất quán. Không để số đã tiêu thụ nhưng không biết thuộc yêu cầu nào.

Không nhất thiết phải mô tả khóa cơ sở dữ liệu trong tài liệu nghiệp vụ. Điều cần chốt là kết quả được phép quan sát, cách phục hồi khi đứt kết nối và bằng chứng đối soát.

## 7. Luồng xử lý của một đợt cấp

### 7.1. Chuẩn bị và chốt danh sách

1. Chọn hồ sơ từ quyết định tốt nghiệp hợp lệ.
2. Đối chiếu quyền được cấp, phiên bản danh sách và điều kiện chặn theo chính sách cơ sở.
3. Kiểm tra trùng hồ sơ ở đợt khác, trạng thái đã cấp và các yêu cầu điều chỉnh đang mở.
4. Xác định đúng sổ, loại phôi, nội dung cần in và chính sách áp dụng.
5. Duyệt danh sách với một phiên bản cố định.

Nếu bổ sung người sau phê duyệt, cần quyết định/bản điều chỉnh danh sách được phép. Không cho phép sửa trực tiếp danh sách đã duyệt mà mất người phê duyệt và lý do.

### 7.2. Giữ số, gán phôi và thực hiện

6. Giữ số vào sổ cho từng hồ sơ đủ điều kiện.
7. Gán phôi hợp lệ, ghi nhận ai nhận và giữ phôi.
8. Tạo bản xem trước, đối chiếu dữ liệu và thực hiện in.
9. Ghi nhận kết quả từng lần in. Phôi hỏng được khóa sử dụng và đưa vào quy trình xử lý phôi hỏng.
10. Hoàn tất ký, xác nhận ghi sổ và chuyển hồ sơ sang đã cấp theo mốc của chính sách MH.

Việc in thành công chưa đủ để tự động xác nhận đã cấp. Ngược lại, một hồ sơ đã cấp nhưng chưa được người học nhận vẫn là hồ sơ đã cấp, đang chờ bàn giao.

### 7.3. Đối soát và đóng đợt

11. Đối soát hồ sơ đã cấp, mục sổ đã giữ/cấp/hủy, phôi và văn bằng chờ bàn giao.
12. Giải thích mọi hồ sơ dừng, lần in hỏng và chênh lệch.
13. Phê duyệt kết quả đối soát, đóng đợt; theo dõi bàn giao có thể tiếp tục riêng.

Sơ đồ trạng thái gợi ý cho đợt:

```mermaid
flowchart TD
    A["Nháp"] -->|Danh sách và căn cứ được duyệt| B["Đã duyệt"]
    A -->|Hủy có căn cứ trước xử lý| F["Hủy trước xử lý"]
    B -->|Bắt đầu xử lý hồ sơ| C["Đang xử lý"]
    B -->|Hủy được duyệt và chưa xử lý| F
    C -->|Đã ghi kết quả từng dòng và phôi| D["Chờ đối soát"]
    D -->|Còn hồ sơ hoặc phôi chưa rõ| C
    D -->|Đối soát được phê duyệt| E["Đã đóng"]
```

Nếu đợt đã có một phần văn bằng được cấp, không thể dùng “hủy đợt” để phủ nhận toàn bộ. Cần xử lý từng dòng và giữ những lần cấp đã phát sinh. Việc thu hồi một văn bằng đã cấp là nghiệp vụ riêng có thẩm quyền, không phải đổi trạng thái đợt.

## 8. Các tình huống thay đổi dễ làm sai định danh

| Tình huống | Cách xử lý trong chính sách MH giả lập | Dấu vết cần giữ |
|---|---|---|
| Chuyển hồ sơ sang đợt sau trước khi giữ số | Đóng dòng xử lý cũ, ghi lý do; đưa đúng hồ sơ sang đợt mới nếu được duyệt | Quan hệ đợt cũ/mới, không nhân bản quyền được cấp |
| Dừng hồ sơ sau khi giữ số nhưng chưa cấp | Hủy mục giữ số, không tái sử dụng; xử lý phôi theo tình trạng thực tế | Số bị hủy, lý do, người duyệt, hồ sơ liên quan |
| In hỏng trước khi cấp | Khóa phôi hỏng; duyệt gán phôi thay thế; giữ hồ sơ và số vào sổ | Hai lần gán phôi, hai lần in, căn cứ xử lý phôi hỏng |
| Mất phôi chưa dùng | Khóa phôi để không thể gán; xử lý theo quy trình mất phôi của cơ sở | Số hiệu bị mất, sự kiện phát hiện và xử lý |
| Sai thông tin được phát hiện sau cấp | Mở yêu cầu xử lý, tra đúng chính sách và thẩm quyền; không in lại tùy tiện | Nội dung đã cấp, yêu cầu, quyết định, quan hệ hồ sơ trước/sau nếu có |
| Người học báo mất văn bằng đã nhận | Tra quy trình được phép của cơ sở và quy định áp dụng; không tự coi là quyền được cấp thêm bản chính | Văn bằng gốc, xác nhận đã nhận trước đây, yêu cầu mới |
| Thu hồi văn bằng đã cấp | Cập nhật tình trạng và căn cứ thu hồi; giữ định danh để tra cứu | Quyết định, thời điểm hiệu lực, người thực hiện, phạm vi công bố |
| Dữ liệu sổ giấy được nhập muộn | Nhập theo nguồn đã đối chiếu, kiểm tra trùng với sổ điện tử, không cấp lại số mới một cách mặc định | Sổ nguồn, trang/dòng, người nhập, người kiểm chứng |

Với đính chính, cấp đổi, cấp lại hoặc bản sao, không áp dụng một công thức chung như “luôn giữ số” hoặc “luôn cấp số mới”. Phải xác định cơ sở được phép làm gì, có phát sinh văn bằng hay chứng nhận mới không, và định danh nào được giữ/đổi theo chính sách cụ thể.

Trong phạm vi bài, chính sách MH chỉ chốt cách thay phôi **trước khi cấp**. Các nghiệp vụ sau cấp chưa được chính sách giả lập mô tả đầy đủ, nên hệ thống phải chuyển sang luồng kiểm tra có thẩm quyền thay vì tự suy diễn.

## 9. Liên hệ với chương trình theo khóa và dữ liệu học vụ

Bộ phận văn bằng cần một căn cứ tốt nghiệp đáng tin cậy, không tự tính lại kết quả từ các dòng điểm mà thiếu ngữ cảnh.

| Khái niệm học vụ | Ý nghĩa cần bảo toàn trong căn cứ |
|---|---|
| Học phần | Thành phần học thuật trong chương trình áp dụng cho khóa, có mã và quy tắc tín chỉ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần; có thể có nhiều lớp của cùng học phần |
| Kỳ học | Khoảng thời gian tổ chức học và đánh giá, không phải định danh lớp |
| Lần đăng ký | Một lần người học đăng ký học phần/lớp học phần; học lại tạo lịch sử cần phân biệt |
| Lần thi | Một lần đánh giá trong quan hệ với học phần và lần đăng ký theo quy chế; không mặc nhiên là lần đăng ký mới |

Ví dụ, một người học có hai lần đăng ký học phần Cơ sở dữ liệu. Lần đăng ký đầu chưa đạt; lần học lại có hai lần thi. Bản chốt tốt nghiệp phải dùng quy tắc chọn kết quả và tính tín chỉ của `CT-CNTT-K2023.2` cùng `HV-MH-2023.3`, không cộng cả hai lần học thành hai học phần hoàn thành.

Các điểm kiểm chứng liên quan đến căn cứ cấp:

- **Điều kiện tiên quyết:** kiểm theo chương trình đúng khóa và quyết định cho phép ngoại lệ nếu có, không dùng điều kiện hiện tại của khóa mới.
- **Trùng lịch:** đăng ký được chấp nhận phải giữ kết quả kiểm tra hoặc quyết định xử lý xung đột; không coi một dòng đăng ký tồn tại là bằng chứng mọi điều kiện đều hợp lệ.
- **Tranh suất cuối và danh sách chờ:** đang chờ suất chưa phải đã được nhận học; không đưa tín chỉ dự kiến từ danh sách chờ vào kết quả hoàn thành.
- **Học lại:** phải biết lần đăng ký nào cung cấp kết quả được tính và tín chỉ nào chỉ được tính một lần.
- **Phúc khảo:** kết quả chưa chốt có thể làm thay đổi điều kiện tốt nghiệp; trong chính sách MH, hồ sơ đang tranh chấp bị chặn khỏi đợt cấp cho đến khi có xử lý phù hợp.
- **Công nhận tín chỉ:** cần quyết định công nhận, học phần tương đương, số tín chỉ được nhận và chương trình áp dụng; không nhất thiết phải bịa một lớp học phần nội bộ để hợp thức hóa.

Những kiểm chứng này chủ yếu được hoàn tất ở luồng học vụ và xét tốt nghiệp. Luồng cấp văn bằng nhận **kết quả đã chốt có căn cứ**. Nếu căn cứ thay đổi trước khi cấp, phải dừng hồ sơ, xử lý lại quyết định/danh sách theo thẩm quyền rồi mới tiếp tục. Nếu thay đổi sau khi cấp, mở nghiệp vụ xem xét riêng, không sửa lùi lịch sử cấp.

## 10. Sản phẩm mẫu: đối soát đợt cấp Minh Hải đầu-cuối

### 10.1. Dữ kiện

Đợt `DOT-MH-2027-03` được duyệt ba hồ sơ A, B, C, đều thuộc sổ `SO-MH-DH-2027`. Số đã cấp trước đợt kết thúc ở 00420. Kho giao ba phôi A00812, A00813, A00814; ở đây viết ngắn phần cuối, số hiệu đầy đủ đều có tiền tố `MH-DH-`.

| Hồ sơ | Số vào sổ đã giữ | Phôi ban đầu | Kết quả xử lý |
|---|---|---|---|
| A | 00421 | A00812 | In thành công, ký và xác nhận đã cấp |
| B | 00422 | A00813 | In hỏng trước khi cấp; được duyệt thay bằng A00815 rồi hoàn tất cấp |
| C | 00423 | A00814 | Phát hiện căn cứ tốt nghiệp cần xử lý lại trước khi in; dừng hồ sơ |

Theo chính sách MH:

- A có số hiệu cuối cùng `MH-DH-A00812`, số vào sổ `MH/DH/2027/00421`.
- B giữ số vào sổ `MH/DH/2027/00422`; số hiệu cuối cùng là `MH-DH-A00815`. Phôi A00813 được ghi hỏng, có lịch sử gán và xử lý, không bị xóa.
- Mục giữ số 00423 của C được hủy, không cấp cho người khác. A00814 chưa in, được kiểm kê và trả lại kho theo thủ tục cho phép, không còn gán cho C.
- C chưa được cấp văn bằng; việc có số đã giữ không làm C trở thành đã cấp.

### 10.2. Kết quả đối soát

```text
Hồ sơ được duyệt:       3
Hồ sơ đã cấp:           2  (A, B)
Hồ sơ dừng/chưa cấp:    1  (C)

Mục số đã giữ:          3
Mục xác nhận đã cấp:    2  (00421, 00422)
Mục hủy:               1  (00423)

Phôi đợt đã nhận:       4  (3 ban đầu + 1 thay thế)
Phôi dùng cho đã cấp:   2  (A00812, A00815)
Phôi hỏng:              1  (A00813)
Phôi trả kho:           1  (A00814)
Phôi còn treo:          0
```

Hai phương trình đối soát trong phạm vi tình huống:

```text
3 hồ sơ được duyệt = 2 đã cấp + 1 dừng
4 phôi nhận = 2 đã dùng cấp + 1 hỏng + 1 trả kho + 0 còn treo
```

Số tiếp theo của sổ là 00424, không phải 00423. Nếu C được giải quyết ở đợt sau, phải có căn cứ cập nhật và được duyệt lại; theo chính sách ví dụ, C nhận một số mới, còn mục hủy 00423 vẫn liên kết về lịch sử hồ sơ.

Không lấy tổng lần in làm tổng văn bằng đã cấp: A in một lần, B in hai lần, nhưng chỉ có hai hồ sơ đã cấp.

### 10.3. Phiếu bàn giao kết quả và lý do thiết kế

Đầu ra phân tích là phiếu **DS-MH-03-v1** cho DOT-MH-2027-03. Mã phiếu là định danh minh họa bổ sung, không thay số vào sổ hay số hiệu. Từ danh sách ba hồ sơ được duyệt, cán bộ đã giữ ba số; ghi đủ từng lần gán và in; xác nhận A, B hoàn tất ký/ghi sổ; giải quyết việc dừng C và đối soát bốn phôi. Việc đóng đợt còn cần phê duyệt kết quả đối soát theo chính sách MH.

| Thành phần bàn giao | Kết quả có thể đối chiếu |
|---|---|
| Phạm vi | Cơ sở MH, loại DH, sổ SO-MH-DH-2027, đợt DOT-MH-2027-03, VB-MH-2027.1 và phiên bản danh sách được duyệt |
| Hồ sơ A | Đã cấp; MH/DH/2027/00421; số hiệu MH-DH-A00812; lần in thành công và xác nhận ký/ghi sổ |
| Hồ sơ B | Đã cấp; MH/DH/2027/00422; số hiệu cuối MH-DH-A00815; lịch sử A00813 in hỏng và thay phôi có duyệt |
| Hồ sơ C | Chưa cấp, dừng có căn cứ; mục 00423 hủy và không được tái sử dụng; A00814 đã trả kho, không còn gán cho C |
| Đối soát hồ sơ và mục sổ | 3 hồ sơ = 2 đã cấp + 1 dừng; 3 số đã giữ = 2 xác nhận cấp + 1 hủy |
| Đối soát phôi | 4 nhận = 2 đã dùng cấp + 1 hỏng + 1 trả kho; không có phôi treo |
| Dấu vết tối thiểu | Căn cứ tốt nghiệp của từng dòng, bản danh sách, mục sổ, các lần gán/in, quyết định xử lý hỏng/dừng, người xác nhận và mốc thực tế |
| Bàn giao cho người học | Theo dõi riêng; dữ kiện không cho biết A hoặc B đã nhận, nên không tự đánh dấu đã bàn giao |
| Giới hạn sử dụng | Phiếu tổng hợp phục vụ đối soát; chưa có bằng chứng phê duyệt đối soát thì không tự báo đợt đã đóng |

Ba lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Giữ hồ sơ và mục sổ ổn định khi thay phôi trước cấp.** B có hai phôi và hai lần in nhưng một quyền được cấp, một số vào sổ. Điều này ngăn việc in hỏng tạo thêm một lần cấp hoặc làm mất dấu phôi cũ.
2. **Tách các tập hồ sơ, số và phôi để đối soát.** Ba lần in không có nghĩa ba văn bằng đã cấp; bốn phôi nhận cũng không có nghĩa bốn người được cấp. Kiểm từng phương trình phát hiện được lệch mà số tổng “in đủ” che mất.
3. **Giữ số hủy và chặn tái sử dụng.** Mục 00423 giải thích vì sao số tiếp là 00424. Nếu cấp 00423 cho người khác, tra cứu theo lịch sử C hoặc một bản in cũ sẽ chỉ vào hai hồ sơ khác nhau.

**Nhánh ngoại lệ.** Nếu gửi lại đúng yêu cầu giữ số của B sau mất kết nối, phải nhận lại 00422, không tiêu thụ số mới. Nếu A00814 chỉ được báo “đã trả” nhưng kho chưa xác nhận và chưa giải thích được chênh lệch, dòng trả kho chưa đủ bằng chứng để kết luận phôi treo bằng 0; phải giữ đợt chờ xử lý. Nếu sau khi A đã cấp xuất hiện kết quả phúc khảo ảnh hưởng căn cứ tốt nghiệp, mở luồng xem xét có thẩm quyền; không tự xóa mục 00421 hoặc dùng thao tác hủy đợt để phủ nhận lần cấp.

## 11. Kiểm soát, tra cứu và báo cáo

### 11.1. Phân quyền theo rủi ro nghiệp vụ

- Người chuẩn bị danh sách không mặc nhiên có quyền phê duyệt danh sách của chính mình.
- Người quản lý kho phôi cần ghi nhận giao nhận và tình trạng phôi.
- Quyền giữ số, xác nhận ghi sổ, xử lý số hủy và thay phôi phải được định nghĩa rõ.
- Thu hồi hoặc điều chỉnh sau cấp cần đúng thẩm quyền, không gộp với quyền sửa thông tin hành chính thông thường.
- Tác vụ hàng loạt cần báo kết quả từng dòng; một dòng lỗi không được làm các dòng thành công trở nên không rõ trạng thái.

Cần lưu ai làm, làm lúc nào, căn cứ nào, trước/sau khác nhau gì. Không cho phép xóa nhật ký để hợp thức hóa việc dùng lại số.

### 11.2. Ba góc tra cứu cần hỗ trợ

1. **Theo người học:** các văn bằng/hồ sơ cấp khác nhau, căn cứ và tình trạng.
2. **Theo định danh:** tra số hiệu hoặc số vào sổ để tìm đúng hồ sơ, đợt, lịch sử phôi và tình trạng hiện tại.
3. **Theo đợt/sổ:** đối chiếu tổng số, số hủy, hồ sơ treo và phôi chưa xử lý.

Tra cứu công khai không nên mặc nhiên hiển thị toàn bộ dữ liệu cá nhân, điểm chi tiết, yêu cầu khiếu nại hoặc tài liệu nội bộ. Phạm vi công khai phải được cơ sở phê duyệt theo quy định áp dụng; tra cứu nội bộ cũng phân quyền theo nhiệm vụ.

### 11.3. Báo cáo không gây hiểu nhầm

Báo cáo nên tách số được công nhận tốt nghiệp, số đưa vào đợt, số đã cấp và số đã bàn giao. Mọi báo cáo cần nêu khoảng thời gian tính theo **mốc nghiệp vụ nào** và thời điểm chốt dữ liệu.

Ví dụ, “văn bằng cấp trong tháng” không được lọc theo ngày tạo đợt nếu định nghĩa của chỉ tiêu là ngày xác nhận cấp. Một văn bằng bị thu hồi sau kỳ báo cáo cần có cách xem lịch sử tại thời điểm chốt và tình trạng hiện tại, thay vì tự biến mất khỏi số liệu quá khứ.

## 12. Các ca kiểm chứng trọng tâm

| Ca kiểm chứng | Kết quả mong đợi theo ví dụ MH |
|---|---|
| Hai đợt cùng xin số tiếp theo của sổ 2027 | Nhận hai số khác nhau; mỗi số truy được về đúng hồ sơ |
| Người dùng bấm xác nhận hai lần hoặc gửi lại sau mất kết nối | Trả kết quả đã có cho cùng yêu cầu; không sinh lần cấp hay số mới |
| Gán một phôi đang giữ cho hồ sơ khác | Bị chặn, chỉ rõ phôi đã có chủ; không đổi chủ âm thầm |
| Phôi đúng số nhưng sai loại văn bằng | Bị chặn trước khi in |
| Dừng hồ sơ sau khi giữ số | Mục sổ chuyển hủy có căn cứ, số không tái sử dụng |
| In hỏng trước khi cấp | Ghi nhận phôi hỏng, thay phôi có duyệt, không thêm lần cấp |
| Cùng người học tốt nghiệp hai chương trình hợp lệ | Có thể có hai quyền cấp riêng, không chặn theo mỗi mã người học |
| Hồ sơ đã cấp bị đưa vào đợt mới để in lại | Bị chặn khỏi luồng cấp ban đầu; hướng sang đúng quy trình xử lý |
| Kết quả phúc khảo thay đổi trước khi cấp | Dừng hồ sơ, kiểm tra lại căn cứ và phê duyệt liên quan |
| Học phần được công nhận tín chỉ hợp lệ nhưng không có lớp nội bộ | Đọc căn cứ công nhận, không tự loại vì thiếu lớp học phần |
| Thay phiên bản chính sách khi đang xử lý đợt | Áp dụng điều khoản hiệu lực/chuyển tiếp được duyệt; không đổi hàng loạt ngầm |
| Đóng đợt khi một phôi chưa rõ tình trạng | Chưa đạt đối soát; không báo hoàn tất chỉ vì đã in đủ |

Các ca trên kiểm tra sự nhất quán của nghiệp vụ, chưa thay thế việc thẩm định quy định thực tế của cơ sở.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng một trường “mã bằng” cho số hiệu, số sổ và đợt | Không biết số nhận diện vật mang, lần ghi sổ hay nhóm công việc; thay phôi dễ mất dấu hồ sơ | Lưu các định danh riêng và quan hệ của chúng; tra B theo số sổ phải thấy cả A00813 cũ và A00815 cuối |
| Mỗi khoa hoặc đợt tự lấy số tiếp theo của cùng sổ | Hai yêu cầu đều thấy số cuối như nhau và phát sinh số trùng | Xác định chung phạm vi MH/DH/2027, giữ số nguyên vẹn và kiểm duy nhất; nghiệm thu bằng hai yêu cầu đồng thời |
| Gửi lại sau mất kết nối bằng một mã yêu cầu mới | Người dùng không biết lần trước đã giữ số, nên hệ thống hiểu thành thao tác mới | Giữ mã yêu cầu cho cùng thao tác, tra và trả kết quả đã có; đổi nội dung yêu cầu cần được phát hiện chứ không trả nhầm kết quả cũ |
| Xóa số hủy để lấp chỗ trống trong sổ | Tạo lại số đã có lịch sử, làm tra cứu cũ chỉ sai người | Giữ mục hủy, căn cứ và người duyệt; tăng số theo sổ, không theo số dòng còn hiển thị |
| In hỏng thì tạo hồ sơ cấp mới hoặc xóa phôi lỗi | Tăng giả số đã cấp và mất khả năng kiểm kê phôi | Khóa phôi hỏng, lưu lần in và gán thay có duyệt; cùng hồ sơ giữ số vào sổ theo chính sách MH |
| Chặn mọi lần cấp thứ hai chỉ bằng mã người học | Một người có hai quyền cấp hợp lệ cho hai chương trình bị từ chối nhầm | Đối chiếu quyền được cấp theo người, chương trình, căn cứ và loại nghiệp vụ; chặn cùng quyền trùng ở hai đợt |
| In xong hoặc giao bằng xong mới tính là đã cấp | Trộn các mốc nghiệp vụ, làm báo cáo và trạng thái không khớp sổ | Định nghĩa riêng in, ký, xác nhận cấp và bàn giao; dùng mốc ký/ghi sổ của VB-MH-2027.1 cho ví dụ, giữ biên nhận riêng |
| Đóng đợt vì hai người đã cấp dù phôi thứ ba chưa rõ | Chỉ đếm văn bằng mà bỏ chênh lệch kho và hồ sơ dừng | Đối soát từng dòng, mọi phôi nhận và mục giữ số; chưa giải thích xong thì chưa đạt điều kiện đóng |

## Bài thực hành

Các bài độc lập, cùng dùng chính sách MH giả lập; dữ kiện của một bài không cập nhật bộ đếm hoặc kết quả của bài khác.

### Bài 1. Khôi phục yêu cầu và thay phôi trước cấp

Vẫn dùng chính sách `VB-MH-2027.1`:

- Hai đợt D1 và D2 cùng thuộc sổ MH/DH/2027; số cuối đã ghi nhận là 00500.
- D1 gửi yêu cầu giữ số cho hồ sơ X. Kết nối bị gián đoạn sau khi hệ thống đã giữ 00501; người dùng chưa nhận kết quả.
- D2 giữ số thành công cho hồ sơ Y và nhận 00502.
- D1 gửi lại **cùng mã yêu cầu** của X.
- X được gán phôi A00900, nhưng phôi này in hỏng trước khi cấp; phôi thay thế hợp lệ là A00901.
- Y bị dừng trước khi in do căn cứ công nhận tốt nghiệp cần được điều chỉnh. Mục số đã giữ của Y được hủy theo thẩm quyền.
- X hoàn tất ký và xác nhận ghi sổ, chưa bàn giao cho người học.

Hãy xác định:

1. D1 gửi lại có nhận số mới không? Vì sao?
2. Số vào sổ và số hiệu cuối cùng của X là gì?
3. Số 00502 được xử lý thế nào? Số tiếp theo được cấp là bao nhiêu?
4. X có được tính là đã cấp không, dù chưa nhận bằng?
5. Những bằng chứng nào cần có để đóng hai đợt?

### Bài 2. Dừng hồ sơ rồi chuyển sang đợt sau

Ca độc lập: sổ MH/DH/2027 đã xác nhận số cuối 00610. Đợt D-P giữ 00611 cho P rồi phát hiện căn cứ cần xử lý; người có thẩm quyền duyệt hủy mục giữ, P chưa in hoặc cấp. Sau đó hồ sơ Q đủ căn cứ được duyệt và nhận số kế tiếp. Khi P được giải quyết ở đợt sau, P lại được duyệt đủ điều kiện; chưa có yêu cầu số nào khác sau Q. VB-MH-2027.1 không cho tái sử dụng số hủy.

Yêu cầu: lập bảng số cũ, số mới và trạng thái cho P/Q; chỉ ra số kế tiếp sau khi P nhận số mới. Nêu quan hệ lịch sử và điều kiện chống cấp trùng khi hồ sơ P được chuyển đợt, không xóa căn cứ xử lý lần đầu.

### Bài 3. Cùng người học nhưng khác quyền được cấp

Ca độc lập: SV-R có hai quyền cấp đã được xác nhận riêng: R-A cho chương trình A và R-B cho chương trình B. Cả hai là loại DH, đủ căn cứ, được duyệt trong hai đợt D-A và D-B; đều dùng sổ MH/DH/2027 có số cuối 00700. Yêu cầu của R-A được giữ thành công trước, rồi đến R-B. Một nhân viên ở D-C sau đó định tạo lại lần cấp ban đầu cho chính R-A, không có căn cứ về nghiệp vụ cấp khác.

Yêu cầu: xác định số cho R-A/R-B và số tiếp theo; đánh giá yêu cầu ở D-C. Nêu dữ liệu cần so để vừa không chặn nhầm R-B, vừa không cấp thêm số hoặc phôi cho cùng R-A. Không giả định hai chương trình là hai lớp của cùng một học phần.

### Bài 4. Thiết kế nghiệm thu đóng đợt và đối soát phôi

Ca độc lập: đợt D-UV được duyệt ba hồ sơ U, V, W; đã giữ lần lượt 00801, 00802, 00803 trong sổ MH/DH/2027. U đã cấp bằng phôi A01210; V in hỏng A01211, thay có duyệt bằng A01212 rồi đã cấp. W dừng trước in, chưa cấp; mục 00803 vẫn đang giữ, chưa có quyết định hủy. Phôi A01213 đang gán cho W nhưng chưa biết đang ở người xử lý hay đã trả kho. Đợt nhận đúng bốn phôi này; không có nghiệp vụ khác.

Yêu cầu: lập phương trình đối soát hồ sơ, mục sổ và phôi, nêu phần chưa đủ chứng cứ để đóng. Viết bốn tiêu chí Given–When–Then phủ yêu cầu lặp, phôi chưa rõ, việc hủy số W và xử lý sau khi kho xác nhận trả phôi; nêu điều kiện cuối cùng để được trình phê duyệt đóng đợt. Không tự coi “dừng” là “mục sổ đã hủy”.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Đối chiếu năm yêu cầu:

1. X vẫn dùng 00501. Cùng mã yêu cầu phải trả kết quả đã giữ, không tiêu thụ thêm số.
2. X có số vào sổ `MH/DH/2027/00501`, số hiệu `MH-DH-A00901`. A00900 giữ lịch sử in hỏng và không được tái gán.
3. 00502 giữ dấu vết hủy, không tái sử dụng; nếu chưa có yêu cầu nào khác thì số tiếp theo là 00503.
4. X đã cấp theo mốc chính sách MH, đồng thời đang ở trạng thái chưa bàn giao.
5. D1 cần đối soát mục sổ của X, hai phôi, hai lần in và xác nhận cấp; D2 cần căn cứ dừng/hủy của Y, tình trạng phôi nếu có, và giải thích hồ sơ chưa cấp. Mỗi đợt chỉ được đóng khi các đối soát thuộc phạm vi của mình đã hoàn tất.


**Bài 2.** Số 00611 của P giữ trạng thái hủy và liên kết lần xử lý ở D-P; không gán cho Q hoặc khôi phục để cấp cho P. Q nhận MH/DH/2027/00612. Khi P được duyệt lại, P nhận MH/DH/2027/00613; số tiếp theo là 00614 nếu chưa có yêu cầu khác. Giữ liên kết dòng đợt cũ/mới về cùng hồ sơ và quyền được cấp, cùng căn cứ hủy 00611; trước giữ số mới phải xác nhận lần cũ chưa cấp và không còn mục giữ hoạt động trùng. Có hai mục số trong lịch sử P không đồng nghĩa hai lần cấp.

**Bài 3.** R-A nhận MH/DH/2027/00701, R-B nhận MH/DH/2027/00702, số tiếp theo là 00703 theo thứ tự đã cho. D-C bị chặn trong luồng cấp ban đầu vì đang yêu cầu lại cùng R-A, không được tiêu thụ số hoặc gán thêm phôi. So người học, chương trình/văn bằng, căn cứ công nhận và loại nghiệp vụ với hồ sơ cấp hiện hữu; không so mỗi mã người học hoặc mỗi mã đợt. R-B là quyền cấp khác đã xác minh, nên không bị loại chỉ vì SV-R đã có R-A.

**Bài 4.** Hồ sơ: 3 được duyệt = 2 đã cấp + 1 dừng/chưa cấp. Mục sổ: 3 đã giữ = 2 đã xác nhận cấp + 1 còn giữ, chưa có mục hủy. Phôi: 4 nhận = 2 dùng cấp + 1 hỏng + 0 trả kho đã xác nhận + 1 chưa rõ; không được ghi phôi treo bằng 0. Các phương trình cân về số lượng nhưng vẫn chỉ ra W và phôi A01213 chưa được xử lý xong, nên chưa được đóng.

Bốn tiêu chí nghiệm thu mẫu:

1. **Given** U đã có kết quả xác nhận cấp cho cùng mã yêu cầu, **When** gửi lại đúng yêu cầu, **Then** trả cùng kết quả 00801/A01210 và không phát sinh lần cấp, số hoặc phân bổ phôi mới.
2. **Given** A01213 chưa rõ nơi giữ, **When** đề nghị đóng D-UV, **Then** không cho xác nhận hoàn tất đối soát và chỉ rõ đầu việc tìm/xác nhận phôi; số văn bằng đã cấp vẫn là 2.
3. **Given** W mới dừng nhưng 00803 còn giữ, **When** quyết định hủy mục số được phê duyệt đúng thẩm quyền, **Then** ghi hủy 00803 cùng lý do và người xử lý, không gán số đó cho hồ sơ khác; U/V không bị đổi trạng thái.
4. **Given** kho xác nhận nhận lại A01213 còn hợp lệ theo thủ tục và đã gỡ gán W, **When** đối soát lại sau hủy 00803, **Then** phôi là 4 = 2 dùng cấp + 1 hỏng + 1 trả kho, số là 3 = 2 cấp + 1 hủy; chỉ trình đóng khi mọi căn cứ dừng, hỏng, trả và kết quả từng dòng đã được xác minh. Bằng chứng kho chưa đủ thay cho việc phê duyệt đối soát của đợt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một giá trị số phôi và số hiệu trong ví dụ không làm hai khái niệm đồng nghĩa ở mọi cơ sở?
2. Phạm vi nào quyết định hai số vào sổ có trùng nhau không, và vì sao mã đợt không tự chia sổ?
3. Số hủy có làm sổ sai tính liên tục không? Vì sao không được lấp chỗ trống?
4. Tại sao một lần in hỏng không phải một lần cấp mới?
5. Một văn bằng đã ký và xác nhận ghi sổ nhưng chưa được người học nhận cần được phản ánh ra sao?
6. Báo cáo đếm theo ngày tạo đợt có luôn trả đúng số văn bằng cấp trong tháng không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Đó là quan hệ do VB-MH-2027.1 chọn cho loại DH; nơi khác có số hiệu độc lập hoặc hình thức điện tử. Phải lưu đúng ngữ nghĩa và quan hệ của từng định danh, không suy quy tắc từ việc chuỗi đang giống nhau.
2. Cần cùng sổ và bộ phạm vi được chính sách quy định, như MH/DH/2027. Hai khoa hoặc đợt trong cùng sổ vẫn có thể tranh cùng số; chỉ khác mã đợt không làm số trùng trở nên hợp lệ.
3. Sổ phải giải thích được thứ tự và mọi mục đã phát sinh, gồm hủy. Dùng lại số hủy sẽ phá quan hệ giữa số và hồ sơ lịch sử; giữ dấu hủy mới là cách đối soát, không phải lỗi cần xóa.
4. Lần in là thao tác trên một phôi; cùng hồ sơ có thể thay phôi trước cấp nhưng vẫn giữ quyền cấp và mục sổ theo chính sách. Chỉ đếm các lần xác nhận cấp có căn cứ, không đếm mỗi lần in.
5. Theo dữ kiện MH, nó là đã cấp và chưa bàn giao. Giữ hai trạng thái, mốc và bằng chứng riêng giúp không làm báo cáo cấp sai hoặc báo người học đã nhận khi chưa có biên nhận.
6. Không. Ngày tạo đợt có thể khác ngày xác nhận cấp từng dòng; phải định nghĩa mốc đo, lọc theo mốc đó và giữ thời điểm chốt. Cũng cần phân biệt lịch sử tại mốc báo cáo với tình trạng hiện tại sau điều chỉnh.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ tách số hiệu, số vào sổ, mã đợt, mã hồ sơ và căn cứ tốt nghiệp.
- [ ] Chính sách và phạm vi sổ được xác nhận cho đúng cơ sở, loại văn bằng và mốc áp dụng.
- [ ] Mỗi quyền cấp truy về đúng người học, chương trình, khóa và căn cứ công nhận, không chặn chỉ theo mã người học.
- [ ] Hai yêu cầu đồng thời trong cùng sổ không nhận một số vào sổ.
- [ ] Gửi lại cùng mã yêu cầu và nội dung trả đúng kết quả đã có, không tiêu thụ số hoặc tạo lần cấp mới.
- [ ] Số đã giữ bị hủy còn lý do, chủ xử lý và hồ sơ liên quan; không bị tái sử dụng.
- [ ] Phôi đúng loại và còn hợp lệ, không đang gán cho hồ sơ khác; lịch sử thay phôi không bị ghi đè.
- [ ] In hỏng giữ lần in và phôi hỏng, thay phôi có duyệt không nhân đôi hồ sơ cấp.
- [ ] Mốc đã in, đã ký, đã cấp và bàn giao có định nghĩa và bằng chứng riêng.
- [ ] Đối soát được từng hồ sơ, mục sổ và mọi phôi đã nhận, kể cả chênh lệch chưa xử lý.
- [ ] Thay đổi căn cứ trước/sau cấp đi đúng luồng thẩm quyền, không xóa lịch sử hoặc hủy toàn đợt để che một hồ sơ.
- [ ] Báo cáo dùng đúng mốc nghiệp vụ, tra cứu chỉ chia sẻ thông tin được phép theo nhiệm vụ.

## 14. Kết luận

Số hiệu nhận diện văn bằng theo chính sách; số vào sổ nhận diện lần ghi nhận cấp trong một sổ; đợt cấp tổ chức công việc cho nhiều hồ sơ. Mối liên hệ giữa chúng phải được lưu rõ thay vì ghép thành một mã duy nhất.

Một thiết kế đáng tin cậy giữ được số đã hủy, lịch sử thay phôi, căn cứ tốt nghiệp và phiên bản chính sách. Nó cũng phân biệt được đã in, đã ký, đã cấp và đã bàn giao. Nhờ vậy, cơ sở có thể giải thích từng số, từng phôi và từng lần cấp, kể cả khi có học lại, phúc khảo, công nhận tín chỉ hoặc điều chỉnh sau này.

## Tài liệu tham khảo

Những nguồn dưới đây dùng để kiểm tra khung quản lý và thiết kế dấu vết. VB-MH-2027.1, cách đánh số theo năm, việc không dùng lại số hủy và cách thay phôi là giả định của bài, không phải kết luận áp dụng chung. Khi triển khai cần đối chiếu bản có hiệu lực, điều khoản chuyển tiếp và quy định của cơ sở.

1. **Bộ Giáo dục và Đào tạo, Thông tư 10/2026/TT-BGDĐT, Quy chế văn bằng, chứng chỉ.** Tra phạm vi quản lý, cấp, hồ sơ và xử lý văn bằng/chứng chỉ trước khi chốt chính sách sổ, số hiệu và quyền xử lý phôi của cơ sở; không lấy thao tác in làm mặc định của mốc cấp. [Trang văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=217140&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra căn cứ đào tạo, công nhận kết quả và tốt nghiệp để phân biệt quyền được đưa vào cấp với danh sách xử lý của đợt; kiểm tra quy chế cụ thể cho chương trình và khóa liên quan. [Trang văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
3. **W3C, PROV-Overview.** Tra mô hình nguồn gốc dữ liệu, hoạt động và người chịu trách nhiệm để phân tích quan hệ giữa hồ sơ, mục sổ, lần in, phôi và bản điều chỉnh; đây là nguồn tham khảo về dấu vết, không đặt ra thẩm quyền cấp văn bằng hoặc bắt buộc dùng công nghệ cụ thể. [Tổng quan PROV của W3C](https://www.w3.org/TR/prov-overview/).
