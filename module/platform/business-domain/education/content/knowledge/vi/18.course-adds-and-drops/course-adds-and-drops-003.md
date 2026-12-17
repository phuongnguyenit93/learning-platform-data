# Hủy đăng ký trước khi bắt đầu giảng dạy

> **Trọng tâm bài học:** Xác định quyền hủy một lần đăng ký cụ thể trước giảng dạy và kiểm chứng tác động đến tín chỉ, suất học, danh sách chờ và học phí. **Nguyên tắc cốt lõi:** Quyết định phải dùng đúng chương trình theo khóa, cơ sở và phiên bản chính sách tại mốc xét; một lần hủy chỉ giải phóng một suất và không xóa lịch sử học vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định đúng lần đăng ký được hủy, mốc bắt đầu giảng dạy và chính sách áp dụng.
- Phân biệt hủy trước giảng dạy với rút học phần sau khi đã học, chuyển lớp, hủy lớp và xóa dữ liệu sai.
- Phân tích tác động đến chỗ học, danh sách chờ, học phần học kèm, học phí và kế hoạch học tập.
- Đặc tả kết quả nhất quán khi hai yêu cầu tranh nhau, yêu cầu lặp hoặc các hệ thống cập nhật chậm.

## 1. Phạm vi

Hủy đăng ký trước khi bắt đầu giảng dạy là nghiệp vụ kết thúc một **lần đăng ký vào lớp học phần** khi người học chưa bước vào giai đoạn học của lớp đó, theo điều kiện và thời hạn do cơ sở đào tạo quy định. Kết quả không chỉ là bỏ một dòng khỏi thời khóa biểu: hệ thống phải giải phóng đúng suất học, cập nhật khối lượng học tập, xử lý nghĩa vụ học phí và giữ được lịch sử quyết định.

Các tên cơ sở, mã chương trình, mức tiền và thời hạn dưới đây là **dữ liệu minh họa**, không phải quy chế chung của các trường. Khi áp dụng thực tế, phải thay bằng chính sách đã được cơ sở đào tạo phê duyệt và xác định rõ phiên bản có hiệu lực. Bài tập trung vào nghiệp vụ giáo dục, không trình bày lại các kỹ thuật BA cơ bản.

## 2. Hủy cái gì: học phần không phải là lần đăng ký

| Khái niệm | Ý nghĩa trong nghiệp vụ hủy | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục hoặc chương trình; không bị xóa khi một sinh viên hủy học | CSDL201, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một lần tổ chức giảng dạy của học phần, có lịch, giảng viên, sức chứa và thời điểm bắt đầu riêng | CSDL201-A |
| Kỳ học | Khung thời gian đào tạo và đăng ký; không thay thế lịch thực tế của từng lớp | HK2 năm học 2026–2027 |
| Lần đăng ký | Quan hệ có định danh giữa một người học và một lớp học phần, kèm trạng thái và lịch sử | DK-1042 của SV-026 |
| Lần học/học lại | Phân loại việc học theo kết quả trước đó và chính sách chương trình; không đồng nhất với số lần gửi yêu cầu đăng ký | Đăng ký học lại CSDL201 |
| Lần thi | Một lần dự thi/đánh giá được quản lý riêng; hủy đăng ký chưa học không mặc nhiên tạo một lần thi trượt | Lần thi cuối kỳ của một lần học trước |
| Yêu cầu hủy | Giao dịch xin thay đổi trạng thái một lần đăng ký; có thể bị từ chối hoặc cần phê duyệt | YCH-3008 nhắm đến DK-1042 |

Định danh đích nên là `registrationId`, không chỉ gồm mã sinh viên và mã học phần. Cùng một học phần có thể có nhiều lớp, nhiều kỳ hoặc lịch sử học lại. Hủy nhầm lần đăng ký cũ sẽ làm sai cả lịch học lẫn hồ sơ kết quả.

Một lần đăng ký đã hủy vẫn tồn tại trong lịch sử. Nếu sinh viên đăng ký lại sau đó và còn đủ điều kiện, cơ sở có thể tạo một lần đăng ký mới, liên kết với lần trước để truy vết. Không tự phục hồi bản cũ hoặc tăng số lần thi chỉ vì sinh viên từng hủy.

### Các nghiệp vụ dễ bị nhầm

- **Hủy trước giảng dạy:** xử lý theo chính sách hủy và hạn dành cho lớp chưa học.
- **Rút học phần:** thường áp dụng ở giai đoạn khác, có thể có ký hiệu học vụ hoặc nghĩa vụ tài chính khác; phải dùng quy trình tương ứng của cơ sở.
- **Chuyển lớp:** cần bảo đảm quyền lợi ở lớp đích; nếu chỉ hủy lớp nguồn trước, sinh viên có thể mất cả hai chỗ.
- **Cơ sở hủy lớp:** là quyết định tổ chức đào tạo, thường ảnh hưởng nhiều sinh viên và có cách bố trí thay thế riêng.
- **Sửa đăng ký sai do vận hành:** cần quyền sửa sai và căn cứ riêng; không giả lập thành sinh viên tự hủy để che mất nguyên nhân.

## 3. Xác định “trước khi bắt đầu” bằng chính sách có phiên bản

Một lớp có thể bắt đầu sau ngày khai giảng học kỳ, hoặc bắt đầu bằng buổi trực tuyến, thực hành, thực tập. Vì vậy, không nên dùng duy nhất ngày bắt đầu kỳ học để quyết định được hủy.

Hồ sơ chính sách cần trả lời ít nhất:

| Nội dung | Câu hỏi phải chốt |
|---|---|
| Phạm vi | Cơ sở nào, bậc/hệ đào tạo nào, khóa nào, chương trình nào và kỳ nào được áp dụng? |
| Phiên bản | Mã chính sách, phiên bản, thời gian hiệu lực và quy tắc chuyển tiếp là gì? |
| Mốc bắt đầu | Dùng buổi giảng dạy đầu tiên đã phê duyệt, buổi định hướng hay một mốc khác? |
| Hạn hủy | Đến trước ngày bắt đầu hay một hạn riêng sớm hơn? Có tính giờ, múi giờ và ngày nghỉ không? |
| Dấu thời gian quyết định | Dùng lúc nhận yêu cầu, lúc phê duyệt hay lúc hoàn tất giao dịch? |
| Người có quyền | Sinh viên tự hủy, cố vấn đề nghị hay phòng đào tạo phê duyệt? |
| Học vụ | Hủy có làm vi phạm số tín chỉ tối thiểu, gói học kèm hay điều kiện tài trợ không? |
| Tài chính | Giảm nghĩa vụ bao nhiêu, có phí không, khoản đã nộp được giữ số dư hay hoàn tiền? |
| Ngoại lệ | Ai quyết định, cần căn cứ nào và có ảnh hưởng hồi tố không? |

Chương trình áp dụng cho khóa cũng phải được xác định rõ. Cùng một cặp học phần có thể là học kèm ở chương trình khóa này nhưng không có ràng buộc đó ở khóa khác. Không lấy chương trình mới nhất thay cho chương trình đang áp dụng cho sinh viên.

### Bộ chính sách minh họa xuyên suốt

Giả sử cơ sở đào tạo **Minh An** có chính sách `MA-DK-2027.1`, áp dụng cho chương trình `CNTT-2026`, khóa `K26`, HK2 năm học 2026–2027:

1. Sinh viên được tự hủy lần đăng ký đang hiệu lực nếu giao dịch hoàn tất **trước** hạn hủy của lớp và trước buổi giảng dạy đầu tiên đã phê duyệt.
2. Mọi mốc được lưu theo thời gian chuẩn và hiển thị theo múi giờ `Asia/Ho_Chi_Minh`. Đúng thời điểm hạn hủy là đã hết hạn.
3. Hạn hủy của CSDL201-A là **14/02/2027 lúc 17:00**; buổi đầu là **15/02/2027 lúc 08:00**.
4. Hủy hợp lệ không ghi điểm, không tạo lần thi và không tính là một lần học không đạt.
5. Học phí tính theo tín chỉ của lớp được điều chỉnh giảm toàn bộ khi hủy hợp lệ; việc trả tiền thực tế là một quy trình riêng.
6. Suất được giải phóng chỉ dành để cấp cho người đủ điều kiện theo thứ tự danh sách chờ. Lời mời có giữ chỗ trong 30 phút, nhưng không vượt quá hạn đăng ký của lớp.
7. Trong ví dụ này, học phần học kèm đang hiệu lực không được để mất quan hệ bắt buộc. Nếu không có ngoại lệ hoặc kết quả tương đương đã được công nhận, phải hủy theo gói được phép hoặc từ chối yêu cầu đơn lẻ.

Đây là các giả định để phân tích, không phải giá trị mặc định cho sản phẩm. Một cơ sở khác có thể dùng mốc nhận yêu cầu, yêu cầu phê duyệt trước hạn hoặc có cách tính học phí khác.

Nếu lịch giảng dạy đổi, cần biết lịch nào đã được phê duyệt và phiên bản nào được dùng khi quyết định. Không được âm thầm sửa lịch rồi diễn giải một yêu cầu đã hoàn tất thành quá hạn. Việc xét lại phải qua quy trình có căn cứ, thẩm quyền và lịch sử riêng.

## 4. Dữ liệu cần có trước khi nhận yêu cầu

Không cần đọc toàn bộ hồ sơ sinh viên. Những dữ liệu phục vụ quyết định gồm:

- Định danh cơ sở, sinh viên, kỳ học, lớp học phần và lần đăng ký đích.
- Trạng thái hiện tại và phiên bản cập nhật của lần đăng ký.
- Chương trình áp dụng cho khóa, quy tắc học vụ liên quan và chính sách hủy có phiên bản.
- Hạn hủy, mốc bắt đầu lớp, phiên bản lịch và dấu thời gian của hệ thống.
- Khối lượng đăng ký hiện tại; các học phần học kèm hoặc điều kiện phụ thuộc trực tiếp.
- Các kết quả đã đạt, tín chỉ tương đương đã được **công nhận**, nếu chúng được dùng để giải phóng ràng buộc.
- Khoản học phí gắn với lần đăng ký, các điều chỉnh trước đó và phần tiền đã phân bổ.
- Sức chứa, số suất đã xác nhận, số suất đang giữ và danh sách chờ liên quan.

Một hồ sơ công nhận tín chỉ đang chờ duyệt không có cùng giá trị với kết quả đã công nhận. Tương tự, việc sinh viên đang phúc khảo một điểm cũ không tự biến điểm đó thành đạt. Chỉ dùng kết quả có hiệu lực tại thời điểm xét, theo chính sách áp dụng.

Giao diện xác nhận nên hiển thị rõ tên học phần, mã lớp, kỳ học, số tín chỉ, hạn hủy và tác động dự kiến. Nhãn “Hủy môn” quá chung chung không giúp sinh viên biết mình đang hủy lớp nào hoặc khoản tiền nào.

## 5. Luồng nghiệp vụ chuẩn

```mermaid
flowchart TD
    A["Nhận yêu cầu và xác định lần đăng ký"] --> B{"Đúng chủ thể và trạng thái?"}
    B -->|Không| R["Từ chối hoặc trả biên nhận đã có"]
    B -->|Có| C["Lấy chính sách, lịch lớp và quan hệ học vụ có phiên bản"]
    C --> D["Xem trước tác động và lấy xác nhận đúng phạm vi"]
    D --> E{"Còn hạn và thỏa điều kiện tại lúc quyết định?"}
    E -->|Không| F["Từ chối hoặc yêu cầu xác nhận lại nếu tác động đã đổi"]
    E -->|Có| G["Lưu hủy, giảm khối lượng và giải phóng đúng một suất"]
    G --> H["Trả biên nhận hủy học vụ"]
    G --> I["Gửi điều chỉnh học phí, lịch và LMS; theo dõi đối soát"]
    G --> J["Xét lại điều kiện người chờ theo thứ tự"]
    J --> K{"Có người hợp lệ và còn hạn nhận đăng ký?"}
    K -->|Có| L["Giữ một suất và cấp lời mời có hạn"]
    K -->|Không| M["Chưa cấp lại suất"]
```

Sơ đồ tách kết quả hủy học vụ khỏi đồng bộ tài chính và việc cấp lời mời. Nút xét lại dùng thời điểm quyết định, không dùng thời điểm mở màn hình; nếu đăng ký đã hủy, nhánh trả biên nhận không lặp tác động.

### Bước 1: Xác định đúng người yêu cầu và đúng lần đăng ký

Sinh viên chỉ thao tác trên lần đăng ký của mình. Cán bộ thao tác thay phải có quyền theo cơ sở, phạm vi đào tạo và loại nghiệp vụ; hệ thống lưu cả người thực hiện lẫn người học bị tác động.

Nếu trạng thái đã hủy, trả về kết quả hiện có thay vì tạo thêm một lần hủy. Nếu lần đăng ký đã chuyển sang trạng thái học hoặc bị thay đổi bởi nghiệp vụ khác, đánh giá lại theo luồng phù hợp, không dùng dữ liệu cũ trên màn hình.

### Bước 2: Kiểm tra điều kiện và trình bày tác động

Kiểm tra thời hạn, trạng thái, chương trình áp dụng và các ràng buộc học vụ. Cho sinh viên biết:

- Sau hủy còn bao nhiêu tín chỉ trong kỳ.
- Có cần hủy kèm một đăng ký khác hay xin phê duyệt không.
- Học phí được điều chỉnh dự kiến bao nhiêu; khoản đã đóng sẽ được xử lý theo cách nào.
- Suất học có thể được chuyển cho người khác và không được bảo đảm khi muốn đăng ký lại.

Bản xem trước chỉ là kết quả tạm tính. Nó không giữ nguyên quyền hủy nếu sinh viên để màn hình mở qua thời hạn.

### Bước 3: Xác nhận và xét lại tại thời điểm quyết định

Khi sinh viên xác nhận, kiểm tra lại các điều kiện có thể vừa thay đổi: thời gian, trạng thái đăng ký, lịch lớp, kết quả công nhận và quan hệ học kèm. Theo chính sách minh họa, giao dịch phải hoàn tất trước hạn.

Nếu dữ liệu thay đổi làm kết quả khác bản xem trước, giải thích thay đổi và yêu cầu xác nhận lại khi cần. Không im lặng hủy thêm học phần ngoài phạm vi người học đã chọn.

### Bước 4: Ghi nhận hủy và giải phóng suất đúng một lần

Kết quả cốt lõi phải nhất quán:

- Lần đăng ký chuyển sang `CANCELLED_PRE_START`.
- Suất của lần đăng ký này không còn tính là một suất học đang hiệu lực.
- Khối lượng học tập được tính lại theo trạng thái mới.
- Lưu sự kiện hủy để những hệ thống liên quan cập nhật được.
- Lưu căn cứ và phiên bản chính sách đã dùng.

Nếu cần hủy cả gói học kèm, chỉ báo thành công khi toàn bộ gói được xử lý theo quy tắc đã chốt. Không để sinh viên mất một đăng ký nhưng vẫn bị giữ ở đăng ký phụ thuộc không hợp lệ.

### Bước 5: Cập nhật tài chính và các hệ thống liên quan

Chuyển yêu cầu điều chỉnh sang quản lý học phí; cập nhật thời khóa biểu, danh sách lớp, quyền học trên LMS và danh sách dự kiến phục vụ thi nếu đã tạo trước.

Những hệ thống này có thể không hoàn tất cùng lúc. Vì vậy phải phân biệt:

- **Hủy học vụ đã hoàn tất.**
- **Điều chỉnh học phí đang xử lý hoặc đã hoàn tất.**
- **Hoàn tiền chưa yêu cầu, đang xử lý hoặc đã hoàn tất.**

Một lỗi gửi email không được làm suất học xuất hiện trở lại. Một lỗi cập nhật học phí phải được theo dõi và xử lý lại, không được che bằng thông báo chung “Hủy thất bại” khi lần đăng ký thực tế đã hủy.

### Bước 6: Trả biên nhận và cập nhật danh sách chờ

Biên nhận gồm mã yêu cầu, lần đăng ký, thời điểm quyết định, trạng thái cuối, tác động học phí và việc còn chờ xử lý. Chỉ thông báo thành công sau khi kết quả hủy cốt lõi được lưu bền vững.

Người trong danh sách chờ nhận lời mời qua luồng riêng. Hủy của sinh viên A thành công không đồng nghĩa sinh viên B đã đăng ký thành công.

## 6. Trạng thái và bất biến nghiệp vụ

Không nên ghép trạng thái yêu cầu, trạng thái đăng ký và trạng thái tài chính thành một nhãn duy nhất.

| Đối tượng | Trạng thái minh họa | Diễn giải |
|---|---|---|
| Yêu cầu hủy | RECEIVED | Đã nhận, chưa có quyết định |
| Yêu cầu hủy | PENDING_APPROVAL | Chính sách yêu cầu người có thẩm quyền quyết định |
| Yêu cầu hủy | REJECTED | Không được hủy, lần đăng ký chưa đổi vì yêu cầu này |
| Yêu cầu hủy | COMPLETED | Đã ghi nhận hủy học vụ |
| Lần đăng ký | CONFIRMED | Đang có hiệu lực, chiếm một suất |
| Lần đăng ký | CANCELLED_PRE_START | Đã hủy trước giảng dạy theo chính sách |
| Điều chỉnh học phí | PENDING / POSTED / NEEDS_REVIEW | Tiến trình tài chính độc lập |
| Lời mời danh sách chờ | OFFERED / ACCEPTED / EXPIRED | Tiến trình phân bổ suất độc lập |

Các bất biến cần giữ:

1. Một lần đăng ký chỉ giải phóng một suất, dù nhận nhiều yêu cầu hủy.
2. Không có hai người sở hữu cùng một suất cuối; tổng suất đã xác nhận và suất đang giữ không vượt sức chứa theo chính sách.
3. Yêu cầu bị từ chối không làm thay đổi điểm, học phí hoặc suất học.
4. Hủy không xóa lịch sử đăng ký, điểm cũ, lần thi cũ hoặc hồ sơ phúc khảo của lần học khác.
5. Điều chỉnh tài chính không được ghi lặp cho cùng một quyết định hủy.
6. Chỉ các đăng ký còn hiệu lực mới được dùng cho kiểm tra lịch và khối lượng đăng ký, theo trạng thái nghiệp vụ đã thống nhất.
7. Không phát sinh một đăng ký thay thế chỉ vì có suất trống; người mới vẫn phải qua điều kiện của chính họ.

Tên trạng thái là ví dụ. Điều quan trọng là ý nghĩa và các chuyển đổi được cơ sở xác nhận, không phải bắt buộc dùng đúng chuỗi ký tự này.

## 7. Quyết định hủy: không chỉ có thời hạn

| Tình huống | Kết quả theo bộ chính sách minh họa | Giải thích cần trả cho người học |
|---|---|---|
| CONFIRMED, còn hạn, không vướng ràng buộc | Cho phép hủy | Nêu tín chỉ còn lại và tác động học phí |
| Trước buổi đầu nhưng đã qua hạn hủy | Từ chối tự hủy | Chưa học không có nghĩa là còn quyền tự hủy |
| Đúng 17:00 ngày 14/02 với CSDL201-A | Từ chối tự hủy | Mốc giới hạn không bao gồm thời điểm bằng hạn |
| Màn hình mở trước hạn, xác nhận sau hạn | Từ chối tự hủy | Dùng dấu thời gian quyết định của hệ thống |
| Lần đăng ký đã hủy | Trả kết quả đã hủy | Không giải phóng thêm suất hoặc giảm thêm học phí |
| Hủy làm mất học phần học kèm bắt buộc | Từ chối đơn lẻ hoặc chuyển luồng hủy gói được phép | Chỉ rõ đăng ký liên quan và lựa chọn hợp lệ |
| Hồ sơ công nhận tín chỉ đang chờ duyệt | Không coi như đã có tín chỉ thay thế | Chờ kết quả hoặc theo quy trình ngoại lệ |
| Học phí còn nợ | Xét theo quy tắc của MA-DK-2027.1, không tự suy ra bị cấm | Trong ví dụ, nợ không phải điều kiện chặn hủy |
| Lớp đã bắt đầu theo mốc chính thức | Không dùng luồng hủy trước giảng dạy | Hướng đến nghiệp vụ học vụ tương ứng |
| Cán bộ xin xử lý ngoại lệ | Chờ quyết định có thẩm quyền | Không tự lùi ngày hoặc giả mạo thời điểm yêu cầu |

Số tín chỉ tối thiểu, học bổng, cam kết tài trợ và điều kiện visa có thể tạo cảnh báo hoặc chặn giao dịch tùy cơ sở. Không tự thêm điều kiện từ hệ thống khác vào luồng hủy. Cần phân biệt rõ **cảnh báo để sinh viên cân nhắc** với **điều kiện bắt buộc phải thỏa**.

## 8. Những tương tác học vụ quan trọng

### 8.1. Điều kiện tiên quyết và học kèm

Điều kiện tiên quyết thường được xét từ kết quả học tập có hiệu lực; điều kiện học kèm có thể dựa vào một đăng ký đang hiệu lực. Hai loại này không được xử lý giống nhau.

Giả sử chương trình CNTT-2026 quy định TH201 phải học kèm CSDL201 nếu chưa có kết quả tương đương được công nhận. SV-026 đang đăng ký cả hai. Nếu hủy CSDL201-A:

- Khi chưa có tín chỉ tương đương: không được để TH201 tồn tại trong trạng thái vi phạm quy tắc của ví dụ.
- Khi đã có quyết định công nhận tương đương hợp lệ cho CSDL201: quan hệ bắt buộc có thể được thỏa bởi kết quả đó, nếu chương trình cho phép.
- Khi mới nộp hồ sơ công nhận: chưa được xem là đã thỏa.
- Nếu sinh viên chỉ xác nhận hủy CSDL201, không tự hủy TH201. Cần đưa ra phương án hủy gói hoặc xin ngoại lệ theo chính sách.

Việc hủy một đăng ký tương lai không làm mất một điểm đạt cũ đang có hiệu lực. Ngược lại, không được dùng điểm dự kiến của đăng ký vừa hủy để chứng minh điều kiện tiên quyết cho một học phần khác.

### 8.2. Học lại và phúc khảo

Sinh viên có thể đăng ký học lại vì kết quả cũ chưa đạt, sau đó kết quả phúc khảo được công bố là đạt trước khi lớp học lại bắt đầu. Quy trình cần:

1. Xác minh quyết định phúc khảo đã có hiệu lực và thuộc đúng lần thi/lần học cũ.
2. Xét quyền hủy lần đăng ký học lại theo chính sách hủy, không mặc định được miễn mọi hạn.
3. Giữ nguyên lịch sử thi, điểm cũ và quyết định điều chỉnh điểm.
4. Không tạo thêm một lần không đạt từ việc hủy trước giảng dạy.

Nếu kết quả phúc khảo đến sau hạn tự hủy, hồ sơ có thể đi qua quy trình ngoại lệ nếu cơ sở cho phép. Không sửa thời gian hủy để làm cho giao dịch có vẻ đúng hạn.

### 8.3. Trùng lịch và chuyển lớp

Khi hủy có hiệu lực, các buổi của lớp không còn chặn lịch đăng ký mới của sinh viên. Tuy nhiên, hệ thống kiểm tra trùng lịch phải đọc trạng thái mới nhất, không chỉ dựa vào thời khóa biểu đã lưu tạm trên màn hình.

Nếu mục tiêu thật sự là đổi sang lớp khác, dùng luồng chuyển lớp hoặc mô tả rõ rủi ro. Hủy CSDL201-A rồi tìm CSDL201-B không bảo đảm B còn chỗ, không trùng lịch hoặc còn trong hạn đăng ký.

## 9. Suất cuối và danh sách chờ

Giả sử CSDL201-A có sức chứa 40, đang đủ 40 đăng ký có hiệu lực. SV-026 hủy và hai người khác cùng muốn lấy suất vừa trống.

Trình tự đúng về nghiệp vụ:

1. Hủy của SV-026 hoàn tất; số đăng ký có hiệu lực giảm từ 40 xuống 39.
2. Nếu có danh sách chờ được ưu tiên, luồng phân bổ xem xét người đứng đầu còn đủ điều kiện.
3. Khi cấp lời mời có giữ chỗ, một suất được ghi nhận là đang giữ. Lúc này 39 suất xác nhận cộng 1 suất giữ đã đủ 40.
4. Người nhận lời mời xác nhận trong hạn; suất giữ chuyển thành đăng ký hiệu lực mà không tăng tổng vượt 40.
5. Nếu từ chối, hết hạn hoặc không còn đủ điều kiện, xử lý suất theo chính sách và xét người kế tiếp.

Người trong danh sách chờ phải được kiểm tra lại chương trình theo khóa, điều kiện tiên quyết, trùng lịch, giới hạn tín chỉ và quyền đăng ký. Đủ điều kiện lúc vào hàng chờ không bảo đảm đủ điều kiện lúc nhận suất.

Các tình huống cần chốt:

- Yêu cầu hủy lặp không được tạo hai lời mời cho một suất.
- Nếu lời mời đã được cấp, người vừa hủy không được tự lấy lại chỗ bằng nút “Hoàn tác”.
- Nếu không còn thời gian nhận đăng ký mới, việc hủy vẫn có thể hợp lệ nhưng suất không nhất thiết được cấp lại.
- Nếu lời mời hết hạn đồng thời người học xác nhận, phải có một kết quả duy nhất dựa trên mốc và trạng thái chính thức.
- Nếu cơ sở cho phép tăng sĩ số, đó là quyết định sức chứa có thẩm quyền, không phải cách chữa lỗi tranh suất.

## 10. Học phí: giảm nghĩa vụ khác với hoàn tiền

Không xóa hóa đơn hoặc khoản thu đã ghi nhận chỉ để làm số dư trông đúng. Cần lưu bút toán điều chỉnh hoặc chứng từ tương đương theo mô hình tài chính của cơ sở, liên kết với quyết định hủy.

### Ví dụ tài chính

CSDL201-A có 3 tín chỉ, đơn giá minh họa 900.000 đồng/tín chỉ:

| Khoản | Số tiền |
|---|---:|
| Học phí đã ghi nhận cho lần đăng ký | 2.700.000 đồng |
| Tiền sinh viên đã nộp và được phân bổ cho khoản này | 1.500.000 đồng |
| Còn phải nộp trước hủy | 1.200.000 đồng |
| Điều chỉnh giảm do hủy hợp lệ | 2.700.000 đồng |
| Nghĩa vụ còn lại của chính lần đăng ký sau điều chỉnh | 0 đồng |
| Tiền đã nộp cần xử lý lại phân bổ | 1.500.000 đồng |

Theo giả định không có khoản khác, sinh viên có 1.500.000 đồng số dư có, chứ không phải tự động nhận 2.700.000 đồng hoàn tiền. Cơ sở có thể cho chuyển sang nghĩa vụ khác hoặc hoàn theo quy trình riêng. Nếu có học bổng hoặc bên tài trợ thanh toán, còn cần xác định chủ thể có quyền nhận tiền.

Những điểm phải liên kết rõ:

- Dùng đơn giá và khoản phải thu đã áp dụng cho lần đăng ký, không lấy bảng giá mới nhất tùy tiện.
- Phí cố định của kỳ học không tự giảm theo số tín chỉ, trừ khi chính sách quy định.
- Một lần hủy chỉ có một tác động giảm nghĩa vụ hợp lệ; gửi lại sự kiện không được nhân đôi số tiền giảm.
- Nếu đăng ký tính học phí theo gói, không lấy công thức số tín chỉ nhân đơn giá của ví dụ để áp dụng.
- Lỗi điều chỉnh phải có trạng thái, người phụ trách và khả năng xử lý lại. Sinh viên không nên bị nhắc nợ cho khoản đã được xác nhận cần giảm mà không có thông tin giải thích.

Thông báo tốt: “Đã hủy DK-1042. Điều chỉnh giảm dự kiến 2.700.000 đồng đang được xử lý. Khoản đã nộp sẽ được đối soát riêng.”

Thông báo không phù hợp: “Đã hoàn tiền” khi mới chỉ gửi yêu cầu điều chỉnh.

## 11. Yêu cầu lặp, xử lý đồng thời và khôi phục lỗi

### 11.1. Sinh viên bấm nhiều lần

Mỗi yêu cầu có mã nhận diện duy nhất. Khi cùng mã và cùng nội dung được gửi lại, hệ thống trả lại kết quả trước đó. Nếu cùng mã nhưng nhắm tới lần đăng ký khác, không coi là một yêu cầu hợp lệ giống nhau.

Ngay cả khi hai yêu cầu có mã khác nhau cùng nhắm tới DK-1042, chỉ một chuyển đổi từ CONFIRMED sang CANCELLED_PRE_START được thành công. Yêu cầu còn lại nhận kết quả “đã hủy” kèm tham chiếu hiện có.

### 11.2. Mất kết nối sau khi bấm xác nhận

Không suy luận “không nhận được thông báo” thành “chưa hủy”. Cho phép tra cứu bằng mã yêu cầu hoặc lần đăng ký. Nếu quyết định đã lưu, trả biên nhận thay vì làm lại tác động suất học và tài chính.

### 11.3. Hủy đồng thời với thay đổi khác

Nếu phòng đào tạo đổi lịch, một giao dịch chuyển lớp đang xử lý hoặc kết quả công nhận vừa có hiệu lực, quyết định phải dùng tập dữ liệu có phiên bản nhất quán. Khi không bảo đảm được, dừng yêu cầu và yêu cầu tải lại thay vì dựa vào bản xem trước đã cũ.

### 11.4. Hệ thống bên nhận tạm thời lỗi

Sự kiện “đăng ký đã hủy trước giảng dạy” cần có định danh riêng để bên học phí, LMS và thời khóa biểu xử lý lặp an toàn. Chỉ ghi nhận đã gửi không có nghĩa là bên nhận đã hoàn tất.

Cần có đối soát, chẳng hạn:

- Đăng ký đã hủy nhưng vẫn nằm trong danh sách học chính thức.
- Đã hủy nhưng chưa có điều chỉnh học phí sau thời hạn xử lý nội bộ.
- Suất đã giải phóng nhưng có nhiều lời mời giữ chỗ cùng chiếm suất đó.
- Thời khóa biểu cá nhân còn hiện lớp đã hủy.
- LMS chưa thu hồi quyền phù hợp sau thời gian đồng bộ cho phép.

Khôi phục lỗi là đưa các hệ thống về đúng quyết định đã có, không tự đăng ký lại hoặc tự xóa lịch sử.

## 12. Dấu vết quyết định và quyền truy cập

Biên bản nghiệp vụ nên lưu:

| Nhóm | Dữ liệu cần lưu |
|---|---|
| Đối tượng | Cơ sở, sinh viên, lớp học phần, kỳ học và lần đăng ký |
| Chủ thể thực hiện | Người yêu cầu, người thao tác thay, người phê duyệt nếu có |
| Căn cứ | Chính sách và phiên bản, chương trình áp dụng cho khóa, phiên bản lịch |
| Thời gian | Lúc nhận, lúc quyết định, hạn hủy và mốc bắt đầu được dùng |
| Trạng thái | Trước/sau, mã kết quả, lý do từ chối hoặc căn cứ ngoại lệ |
| Tác động | Số tín chỉ, suất giải phóng, tham chiếu điều chỉnh học phí và sự kiện liên quan |
| Tính lặp | Mã yêu cầu và tham chiếu kết quả để nhận biết giao dịch gửi lại |

Không bắt buộc sinh viên ghi lý do nhạy cảm nếu chính sách không cần. Lý do cá nhân chi tiết không nên xuất hiện trong danh sách lớp hoặc thông báo gửi giảng viên; thông thường họ chỉ cần biết người học không còn trong danh sách hiệu lực.

Khi cán bộ phê duyệt ngoại lệ, phải nhận diện được thẩm quyền và căn cứ. Tránh một quyền “sửa mọi thứ” cho phép đồng thời lùi ngày, đổi điểm và xóa dấu vết tài chính.

## 13. Bộ tiêu chí nghiệm thu theo tình huống

| Mã | Dữ kiện và thao tác | Kết quả cần kiểm chứng |
|---|---|---|
| H01 | SV-026 hủy DK-1042 trước hạn, không có học kèm | Lần đăng ký đã hủy; giảm đúng 3 tín chỉ; giải phóng đúng một suất |
| H02 | Xác nhận CSDL201-A đúng 17:00 ngày 14/02/2027 | Từ chối theo chính sách ví dụ; dữ liệu học vụ/tài chính không đổi |
| H03 | Mở bản xem trước lúc 16:59, giao dịch chỉ có thể hoàn tất sau 17:00 | Không dùng giờ trên màn hình để cho phép hủy |
| H04 | Cùng yêu cầu hủy được gửi ba lần | Một kết quả hủy, một suất giải phóng, không giảm học phí lặp |
| H05 | Hai yêu cầu khác mã cùng hủy DK-1042 | Một chuyển đổi trạng thái; yêu cầu còn lại trả kết quả đã hủy |
| H06 | Hủy thành công khi lớp đủ 40 và có người chờ | Không vượt 40 khi cộng suất xác nhận và suất giữ; xét đúng thứ tự |
| H07 | Người đầu danh sách chờ vừa phát sinh trùng lịch | Không tự ghi danh; xử lý theo chính sách rồi xét người tiếp theo |
| H08 | Hủy CSDL201 làm TH201 mất điều kiện học kèm | Không để TH201 hiệu lực trái quy tắc; không tự hủy ngoài phạm vi xác nhận |
| H09 | Hồ sơ tương đương CSDL201 mới ở trạng thái chờ duyệt | Không dùng hồ sơ đó như tín chỉ đã công nhận |
| H10 | Kết quả phúc khảo cũ đã đổi thành đạt; lần học lại vẫn còn hạn hủy | Hủy đúng lần học lại; giữ nguyên quyết định phúc khảo và lịch sử lần thi cũ |
| H11 | Hủy học vụ đã lưu nhưng dịch vụ học phí lỗi | Hiển thị hủy hoàn tất/tài chính chờ xử lý; không hoàn tác suất tùy tiện |
| H12 | Mất mạng sau xác nhận rồi sinh viên tra cứu lại | Trả biên nhận đã có; không thực hiện tác động lần hai |
| H13 | Cán bộ không có quyền hủy thay thao tác | Từ chối; không thay đổi lần đăng ký hoặc bút toán |
| H14 | Một lớp khác đã bắt đầu, dù kỳ vẫn đang trong đợt điều chỉnh | Không coi hạn chung của kỳ là đủ căn cứ cho hủy trước giảng dạy |

Các con số và thời hạn chỉ dùng cho bộ chính sách minh họa. Khi đưa vào dự án, thay dữ liệu kiểm thử theo từng phiên bản chính sách mà sản phẩm thực sự hỗ trợ.

## Sản phẩm mẫu: hồ sơ hủy DK-1042 từ yêu cầu đến đối soát

### Bối cảnh và dữ kiện

Cơ sở Minh An xét SV-026 thuộc CNTT-2026, K26, HK2 năm học 2026–2027 theo MA-DK-2027.1. DK-1042 vào CSDL201-A đang CONFIRMED, chiếm 3 trong tổng 15 tín chỉ; không có đăng ký học kèm phụ thuộc. Lịch được phê duyệt phiên bản LIC-CSDL201-A-v2 giữ nguyên: hạn hủy 17:00 ngày 14/02/2027, buổi đầu 08:00 ngày 15/02/2027. Các mốc sau đều theo Asia/Ho_Chi_Minh.

Lớp đủ 40/40 suất, chưa có suất giữ. SV-027 đứng đầu danh sách chờ và tại lúc xét lại vẫn đủ tiên quyết, không trùng lịch, không vượt giới hạn tín chỉ theo chương trình của mình. Bổ sung riêng cho ca này: hạn nhận đăng ký mới là 18:00 ngày 14/02/2027, nên lời mời cấp lúc 16:50 được giữ đến 17:20. Học phí DK-1042 là 2.700.000 đồng, đã nộp 1.500.000 đồng, không có khoản khác và không có tài trợ.

### Sản phẩm đầu ra hoàn chỉnh

| Mốc ngày 14/02/2027 | Quyết định và hồ sơ sau xử lý | Suất xác nhận / giữ |
|---|---|---:|
| 16:49 | YCH-3008 nhắm DK-1042 được xem trước: còn 12 tín chỉ nếu hủy, dự kiến giảm nghĩa vụ 2.700.000 đồng; sinh viên xác nhận chỉ DK-1042 | 40 / 0 |
| 16:50 | Xét lại vẫn hợp lệ và hoàn tất hủy: DK-1042 = CANCELLED_PRE_START; SV-026 còn 12 tín chỉ; lưu quyết định, căn cứ chính sách và phiên bản lịch thực tế đã dùng | 39 / 0 |
| Ngay sau hủy lúc 16:50 | Cấp một lời mời cho SV-027, hạn 17:20; suất giữ là cùng suất vừa giải phóng, không phải suất tăng thêm | 39 / 1 |
| 16:51 | Đối soát xác nhận điều chỉnh giảm 2.700.000 đồng đã ghi nhận một lần; nghĩa vụ DK-1042 về 0, khoản đã nộp trở thành số dư có 1.500.000 đồng chờ lựa chọn phân bổ/hoàn | 39 / 1 |
| 16:55 | SV-027 xác nhận khi lời mời còn hiệu lực; điều kiện vẫn đạt; tạo lần đăng ký hiệu lực cho SV-027 và tiêu thụ suất giữ | 40 / 0 |
| Sau đồng bộ | DK-1042 không còn trong danh sách lớp, lịch cá nhân hay quyền LMS theo quy tắc thu hồi; lưu xác nhận đối soát từng bên, không xóa hồ sơ cũ | 40 / 0 |

Biên nhận tại thời điểm hủy phải có đủ thông tin sử dụng được:

| Trường biên nhận | Giá trị của ca mẫu |
|---|---|
| Yêu cầu / đối tượng | YCH-3008 / SV-026 / DK-1042 / CSDL201-A / HK2 năm học 2026–2027 |
| Căn cứ | Minh An; CNTT-2026; K26; MA-DK-2027.1; LIC-CSDL201-A-v2 |
| Thời điểm quyết định | 14/02/2027 16:50 Asia/Ho_Chi_Minh, trước cả hạn hủy và buổi đầu |
| Kết quả học vụ | COMPLETED; DK-1042 = CANCELLED_PRE_START; tổng khối lượng còn 12 tín chỉ; không tạo điểm hay lần thi |
| Tài chính lúc cấp biên nhận | Điều chỉnh giảm 2.700.000 đồng đang xử lý; chưa xác nhận hoàn tiền |
| Việc tiếp theo | Theo dõi kết quả điều chỉnh và xử lý khoản đã nộp 1.500.000 đồng; nếu muốn học lại lớp này phải đăng ký mới và kiểm tra điều kiện |
| Dấu vết lặp | Mọi lần gửi lại YCH-3008 cùng nội dung tham chiếu quyết định này; không sinh quyết định hủy thứ hai |

Khi hoàn tất đối soát, kết quả tài chính có thể cập nhật từ chờ xử lý sang đã ghi nhận, nhưng định danh và thời điểm quyết định hủy không đổi. Số dư có không được diễn đạt là tiền đã chuyển về tài khoản sinh viên.

### Ba lựa chọn thiết kế và nhánh ngoại lệ

1. **Tách quyền hủy khỏi bản xem trước:** việc mở màn hình lúc 16:49 không giữ quyền hủy vô hạn. Cần xét lại trước khi hoàn tất, vì hạn và các ràng buộc học vụ có thể đổi.
2. **Tách suất xác nhận và suất giữ:** tổng 39 + 1 đã đủ sức chứa 40. Lời mời là quyền giữ tạm; không thể đồng thời bán suất đó cho người truy cập trực tiếp hoặc để SV-026 hoàn tác lấy lại.
3. **Tách kết quả học vụ và tiền:** hủy đã lưu không chờ ngân hàng hoàn tiền. Điều chỉnh được liên kết một lần với quyết định để có thể xử lý lại mà không giảm nghĩa vụ hai lần; đối soát xác định khi nào các bên đã thật sự hoàn tất.

Nhánh biên độc lập: nếu YCH-3008 chỉ có thể hoàn tất đúng 17:00, phải từ chối tự hủy theo MA-DK-2027.1. Khi đó DK-1042 vẫn CONFIRMED, SV-026 vẫn 15 tín chỉ, lớp vẫn 40 suất xác nhận, không cấp lời mời và không ghi điều chỉnh giảm. Việc đã xem trước lúc 16:49 không thay đổi kết quả này. Nếu dịch vụ học phí lỗi sau khi hủy đã lưu lúc 16:50, giữ kết quả hủy, đánh dấu tài chính chờ xử lý và đối soát; không lấy lại suất đã cấp lời mời.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Xóa đăng ký bằng cặp sinh viên + học phần | Không phân biệt kỳ, lớp và lần học lại; có thể xóa nhầm kết quả cũ hoặc hủy sai lớp | Dùng định danh lần đăng ký, đối chiếu sinh viên, lớp và kỳ trên màn hình xác nhận; lưu trạng thái hủy thay vì xóa |
| Cứ chưa đến ngày khai giảng kỳ là cho hủy | Bỏ qua buổi đầu riêng của lớp và hạn hủy sớm hơn; giao dịch sai chính sách | Đối chiếu cả hạn hủy và mốc bắt đầu của phiên bản lịch được phê duyệt; đúng 17:00 trong ví dụ là từ chối |
| Dùng chương trình mới nhất hoặc hồ sơ tương đương đang chờ duyệt để bỏ ràng buộc TH201 | Sai chương trình theo khóa hoặc nhầm hồ sơ với quyết định có hiệu lực; đăng ký học kèm bị mất điều kiện | Tra chương trình CNTT-2026 của K26 tại Minh An; chỉ dùng tín chỉ được công nhận hợp lệ để thỏa ràng buộc nếu chính sách cho phép |
| Hủy xong thông báo đã hoàn 2.700.000 đồng | Gộp giảm nghĩa vụ với hoàn tiền; sinh viên kỳ vọng nhận nhiều hơn khoản đã nộp | Ghi riêng giảm nghĩa vụ 2.700.000 đồng và khoản đã nộp 1.500.000 đồng cần xử lý; chỉ báo hoàn tiền sau xác nhận thực tế |
| Mỗi lần nhấn hủy đều giảm sĩ số và mời người chờ mới | Không nhận biết quyết định đã tồn tại; một suất biến thành nhiều lời mời | Chỉ một lần chuyển từ CONFIRMED được giải phóng suất; yêu cầu lặp trả biên nhận; kiểm chứng tổng xác nhận + giữ không vượt 40 |
| Tự hủy thêm TH201 hoặc tự khôi phục DK-1042 khi LMS lỗi | Mở rộng phạm vi ngoài xác nhận hoặc dùng lỗi đồng bộ để đảo quyết định; sinh viên mất chỗ và lịch học sai | Khi vướng học kèm, yêu cầu lựa chọn hợp lệ trước khi ghi; sau hủy, xử lý lại đồng bộ theo quyết định đã lưu, không tự đăng ký lại |

## Bài thực hành

### Đề bài

Dùng đúng chính sách MA-DK-2027.1 ở mục 3. Không cộng dồn trạng thái giữa các ca độc lập:

**Bài 1 — Ca A: Hủy và học phí**

- SV-026 có DK-1042 vào CSDL201-A, trạng thái CONFIRMED, không có học phần học kèm.
- Trước hủy, sinh viên đăng ký 15 tín chỉ trong kỳ, gồm 3 tín chỉ của CSDL201-A.
- Lớp có 40 suất, đủ 40 người xác nhận và không có suất giữ.
- Giao dịch hủy hoàn tất lúc 16:50 ngày 14/02/2027.
- Học phí và tiền đã nộp giống mục 10; giả định không có khoản phải thu hoặc khoản thu nào khác.
- Có danh sách chờ; người đầu còn đủ điều kiện, được cấp lời mời giữ chỗ ngay sau hủy.

Hãy xác định trạng thái đăng ký, số tín chỉ còn lại, số suất xác nhận/suất giữ và cách diễn giải số dư học phí. Nếu sinh viên gửi lại cùng yêu cầu, kết quả nào phải giữ nguyên?

**Bài 2 — Ca B: Chưa bắt đầu nhưng đã hết hạn**

- DK-2048 vào CSDL201-A đang CONFIRMED.
- Sinh viên xác nhận hủy lúc 17:01 ngày 14/02/2027.
- Buổi đầu vẫn là 08:00 ngày 15/02/2027.

Sinh viên có tự hủy được không? Vì sao không thể chỉ kiểm tra ngày buổi đầu?

**Bài 3 — Ca C: Công nhận tín chỉ và học kèm**

- Một sinh viên khóa K26 đang đăng ký CSDL201-A và TH201.
- TH201 có ràng buộc học kèm đã mô tả ở mục 8.
- Giao dịch hủy CSDL201-A được xét trước hạn.
- Hồ sơ xin công nhận tương đương CSDL201 đang chờ duyệt.
- Sinh viên chỉ đồng ý hủy CSDL201-A, chưa đồng ý hủy TH201 và chưa có ngoại lệ.

Hệ thống nên hoàn tất hủy đơn lẻ, tự hủy cả hai hay đưa ra kết quả khác? Nếu hồ sơ tương đương đã được công nhận hợp lệ trước thời điểm xét, cần kiểm tra thêm điều gì?

**Bài 4 — Ca D: Tranh suất và phục hồi lỗi**

- Ca độc lập: CSDL201-A đủ 40 suất xác nhận, không có suất giữ. DK-4050 đang CONFIRMED, không vướng học kèm; giao dịch hủy hoàn tất hợp lệ lúc 16:40 ngày 14/02/2027.
- Hai yêu cầu khác mã cùng nhắm DK-4050. Một quyết định hủy đã được lưu, nhưng sinh viên mất mạng trước khi nhận biên nhận.
- Danh sách chờ có SV-040 đứng đầu nhưng vừa phát sinh trùng lịch, SV-041 kế tiếp đủ điều kiện. Với ca này, quy tắc đã phê duyệt là bỏ qua người đang không đủ điều kiện tại lần phân bổ và xét người tiếp theo; không xóa lịch sử chờ.
- Hạn nhận đăng ký là 18:00 cùng ngày. SV-041 nhận lời mời giữ chỗ 30 phút lúc 16:41 và xác nhận lúc 16:50, khi điều kiện vẫn đạt. Một người ngoài danh sách chờ đồng thời xin đúng suất này.
- Hệ thống học phí báo lỗi tạm thời sau khi nhận sự kiện hủy; chưa xác nhận ghi điều chỉnh.

Lập bảng trạng thái sau hủy, sau cấp lời mời và sau xác nhận; nêu kết quả cho yêu cầu hủy còn lại, người xin suất trực tiếp và việc tra cứu sau mất mạng. Đề xuất ba tiêu chí đối soát để đưa học phí, danh sách lớp và suất học về đúng quyết định mà không hủy lại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

- **Bài 1 — Ca A:** DK-1042 thành CANCELLED_PRE_START; còn 12 tín chỉ. Sau hủy và cấp lời mời là 39 suất xác nhận, 1 suất giữ. Nghĩa vụ của lần đăng ký về 0; 1.500.000 đồng đã nộp cần được xử lý lại phân bổ hoặc hoàn theo quy trình, không kết luận đã hoàn tiền. Yêu cầu gửi lại không tạo thêm thay đổi, vì tác động thuộc cùng quyết định hủy, không thuộc số lần bấm.
- **Bài 2 — Ca B:** Không được tự hủy theo chính sách ví dụ vì đã qua hạn 17:00, dù chưa đến buổi đầu. Hạn hủy và mốc giảng dạy là hai điều kiện khác nhau; việc chưa học chỉ thỏa một trong hai điều kiện về thời gian.
- **Bài 3 — Ca C:** Không hoàn tất hủy đơn lẻ và không tự hủy TH201. Cần giải thích ràng buộc, đưa ra lựa chọn hủy gói nếu được phép hoặc quy trình ngoại lệ. Hồ sơ đang chờ chưa tạo kết quả được công nhận. Nếu tương đương đã được công nhận, còn phải xác minh quyết định áp dụng cho đúng sinh viên, đúng phạm vi chương trình và được chấp nhận để thỏa ràng buộc học kèm, đồng thời các điều kiện hủy khác vẫn còn hợp lệ.
- **Bài 4 — Ca D:** Sau hủy có 39 xác nhận / 0 giữ, DK-4050 = CANCELLED_PRE_START; sau lời mời cho SV-041 có 39 / 1; sau xác nhận có 40 / 0. Bỏ qua SV-040 tại lần phân bổ do trùng lịch theo quy tắc của ca, lưu lý do; không coi đủ điều kiện lúc vào danh sách chờ là đủ lúc cấp suất. Yêu cầu hủy còn lại và tra cứu sau mất mạng trả quyết định đã có, không giải phóng thêm suất. Người xin trực tiếp không được chiếm suất đang giữ. Ba tiêu chí đối soát: chỉ một điều chỉnh học phí cho quyết định hủy và có xác nhận bên nhận; DK-4050 không còn trong danh sách hiệu lực; sổ suất chỉ có một lời mời và một lần tiêu thụ, tổng xác nhận + giữ không vượt 40. Tài chính giữ trạng thái chờ xử lý cho đến khi có xác nhận, vì nhận sự kiện chưa chứng minh đã ghi điều chỉnh.

Bảng trạng thái của Bài 4:

| Mốc | DK-4050 | SV-041 | Xác nhận / giữ | Điều chỉnh học phí |
|---|---|---|---:|---|
| Sau hủy 16:40 | CANCELLED_PRE_START | Chưa có lời mời | 39 / 0 | Chờ xác nhận xử lý |
| Sau cấp lời mời 16:41 | CANCELLED_PRE_START | OFFERED, hạn 17:11 | 39 / 1 | Chờ xử lý lại sau lỗi |
| Sau xác nhận 16:50 | CANCELLED_PRE_START | ACCEPTED, đăng ký mới hiệu lực | 40 / 0 | Vẫn chờ xác nhận ghi điều chỉnh |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã học phần và mã sinh viên chưa đủ để xác định đối tượng hủy?
2. Một yêu cầu hủy bị từ chối có đồng nghĩa lần đăng ký đã mất hiệu lực không? Phân biệt hai trạng thái này.
3. Vì sao cần lưu phiên bản chính sách và phiên bản lịch đã dùng, thay vì luôn đọc bản mới nhất để giải thích quyết định cũ?
4. Hủy đăng ký học lại sau khi phúc khảo đổi điểm cũ thành đạt có làm mất lần thi cũ không? Vì sao?
5. Tại sao hủy học vụ thành công không chứng minh người đầu danh sách chờ đã đăng ký thành công?
6. Một khoản giảm nghĩa vụ đã được ghi nhận có chứng minh tiền đã về tài khoản sinh viên không? Cần thêm bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa đủ: cùng người học và học phần có thể có nhiều lớp, kỳ và lần học lại. Cần định danh lần đăng ký và đối chiếu lớp, kỳ để không tác động nhầm lịch sử.
2. Không. REJECTED là trạng thái yêu cầu; lần đăng ký vẫn giữ trạng thái trước yêu cầu đó, trừ thay đổi từ một giao dịch khác. Nếu gộp hai đối tượng, một lần xin hủy không hợp lệ có thể làm mất suất học thật.
3. Quyết định cũ phải giải thích được bằng căn cứ có hiệu lực lúc xét. Bản mới có thể đổi lịch hoặc quyền hủy; không thể tự áp dụng hồi tố để biến kết quả đã chốt thành sai hạn.
4. Không. Phúc khảo thuộc lần thi/lần học cũ, còn hủy nhắm lần đăng ký học lại tương lai; phải giữ lịch sử và quyết định điểm để giải thích quyền học vụ. Kết quả đạt cũng không tự miễn hạn hủy.
5. Suất trống mới chỉ cho phép bắt đầu phân bổ. Người chờ phải được xét lại điều kiện, nhận lời mời và xác nhận trong hạn; lời mời giữ chỗ chưa phải đăng ký hiệu lực.
6. Không. Giảm nghĩa vụ làm thay đổi khoản phải thu, còn hoàn tiền là bước riêng. Cần kết quả đối soát giao dịch chi/hoàn đã hoàn tất cho đúng chủ thể nhận tiền; trước đó chỉ thông báo số dư hoặc trạng thái đang xử lý.

</details>

## Checklist nghiệm thu

- [ ] Đích hủy có định danh lần đăng ký, sinh viên, lớp học phần và kỳ; không chỉ có mã học phần.
- [ ] Căn cứ xét ghi rõ cơ sở, chương trình theo khóa, phiên bản chính sách, phiên bản lịch và múi giờ.
- [ ] Kiểm thử trước hạn, đúng hạn và sau hạn riêng với mốc bắt đầu giảng dạy; bản xem trước không giữ quyền qua hạn.
- [ ] Trường hợp từ chối giữ nguyên trạng thái học vụ, suất và học phí do yêu cầu đó.
- [ ] Hủy học kèm chỉ hoàn tất khi thỏa điều kiện hoặc có phạm vi hủy gói đã được xác nhận và chính sách cho phép.
- [ ] Chỉ quyết định công nhận tín chỉ/phúc khảo có hiệu lực đúng phạm vi được dùng làm căn cứ; giữ nguyên lịch sử lần thi cũ.
- [ ] Yêu cầu lặp và hai yêu cầu khác mã cùng đích chỉ tạo một chuyển đổi hủy, một suất giải phóng và một điều chỉnh tài chính.
- [ ] Kiểm chứng tổng suất xác nhận + suất giữ không vượt sức chứa cả khi hủy, mời, hết hạn và nhận lời đồng thời.
- [ ] Người chờ được xét lại tiên quyết, trùng lịch và khối lượng theo chính chương trình áp dụng trước khi cấp/nhận suất.
- [ ] Biên nhận phân biệt hủy học vụ, giảm nghĩa vụ và hoàn tiền; số tiền đã nộp không bị thay bằng toàn bộ học phí phải thu.
- [ ] Mất mạng có thể tra cứu quyết định đã lưu; lỗi học phí/LMS có trạng thái đối soát và không tự đăng ký lại.
- [ ] Nhật ký lưu đúng chủ thể thao tác, căn cứ và phạm vi ngoại lệ; thông báo lớp không lộ lý do cá nhân không cần thiết.

## 15. Kết luận

Hủy đăng ký trước giảng dạy cần một quyết định có căn cứ, không phải thao tác xóa. Đích là lần đăng ký cụ thể; điều kiện dựa trên lịch lớp, chương trình theo khóa và chính sách của cơ sở có phiên bản. Kết quả đúng phải vừa giữ lịch sử học vụ, vừa giải phóng đúng suất, xử lý đúng nghĩa vụ học phí và không tạo bất lợi ngoài phạm vi sinh viên đã xác nhận.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu chính sách và cách phân biệt nghiệp vụ; không phải căn cứ gán hạn, mức hoàn hay quy tắc của một trường cho tất cả cơ sở. Khi chưa xác minh đường dẫn tài liệu con, dùng tên tài liệu/chuyên mục trên cổng chính thức, không suy đoán URL.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học** ([cổng Bộ GDĐT](https://moet.gov.vn/)). Tra cứu khung tổ chức đào tạo và đăng ký học tập để xác định những nội dung cơ sở phải cụ thể hóa trong quy chế áp dụng; kiểm tra văn bản hiện hành và quy tắc chuyển tiếp trước khi sử dụng.
2. **Stanford Student Services — chuyên mục “How to Add or Drop a Class”** ([cổng Student Services](https://studentservices.stanford.edu/)). Đối chiếu hướng dẫn chính thức về thay đổi đăng ký, thời hạn và sự khác biệt giữa drop và withdrawal; chỉ áp dụng chính sách Stanford trong đúng phạm vi của họ.
3. **MIT Registrar — chuyên mục “Add/drop” và lịch học vụ** ([cổng Registrar](https://registrar.mit.edu/)). Tra cứu luồng thêm/hủy môn và mốc học vụ để nhận diện sự tách biệt giữa yêu cầu điều chỉnh, thời hạn và kết quả đăng ký; không lấy lịch MIT thay cho lịch lớp của Minh An.
