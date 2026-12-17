# Phân biệt lịch sử hủy, rút và lớp bị nhà trường hủy

> **Trọng tâm bài học:** Phân loại đúng nguyên nhân kết thúc ở cấp lần đăng ký và quyết định hủy ở cấp lớp học phần, rồi giải thích được lịch sử học vụ và học phí tương ứng. **Nguyên tắc cốt lõi:** Không ghi đè quá khứ bằng trạng thái mới; mọi tác động phải truy được đối tượng, thời điểm hiệu lực, thẩm quyền và chính sách gắn đúng cơ sở đào tạo, chương trình và khóa.

## Mục tiêu học tập

- Phân biệt hủy đăng ký, rút học phần và nhà trường hủy lớp theo đối tượng, căn cứ và phạm vi tác động.
- Dựng chuỗi sự kiện có thời điểm tiếp nhận, chấp thuận, hiệu lực và ghi nhận tách biệt.
- Áp dụng đúng phiên bản chính sách để xác định kết quả của đăng ký đã kết thúc trước khi lớp bị hủy.
- Tính nghĩa vụ học phí còn lại và phần nộp thừa mà không nhầm với tiền hoàn đã thực hiện.
- Kiểm chứng xử lý gửi lặp, tranh suất cuối, danh sách chờ và chuyển lớp bằng kết quả nghiệp vụ quan sát được.

## 1. Vì sao ba trường hợp không thể dùng chung một trạng thái?

Một sinh viên không còn xuất hiện trong danh sách học hiện tại có thể vì ba nguyên nhân rất khác nhau:

1. **Hủy đăng ký:** chấm dứt một lần đăng ký theo cơ chế điều chỉnh sớm của cơ sở đào tạo.
2. **Rút học phần:** chấm dứt việc học của một lần đăng ký theo cơ chế rút, thường áp dụng sau giai đoạn điều chỉnh sớm.
3. **Lớp học phần bị nhà trường hủy:** cơ sở đào tạo quyết định không tiếp tục tổ chức một lớp cụ thể, làm phát sinh xử lý đối với những lần đăng ký thuộc phạm vi quyết định.

Nếu hệ thống chỉ lưu `CANCELLED`, người phụ trách đào tạo khó trả lời đúng:

- Sinh viên chủ động thay đổi kế hoạch hay mất cơ hội học vì lớp không mở?
- Tại thời điểm bị hủy lớp, sinh viên còn đang học hay đã rút trước đó?
- Khoản học phí nào cần điều chỉnh, khoản nào đã điều chỉnh rồi?
- Sinh viên có được ưu tiên chuyển lớp hay cần đăng ký mới theo thứ tự thông thường?
- Khi xét học lại, điều kiện tiên quyết hoặc xét tốt nghiệp, hồ sơ này được hiểu thế nào?

Mục tiêu của bài là phân tích **lịch sử nghiệp vụ**, không chỉ đặt tên trạng thái. Một kết quả hiện tại phải truy ngược được đến đúng đối tượng, quyết định, thời điểm và phiên bản quy định tạo ra nó.

> “Hủy” và “rút” trong bài là thuật ngữ phân tích. Khi triển khai, phải đối chiếu cách dùng chính thức tại từng cơ sở đào tạo. Không được mặc định mọi trường đều dùng cùng mốc thời gian, ký hiệu bảng điểm hoặc tỷ lệ hoàn học phí.

## 2. Xác định đúng đối tượng trước khi ghi lịch sử

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Học phần | Đơn vị học thuật trong danh mục và chương trình | CTDL, 3 tín chỉ |
| Lớp học phần | Một lần tổ chức dạy học phần, có kỳ học, lịch và sức chứa | CTDL-01 thuộc HK1-2027 |
| Kỳ học | Khung quản lý thời gian đào tạo | HK1-2027 |
| Lần đăng ký | Quan hệ có định danh giữa một sinh viên và một lớp học phần | ĐK-1001 của SV-01 vào CTDL-01 |
| Lần thi | Một lần dự thi, dự kiến dự thi hoặc xử lý kết quả thi theo quy định | THI-501 của ĐK-1001 |
| Chương trình áp dụng | Phiên bản chương trình gắn với sinh viên/khóa và các quyết định chuyển đổi hợp lệ | CNTT-K2026-v2 |
| Quyết định hủy lớp | Quyết định của cơ sở đào tạo đối với lớp học phần | QĐ-HL-09 hủy CTDL-01 |

Các ranh giới cần giữ:

- Hủy một **lần đăng ký** không đồng nghĩa hủy **lớp học phần**.
- Nhà trường hủy CTDL-01 không đồng nghĩa xóa học phần CTDL khỏi chương trình hoặc hủy mọi lớp CTDL trong kỳ.
- Hủy/rút một lần đăng ký không đồng nghĩa xóa sinh viên khỏi khóa tuyển sinh.
- Đăng ký lại cùng lớp sau khi đã hủy, nếu được phép, phải nhận một định danh lần đăng ký mới. Không biến bản ghi cũ thành như chưa từng bị hủy.
- Hủy/rút không tự tạo ra một lần thi trượt. Nếu đã có lịch thi hoặc kết quả thi, phải xử lý theo quy trình tương ứng, có liên kết và dấu vết riêng.

Đặc biệt, **số lần đăng ký, số lần học lại và số lần thi không phải một con số duy nhất**. Quy định của cơ sở đào tạo quyết định lần đăng ký nào được tính vào giới hạn học lại hoặc lần học có kết quả; hệ thống phải lưu đủ dữ kiện để tính, thay vì suy từ số bản ghi.

## 3. Định nghĩa nghiệp vụ của từng loại kết thúc

### 3.1. Hủy đăng ký

Hủy đăng ký kết thúc một lần đăng ký trong phạm vi mà chính sách cho phép điều chỉnh theo cơ chế hủy.

Cần lưu:

- Lần đăng ký nào bị kết thúc.
- Yêu cầu do ai khởi tạo và ai thực hiện/phê duyệt.
- Thời điểm nhận yêu cầu, thời điểm được chấp thuận và thời điểm có hiệu lực.
- Quy định, cửa sổ điều chỉnh và ngoại lệ được sử dụng.
- Lý do và các tác động đã phát sinh.

Không nên định nghĩa hủy bằng câu “xóa dòng đăng ký”. Dòng đăng ký có thể không còn hiện trong thời khóa biểu hiện tại, nhưng lịch sử nghiệp vụ vẫn tồn tại.

Hủy đăng ký có thể do sinh viên yêu cầu hoặc nhân sự đào tạo xử lý theo quyền được giao. Vì vậy, **người bấm thao tác không đủ để xác định bản chất nghiệp vụ**.

### 3.2. Rút học phần

Rút học phần cũng kết thúc việc học đối với một lần đăng ký, nhưng áp dụng một cơ chế học vụ khác với hủy sớm.

Những nội dung thường phải xác minh trong chính sách cụ thể:

- Sinh viên được rút đến mốc nào?
- Có cần phê duyệt không?
- Rút có làm tổng số tín chỉ xuống dưới mức cho phép không?
- Bảng điểm hiển thị gì, có tính vào các chỉ số học tập không?
- Nghĩa vụ học phí còn bao nhiêu?
- Có ảnh hưởng giới hạn số lần học, điều kiện học bổng hoặc tiến độ chương trình không?

Không mặc định rút luôn mang ký hiệu W, luôn bị mất học phí hoặc luôn bị tính là học lại. Đó là **kết quả của quy định được áp dụng**, không phải bản chất phổ quát của từ “rút”.

### 3.3. Lớp bị nhà trường hủy

Đây trước hết là thay đổi ở **cấp lớp học phần**, do quyết định có thẩm quyền của cơ sở đào tạo. Lý do có thể là không đủ điều kiện mở lớp, thay đổi kế hoạch đào tạo hoặc không còn khả năng tổ chức lớp.

Một quyết định cần nêu rõ:

- Lớp, kỳ học và phạm vi bị hủy.
- Cơ sở đào tạo, đơn vị và người có thẩm quyền.
- Thời điểm quyết định có hiệu lực.
- Đối tượng sinh viên bị ảnh hưởng.
- Cơ chế học vụ, học phí và phương án tiếp tục học.
- Cách xử lý các trường hợp đã hủy/rút trước thời điểm quyết định.

Không ghi đè mọi đăng ký trong lớp thành “sinh viên hủy”. Không tự động áp dụng quyết định cho các lớp khác cùng học phần.

## 4. So sánh theo chiều nghiệp vụ

| Chiều phân tích | Hủy đăng ký | Rút học phần | Nhà trường hủy lớp |
|---|---|---|---|
| Đối tượng quyết định chính | Một lần đăng ký | Một lần đăng ký | Một lớp học phần |
| Nguồn phát sinh | Yêu cầu điều chỉnh đăng ký | Yêu cầu rút theo cơ chế học vụ | Quyết định tổ chức đào tạo |
| Phạm vi thường gặp | Một sinh viên | Một sinh viên | Nhiều sinh viên thuộc phạm vi quyết định |
| Thời hạn | Theo cửa sổ hủy của chính sách | Theo cửa sổ rút của chính sách | Theo hiệu lực quyết định có thẩm quyền |
| Bảng điểm, kết quả | Theo chính sách, không suy từ tên trạng thái | Theo chính sách, không mặc định ký hiệu | Theo chính sách hủy lớp và xử lý kết quả liên quan |
| Học phí | Tạo kết quả điều chỉnh theo quy định | Tạo kết quả điều chỉnh theo quy định | Xác định các nghĩa vụ thuộc phạm vi quyết định |
| Suất học | Có thể được giải phóng nếu lớp vẫn nhận đăng ký | Có thể được giải phóng; chưa chắc còn cho đăng ký mới | Lớp không tiếp tục nhận đăng ký sau hiệu lực hủy |
| Lịch sử cũ | Giữ nguyên | Giữ nguyên | Giữ nguyên và liên kết quyết định hủy lớp |

“Có thể giải phóng suất” không đồng nghĩa “được gọi người trong danh sách chờ”. Việc gọi còn phụ thuộc trạng thái lớp, giai đoạn đăng ký, chính sách danh sách chờ và điều kiện của người được mời.

### Sơ đồ phân loại và giữ dấu vết

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu hoặc quyết định"] --> B["Xác minh đối tượng, thẩm quyền và chính sách"]
    B --> C{"Quyết định ở cấp nào?"}
    C -->|"Lần đăng ký"| D["Kiểm tra cửa sổ hủy hoặc rút và phê duyệt"]
    D --> E{"Đủ điều kiện và đã được chấp thuận?"}
    E -->|"Chưa hoặc không"| F["Giữ kết quả đang hiệu lực; lưu trạng thái yêu cầu"]
    E -->|"Có"| G["Ghi kết thúc hủy sớm hoặc rút với căn cứ riêng"]
    C -->|"Lớp học phần"| H["Xác nhận hiệu lực quyết định và dừng nhận đăng ký"]
    H --> I["Chọn lần đăng ký còn hoạt động thuộc phạm vi"]
    I --> J["Kết thúc do hủy lớp; giữ nguyên lần đã hủy hoặc rút"]
    G --> K["Đối soát học vụ, học phí và suất học riêng"]
    J --> K
    K --> L["Hiển thị lịch sử; lưu liên kết và việc còn phải xử lý"]
```

Nhánh lớp không quét ghi đè toàn bộ lịch sử. Nhánh lần đăng ký không tự hủy lớp; việc giải phóng suất sau đó chỉ tạo khả năng nhận người mới khi lớp và thời hạn vẫn cho phép.

## 5. Dùng một chính sách minh họa có phiên bản

Toàn bộ ví dụ tiếp theo dùng **dữ liệu giả định**, không đại diện quy chế của một trường thực tế.

### 5.1. Phạm vi áp dụng

- Cơ sở đào tạo: **CSĐT-A**.
- Chính sách điều chỉnh đăng ký: **ĐCĐK-2027.1**.
- Kỳ học: **HK1-2027**.
- Khóa: **K2026**, chương trình áp dụng **CNTT-K2026-v2**.
- Học phần CTDL: 3 tín chỉ; có điều kiện tiên quyết là đã đạt học phần LTCS hoặc có quyết định công nhận tương đương hợp lệ.
- Lớp CTDL-01: sức chứa 30, lịch học đã được công bố.
- Một suất đang giữ hợp lệ cũng được tính vào sức chứa. Danh sách chờ không chiếm suất.

### 5.2. Quy tắc minh họa

| Tình huống | Quy tắc của ĐCĐK-2027.1 |
|---|---|
| Hủy sớm | Yêu cầu hợp lệ từ ngày học thứ 1 đến hết ngày thứ 14 được xử lý là hủy đăng ký |
| Rút | Yêu cầu hợp lệ từ ngày thứ 15 đến hết ngày thứ 42 được xử lý theo cơ chế rút |
| Ngoài hạn | Không tự chuyển loại; cần quyết định ngoại lệ có thẩm quyền nếu chính sách cho phép |
| Dấu mốc thời gian | Xét thời điểm tiếp nhận hợp lệ được hệ thống ghi nhận; hạn chốt là 23:59:59 theo múi giờ của CSĐT-A |
| Hủy sớm | Giảm 100% nghĩa vụ học phí của lớp; không tạo kết quả học tập cho lần đăng ký đó |
| Rút ngày 15–28 | Ghi ký hiệu W, không tính W vào GPA, giảm 50% nghĩa vụ học phí của lớp |
| Rút ngày 29–42 | Ghi W theo cùng cơ chế học vụ; không giảm nghĩa vụ học phí của lớp |
| Nhà trường hủy lớp | Kết thúc các lần đăng ký còn hoạt động thuộc phạm vi quyết định; giảm 100% nghĩa vụ học phí của các lần đó |
| Đã kết thúc trước khi hủy lớp | Không tự đổi loại kết thúc, không tự hoàn thêm; chỉ xét lại nếu có quyết định riêng |
| Danh sách chờ | Chỉ được mời vào lớp đang mở nhận đăng ký và phải kiểm tra lại điều kiện |

Ở đây, “giảm nghĩa vụ học phí” là điều chỉnh khoản phải thu gắn với lớp. **Tiền hoàn thực tế còn phụ thuộc số đã thu, khoản đã điều chỉnh và phương án đối soát**. Không lấy tỷ lệ trong bảng nhân với số tiền sinh viên từng chuyển rồi hoàn thêm một lần nữa.

Chính sách khác có thể đưa ra kết quả khác. Khi sử dụng ví dụ, luôn giữ cả mã chính sách và phạm vi áp dụng.

## 6. Lưu trạng thái hiện tại và chuỗi sự kiện

### 6.1. Trạng thái hiện tại để vận hành

Một mô hình khái niệm có thể tách:

- **Trạng thái lớp:** đang nhận đăng ký, đã khóa đăng ký, đang giảng dạy, bị hủy…
- **Trạng thái lần đăng ký:** đang hiệu lực, đã hủy sớm, đã rút, kết thúc do lớp bị hủy…
- **Trạng thái yêu cầu:** đã tiếp nhận, chờ phê duyệt, đã chấp thuận, bị từ chối…
- **Trạng thái tài chính:** chưa điều chỉnh, đã điều chỉnh khoản phải thu, đang đối soát, đã hoàn…
- **Trạng thái xử lý tác động:** đang xử lý, hoàn tất, cần xử lý ngoại lệ…

Tên trạng thái trên chỉ là gợi ý phân tích. Điều quan trọng là không gộp những vòng đời có ý nghĩa khác nhau.

Ví dụ, một yêu cầu rút đang chờ duyệt **chưa đồng nghĩa** sinh viên đã rút. Một đăng ký đã kết thúc học vụ **chưa đồng nghĩa** tiền hoàn đã được trả.

### 6.2. Chuỗi sự kiện để giải thích quá khứ

Mỗi sự kiện cần gắn đúng đối tượng và có đủ ngữ cảnh:

| Nhóm dữ liệu | Nội dung cần xác định |
|---|---|
| Định danh | Mã sự kiện, sinh viên, lần đăng ký, lớp học phần, học phần, kỳ học |
| Loại sự kiện | Tiếp nhận yêu cầu, chấp thuận hủy, chấp thuận rút, hủy lớp, áp dụng quyết định cho đăng ký… |
| Thẩm quyền | Người yêu cầu, người thao tác, người phê duyệt, đơn vị ra quyết định |
| Thời gian | Thời điểm phát sinh, tiếp nhận, phê duyệt, hiệu lực và ghi nhận vào hệ thống |
| Căn cứ | Mã/phiên bản chính sách, phạm vi áp dụng, quyết định ngoại lệ |
| Ngữ cảnh học vụ | Khóa, chương trình áp dụng, phiên bản lịch/điều kiện liên quan |
| Chuyển đổi | Trạng thái trước và sau, lý do nghiệp vụ |
| Liên kết | Yêu cầu gốc, quyết định hủy lớp, lần đăng ký trước/sau, giao dịch điều chỉnh học phí |
| Kết quả phụ thuộc | Xử lý bảng điểm, suất học, danh sách chờ, lớp thay thế, thông báo |

Không nhất thiết sao chép toàn bộ quy chế vào từng sự kiện. Có thể tham chiếu một bản chính sách bất biến, truy xuất được, kèm các tham số và kết quả quyết định đã áp dụng.

Một minh họa rút gọn:

```yaml
eventId: SK-203
eventType: REGISTRATION_WITHDRAWAL_APPROVED
registrationId: DK-1003
studentId: SV-02
courseId: CTDL
sectionId: CTDL-01
termId: HK1-2027
institutionId: CSDT-A
cohortId: K2026
curriculumVersion: CNTT-K2026-v2
policyVersion: DCDK-2027.1
requestId: YC-203
initiatedBy: SV-02
approvedBy: CV-07
effectiveStudyDay: 20
before: ACTIVE
after: WITHDRAWN
academicOutcome: W_EXCLUDED_FROM_GPA
feeAdjustmentReference: DC-HP-203
```

Ví dụ này lược bớt dấu thời gian và dữ liệu kiểm soát để dễ đọc. Trong hồ sơ thực tế, “ngày học thứ 20” phải truy ra ngày giờ cụ thể theo lịch học vụ của cơ sở đào tạo.

## 7. Ba dòng thời gian cần đọc khác nhau

### 7.1. Hủy rồi đăng ký lại

| Ngày học | Sự kiện |
|---|---|
| 2 | SV-01 đăng ký CTDL-01, tạo ĐK-1001 |
| 10 | Hủy ĐK-1001 hợp lệ theo ĐCĐK-2027.1 |
| 12 | SV-01 đăng ký lại CTDL-01, tạo ĐK-1002 |

Kết quả:

- ĐK-1001 vẫn là **đã hủy sớm**.
- ĐK-1002 là **đang hiệu lực** nếu qua kiểm tra và được nhận suất.
- ĐK-1002 liên kết với ĐK-1001 để giải thích việc đăng ký lại, nhưng không dùng lại định danh cũ.
- Hệ thống kiểm tra lại suất, lịch, điều kiện tiên quyết và hạn mức tín chỉ tại ngày 12.
- Việc từng có suất ở ngày 2 không tạo quyền lấy lại suất đó.

Hai bản ghi không có nghĩa sinh viên đang đăng ký trùng. Khi kiểm tra trùng đăng ký, phải xét các lần đăng ký còn hiệu lực theo quy tắc của CSĐT-A.

### 7.2. Rút rồi lớp mới bị hủy

| Ngày học | Sự kiện |
|---|---|
| 2 | SV-02 đăng ký CTDL-01, tạo ĐK-1003 |
| 20 | Rút ĐK-1003 hợp lệ |
| 25 | Nhà trường ban hành QĐ-HL-09, hủy CTDL-01 từ ngày 25 |

Kết quả theo chính sách minh họa:

- ĐK-1003 đã kết thúc ở ngày 20 theo cơ chế **rút**.
- ĐK-1003 giữ kết quả W và điều chỉnh học phí 50% theo quy tắc đã áp dụng.
- QĐ-HL-09 là một sự kiện mới của lớp, không thay thế sự kiện rút.
- Có thể hiển thị rằng lớp sau đó bị hủy để người xem hiểu đầy đủ bối cảnh.
- Không tự đổi ĐK-1003 thành “kết thúc do nhà trường hủy lớp”, không tự điều chỉnh thêm 50%.

Nếu sau đó có quyết định hỗ trợ cả nhóm đã rút, phải ghi một sự kiện xét lại hoặc điều chỉnh mới, có căn cứ riêng. Lịch sử ban đầu vẫn cần được giữ.

### 7.3. Đang học khi lớp bị hủy

| Ngày học | Sự kiện |
|---|---|
| 2 | SV-03 đăng ký CTDL-01, tạo ĐK-1004 |
| 25 | QĐ-HL-09 có hiệu lực; ĐK-1004 đang hoạt động |

Kết quả:

- Lớp CTDL-01 chuyển sang **bị hủy**.
- ĐK-1004 kết thúc với nguyên nhân **do lớp bị nhà trường hủy**.
- Hồ sơ của ĐK-1004 liên kết với QĐ-HL-09.
- Điều chỉnh học phí theo chính sách hủy lớp, không theo cơ chế sinh viên rút ngày 25.
- Nếu có lớp thay thế, sinh viên chỉ xuất hiện trong lớp mới sau khi hoàn thành quy trình chuyển/đăng ký phù hợp.

Chỉ nhìn ngày kết thúc là ngày 25 không đủ phân loại. Cần xem đối tượng quyết định và căn cứ nghiệp vụ.

## 8. Thời gian và chính sách: không lấy quy định mới để viết lại quá khứ

### 8.1. Phân biệt các mốc

Một sinh viên gửi yêu cầu lúc 23:58 ngày cuối được rút; nhân viên duyệt vào sáng hôm sau. Kết quả tùy chính sách dùng **thời điểm tiếp nhận**, **thời điểm phê duyệt** hay một mốc khác.

Với ĐCĐK-2027.1, dùng thời điểm tiếp nhận hợp lệ. Hệ thống cần chứng minh được mốc đó, không lấy giờ trên thiết bị sinh viên làm căn cứ duy nhất.

Phải tách:

- **Thời điểm hiệu lực:** khi nghiệp vụ bắt đầu có tác dụng.
- **Thời điểm ghi nhận:** khi hệ thống nhận/lưu sự kiện.
- **Thời điểm chấp thuận:** khi người có thẩm quyền ra quyết định.

Nếu nhân viên ghi nhận muộn một quyết định có hiệu lực từ trước, không được tự sửa ngày một cách không có căn cứ. Cần lưu quyết định và lý do xử lý hồi tố.

### 8.2. Gắn chính sách với đúng phạm vi

Không chọn phiên bản quy định chỉ vì nó “mới nhất”. Cần xét tối thiểu:

- Cơ sở đào tạo và đơn vị có thẩm quyền.
- Chương trình/khóa/hệ đào tạo trong phạm vi áp dụng.
- Kỳ học và thời gian hiệu lực.
- Quy tắc chuyển tiếp giữa các phiên bản.
- Quyết định ngoại lệ có liên quan.

Nếu ĐCĐK-2027.2 kéo dài hạn rút, việc rà soát lại một hồ sơ cũ phải dựa vào điều khoản áp dụng hoặc quyết định xét lại. Không tự thay mã phiên bản trên sự kiện năm trước.

### 8.3. Chương trình cũng cần đúng phiên bản

Sau khi hủy/rút, khi đăng ký lại hoặc chuyển lớp, phải kiểm tra điều kiện của **chương trình đang áp dụng hợp lệ cho sinh viên tại thời điểm xét**.

Một học phần được công nhận tương đương từ ngày 18 có thể giúp sinh viên đủ điều kiện cho yêu cầu mới sau đó, nhưng không tự chứng minh yêu cầu ngày 12 từng hợp lệ. Nếu quyết định công nhận có hiệu lực hồi tố, phải áp dụng đúng hiệu lực được phê duyệt, không suy đoán.

## 9. Suất cuối, danh sách chờ và các thao tác đồng thời

### 9.1. Hủy giải phóng một suất, không phải hai

Giả sử CTDL-01 đang đủ 30 suất. ĐK-1001 bị hủy và trình duyệt gửi lại cùng yêu cầu do mất kết nối.

Kết quả nghiệp vụ phải là:

- Một lần đăng ký kết thúc.
- Một suất được giải phóng nếu trước đó đăng ký này thực sự chiếm suất.
- Một kết quả điều chỉnh học phí.
- Không tạo hai lời mời cho danh sách chờ từ cùng một sự kiện.

Yêu cầu gửi lặp phải được nhận diện và trả lại kết quả đã xử lý. Lịch sử có thể lưu các lần tiếp nhận kỹ thuật nếu cần, nhưng báo cáo học vụ không được đếm chúng thành nhiều lần hủy.

### 9.2. Hai người cùng tranh suất vừa được trả

Khi hai sinh viên cùng đăng ký suất cuối:

- Chỉ một yêu cầu có thể chiếm suất đó, trừ khi có quyết định tăng sức chứa hợp lệ.
- Yêu cầu còn lại bị từ chối hoặc vào danh sách chờ theo quy tắc đã công bố.
- Người từng hủy suất không tự động được ưu tiên hơn người khác.
- Cần giữ bằng chứng về kết quả phân bổ và thứ tự được áp dụng.

Tại lúc nhận suất, kiểm tra lại điều kiện tiên quyết, trùng lịch, tổng tín chỉ và đăng ký đang hiệu lực. Không chỉ dựa vào kết quả kiểm tra lúc người đó vào danh sách chờ.

### 9.3. Lớp đang bị hủy không được tiếp tục gọi người chờ

Nếu QĐ-HL-09 làm lớp bị hủy:

1. Dừng nhận đăng ký và các lời mời mới từ thời điểm quyết định có hiệu lực.
2. Xác định các lần đăng ký còn hoạt động trong phạm vi quyết định.
3. Kết thúc chúng theo nguyên nhân hủy lớp.
4. Xử lý suất đang giữ, lời mời chưa được chấp nhận và danh sách chờ theo quy định.
5. Ghi kết quả xử lý và phương án thay thế nếu có.

Không chạy cơ chế “có suất trống thì gọi người tiếp theo” cho lớp đã bị hủy.

### 9.4. Yêu cầu rút trùng thời điểm hủy lớp

Cần có quy tắc phân xử rõ, không để hai tiến trình cùng kết thúc một đăng ký theo hai nguyên nhân.

Câu hỏi nghiệp vụ cần chốt với CSĐT-A:

- Quyết định hủy lớp có hiệu lực trước hay sau yêu cầu rút đã được chấp thuận?
- Yêu cầu mới chỉ tiếp nhận hay đã có hiệu lực?
- Cách xử lý yêu cầu đang chờ khi quyết định hủy lớp có hiệu lực là gì?
- Nếu quyết định được nhập muộn, có cần xét lại kết quả đã xử lý không?

Trong ví dụ này, lần đăng ký đã rút có hiệu lực trước ngày 25 được giữ nguyên. Lần còn hoạt động tại hiệu lực QĐ-HL-09 được xử lý do hủy lớp. Trường hợp có cùng mốc hiệu lực cần quy tắc ưu tiên/diễn giải được cơ sở đào tạo phê duyệt; không tự chọn nguyên nhân có lợi hoặc bất lợi hơn.

## 10. Tác động học vụ, học phí và kết quả phải có liên kết riêng

### 10.1. Điều kiện tiên quyết và tiến độ chương trình

Hủy/rút CTDL không làm sinh viên đạt CTDL. Khi một học phần sau yêu cầu đã đạt CTDL, hệ thống phải kiểm tra kết quả hợp lệ theo chương trình CNTT-K2026-v2, không kiểm tra “đã từng đăng ký CTDL”.

Nếu lớp bị nhà trường hủy, nhu cầu hỗ trợ tiến độ là có thật, nhưng không được tự đánh dấu hoàn thành học phần. Các phương án có thể gồm mở lớp thay thế, chuyển lớp hoặc công nhận kết quả theo một quyết định hợp lệ.

### 10.2. Học lại và lần thi

- Đăng ký lại sau hủy là một lần đăng ký mới; có bị tính là học lại hay không phụ thuộc quy định.
- Rút có thể mang dấu vết học vụ riêng nhưng không đương nhiên là trượt.
- Lớp bị hủy không được tự sinh điểm 0 hay lần thi không đạt.
- Nếu sinh viên đã có kết quả đánh giá hoặc lần thi trước quyết định hủy, phải làm rõ quyết định xử lý kết quả đó.

Không xóa lịch sử thi để làm cho đăng ký trông như chưa từng xảy ra. Khi cần vô hiệu hóa kết quả theo quyết định, lưu trạng thái hiệu lực và căn cứ xử lý.

### 10.3. Phúc khảo

Một yêu cầu phúc khảo gắn với kết quả/lần thi cụ thể. Việc lớp bị hủy sau đó không tự động đóng, chấp nhận hoặc xóa yêu cầu phúc khảo.

Cần xác định:

- Kết quả được phúc khảo còn hiệu lực không?
- Quyết định hủy lớp có bao gồm cách xử lý kết quả đã công bố không?
- Bộ phận nào có thẩm quyền kết luận?
- Nếu có điểm điều chỉnh, điểm đó tác động thế nào đến kết quả học phần?

Giữ liên kết giữa đăng ký, lần thi, kết quả, yêu cầu phúc khảo và quyết định xử lý.

### 10.4. Công nhận tín chỉ

Quyết định công nhận tín chỉ là một căn cứ học thuật độc lập. Không tạo tín chỉ công nhận chỉ để bù cho lớp bị hủy.

Khi có công nhận hợp lệ, cần lưu nguồn, học phần tương đương, phạm vi chương trình và hiệu lực. Nếu quyết định khiến đăng ký hiện tại không còn cần thiết, việc kết thúc đăng ký vẫn phải đi qua đúng cơ chế và căn cứ của CSĐT-A.

### 10.5. Học phí và hoàn tiền

Với khoản phải thu 3.000.000 đồng:

| Trường hợp theo chính sách minh họa | Giảm nghĩa vụ | Nghĩa vụ còn lại |
|---|---:|---:|
| Hủy ngày 10 | 3.000.000 | 0 |
| Rút ngày 20 | 1.500.000 | 1.500.000 |
| Rút ngày 35 | 0 | 3.000.000 |
| Đang hoạt động khi lớp bị hủy ngày 25 | 3.000.000 | 0 |

Nếu SV-02 đã đóng 2.000.000 đồng rồi rút ngày 20, nghĩa vụ sau điều chỉnh còn 1.500.000 đồng. Phần nộp thừa gắn với lớp là 500.000 đồng trước khi xét cách đối soát/cấn trừ theo quy định, **không phải 1.500.000 đồng**.

Cần ghi riêng:

- Khoản phải thu gốc và các khoản điều chỉnh.
- Số tiền đã thu được phân bổ cho lần đăng ký.
- Số được hoàn/cấn trừ sau đối soát.
- Trạng thái thực hiện hoàn, tham chiếu giao dịch.
- Căn cứ và lịch sử xét lại, nếu có.

Một tác động tài chính thất bại không được biến sự kiện rút hợp lệ thành “chưa rút” một cách âm thầm. Hiển thị trạng thái học vụ và phần xử lý tài chính còn thiếu để tiếp tục giải quyết.

## 11. Chuyển sang lớp khác không được che mất nguyên nhân ban đầu

Giả sử CTDL-01 bị hủy và nhà trường đề xuất CTDL-02.

Trước khi chuyển cần kiểm tra:

- CTDL-02 có cùng học phần hoặc được chấp nhận tương đương cho chương trình áp dụng không?
- Thuộc đúng kỳ học và phạm vi đào tạo được phép không?
- Còn suất hoặc có quyết định bổ sung sức chứa không?
- Có trùng lịch học/lịch thi hoặc vi phạm giới hạn tín chỉ không?
- Sinh viên đã có một đăng ký còn hiệu lực ở lớp đích chưa?
- Chênh lệch học phí, lựa chọn của sinh viên và thẩm quyền xử lý là gì?

Nếu chuyển thành công:

- Lần đăng ký ở lớp cũ giữ nguyên kết thúc do hủy lớp.
- Lần đăng ký/lịch sử ở lớp đích có định danh và căn cứ riêng.
- Hai phía liên kết qua yêu cầu hoặc quyết định chuyển.
- Không sửa trực tiếp mã lớp trên bản ghi cũ khiến toàn bộ lịch sử như đã diễn ra tại CTDL-02.
- Không chuyển điểm, chuyên cần hoặc kết quả thi mặc định; chỉ thực hiện phần được quyết định cho phép.

Một lời đề xuất lớp thay thế chưa phải một đăng ký đã được xác nhận.

## 12. Trình bày lịch sử và báo cáo

### 12.1. Màn hình cho sinh viên

Nên cho thấy ngắn gọn:

- Học phần, lớp, kỳ và mã lần đăng ký.
- Kết quả hiện tại của lần đăng ký.
- Nguyên nhân và thời điểm hiệu lực.
- Căn cứ chính sách/quyết định ở mức người học được phép xem.
- Kết quả học vụ, học phí và việc còn phải làm.

Ví dụ:

> CTDL-01 · HK1-2027 · ĐK-1003  
> Đã rút từ ngày học thứ 20 theo ĐCĐK-2027.1.  
> Kết quả: W; không tính vào GPA theo chính sách áp dụng. Nghĩa vụ học phí sau điều chỉnh: 1.500.000 đồng.  
> Thông tin bổ sung: lớp bị nhà trường hủy từ ngày 25; việc này không tự thay đổi kết quả rút đã được xử lý.

Không dùng một nhãn “Đã hủy” cho cả ba trường hợp. Với lớp bị hủy, cần nói rõ đây là quyết định của nhà trường để tránh gán trách nhiệm nhầm cho sinh viên.

### 12.2. Màn hình cho đào tạo và tài chính

Bên cạnh thông tin chung, cần xem được chuỗi sự kiện, quyết định, phạm vi áp dụng, kết quả đối soát và các bước chưa hoàn tất.

Nhật ký nội bộ có thể chứa dữ liệu nhạy cảm hoặc lý do cá nhân. Phân quyền theo nhiệm vụ; không đưa toàn bộ ghi chú xử lý nội bộ lên màn hình sinh viên hoặc danh sách lớp.

### 12.3. Đếm báo cáo theo đúng đơn vị

Ít nhất phải tách:

- Số **yêu cầu** hủy/rút đã tiếp nhận, chấp thuận, từ chối.
- Số **lần đăng ký** kết thúc theo từng nguyên nhân.
- Số **sinh viên duy nhất** bị ảnh hưởng.
- Số **lớp học phần** bị hủy.
- Kết quả học phí đã điều chỉnh và tiền đã hoàn.

Một lớp bị hủy có 30 đăng ký hoạt động là **1 lớp bị hủy và 30 lần đăng ký bị ảnh hưởng**, không phải 30 lớp bị hủy.

Sinh viên hủy rồi đăng ký lại có thể xuất hiện trong thống kê số lần hủy nhưng vẫn nằm trong danh sách đang học. Báo cáo cần công bố tiêu chí và mốc chốt, không trừ hai số mà chưa xét định danh.

Báo cáo “tại ngày 20” phải phản ánh trạng thái có hiệu lực tại ngày 20. Nếu có dữ liệu ghi nhận muộn, cần phân biệt báo cáo được biết tại thời điểm chốt ban đầu với báo cáo đã cập nhật sau đối soát.

## 13. Sửa sai bằng sự kiện điều chỉnh

Các sai sót có thể gặp:

- Ghi nhầm rút thành hủy sớm.
- Áp dụng sai chính sách hoặc sai khóa.
- Hủy nhầm lớp học phần.
- Điều chỉnh học phí hai lần.
- Nhập sai ngày hiệu lực.

Không xóa sự kiện cũ rồi tạo lại hồ sơ “sạch”. Cần có quy trình sửa sai:

1. Ghi nhận hồ sơ cần sửa và bằng chứng.
2. Xác định người có thẩm quyền và phạm vi tác động.
3. Ghi sự kiện vô hiệu hóa/đính chính hoặc quyết định xét lại, tham chiếu sự kiện gốc.
4. Tính lại các kết quả phụ thuộc trong phạm vi được phê duyệt.
5. Lưu kết quả trước/sau, thông báo cần thiết và phần đối soát còn mở.

Nếu “sửa sai” yêu cầu khôi phục quyền học, phải kiểm tra lớp còn hoạt động và còn khả năng tiếp nhận. Không được khôi phục một đăng ký vào lớp đã hủy chỉ bằng cách đổi trạng thái.

## 14. Sản phẩm mẫu: hồ sơ đối soát khi CTDL-01 bị hủy

### 14.1. Dữ kiện đầu vào và yêu cầu đối soát

Tiếp tục dùng CSĐT-A, ĐCĐK-2027.1, CNTT-K2026-v2 và CTDL-01. Mỗi lần đăng ký có khoản phải thu 3.000.000 đồng, chưa có khoản điều chỉnh nào khác.

| Hồ sơ | Dòng thời gian |
|---|---|
| SV-A | ĐK-A1 tạo ngày 2; hủy hợp lệ ngày 10; ĐK-A2 tạo ngày 12 và còn hoạt động đến trước ngày 25 |
| SV-B | ĐK-B1 tạo ngày 2; rút hợp lệ ngày 20; đã nộp 2.000.000 đồng |
| SV-C | ĐK-C1 tạo ngày 3; còn hoạt động đến trước ngày 25 |
| CTDL-01 | QĐ-HL-09 hủy lớp từ ngày 25; phạm vi theo chính sách minh họa |
| SV-D | Đang ở danh sách chờ ngày 25, chưa có lần đăng ký đang hiệu lực |

Yêu cầu:

1. Xác định loại kết thúc của từng lần đăng ký sau khi xử lý QĐ-HL-09.
2. Tính nghĩa vụ học phí còn lại của từng lần đăng ký.
3. Xác định phần nộp thừa gắn với ĐK-B1 trước đối soát.
4. Đếm lớp bị hủy, lần đăng ký kết thúc do hủy lớp, lần hủy sớm và lần rút.
5. Có được gọi SV-D vào CTDL-01 từ suất vừa giải phóng không?
6. Nếu SV-A muốn chuyển sang CTDL-02, có thể chỉ sửa mã lớp của ĐK-A2 không?
7. Những sự kiện nào phải giữ để giải thích kết quả của SV-B?

### 14.2. Sản phẩm đầu ra hoàn chỉnh

| Lần đăng ký | Kết quả kết thúc | Nghĩa vụ học phí còn lại |
|---|---|---:|
| ĐK-A1 | Hủy sớm ngày 10 | 0 |
| ĐK-A2 | Kết thúc do lớp bị hủy ngày 25 | 0 |
| ĐK-B1 | Rút ngày 20, giữ W theo chính sách | 1.500.000 |
| ĐK-C1 | Kết thúc do lớp bị hủy ngày 25 | 0 |

- ĐK-B1 có phần nộp thừa gắn với lớp là **500.000 đồng** trước đối soát, không tự hoàn thêm chỉ vì QĐ-HL-09.
- Thống kê gồm **1 lớp bị hủy**, **2 lần đăng ký kết thúc do hủy lớp**, **1 lần hủy sớm**, **1 lần rút**.
- Có **2 sinh viên** còn đăng ký hoạt động bị tác động trực tiếp bởi QĐ-HL-09: SV-A và SV-C. SV-D là người ở danh sách chờ, cần được xử lý/thông tin theo cơ chế danh sách chờ nhưng không tính là đăng ký bị kết thúc.
- Không gọi SV-D vào lớp đã hủy.
- Không sửa mã lớp trên ĐK-A2 để che mất lớp cũ. Phải tạo hồ sơ chuyển/đăng ký đích và kiểm tra điều kiện.
- Với SV-B, giữ sự kiện tạo đăng ký, yêu cầu và quyết định rút, kết quả W, điều chỉnh học phí, khoản đã thu; đồng thời có thể truy ra QĐ-HL-09 ở cấp lớp và lý do ĐK-B1 không thuộc phạm vi điều chỉnh tự động của quyết định.

Không cộng số lần đăng ký thành số sinh viên duy nhất: SV-A có hai lần đăng ký nhưng vẫn là một người.

### 14.3. Tiêu chí nghiệm thu và phân tích thiết kế

Hồ sơ hoàn chỉnh gồm bảng kết quả trên, thống kê theo đúng đơn vị, liên kết sự kiện nguồn và trạng thái xử lý tài chính. Không đánh dấu “đã hoàn tiền” chỉ từ kết quả giảm nghĩa vụ; dữ kiện chưa có giao dịch hoàn nên phần đó phải ghi “chưa xác định sau đối soát”.

| Mã | Given – dữ kiện | When – nghiệp vụ | Then – kết quả quan sát được |
|---|---|---|---|
| NT-1 | ĐK-A1 đã hủy ngày 10, ĐK-A2 còn hoạt động trước ngày 25 | Áp dụng QĐ-HL-09 ngày 25 | ĐK-A1 giữ hủy sớm; chỉ ĐK-A2 kết thúc do hủy lớp; không gộp thành một lần đăng ký |
| NT-2 | ĐK-B1 đã rút ngày 20 và nộp 2.000.000 đồng | Đối soát hồ sơ sau khi lớp bị hủy | Giữ W, nghĩa vụ 1.500.000 đồng, nộp thừa 500.000 đồng; không phát sinh tự động một khoản giảm thêm |
| NT-3 | SV-D mới ở danh sách chờ, chưa chiếm suất | QĐ-HL-09 có hiệu lực | Không tạo đăng ký vào CTDL-01; xử lý danh sách chờ riêng, không đếm SV-D là đăng ký bị kết thúc |
| NT-4 | Kết quả áp dụng QĐ-HL-09 cho ĐK-C1 đã lưu | Tiếp nhận lại cùng yêu cầu xử lý | Trả cùng kết quả; không tạo lần kết thúc, giảm nghĩa vụ hoặc giải phóng suất lần thứ hai |

Ba lựa chọn thiết kế và lý do:

1. **Tách lịch sử lớp và lịch sử từng lần đăng ký:** Một quyết định lớp có thể liên kết nhiều đăng ký, nhưng không thay thế căn cứ rút đã có của ĐK-B1. Nhờ vậy báo cáo giải thích được cả bối cảnh và trách nhiệm.
2. **Chọn phạm vi tại thời điểm hiệu lực:** Chỉ ĐK-A2 và ĐK-C1 còn hoạt động thuộc phạm vi minh họa ngày 25. Cách chọn này tránh hoàn thêm cho hồ sơ đã kết thúc, đồng thời vẫn giữ quyết định xét lại riêng nếu có sau này.
3. **Tách kết quả học vụ, khoản phải thu và tiền đã hoàn:** Tính đúng 500.000 đồng nộp thừa không có nghĩa đã chuyển tiền. Ba kết quả độc lập giúp xử lý tài chính còn mở mà không đảo ngược một kết thúc học vụ hợp lệ.

**Nhánh ngoại lệ:** Nếu cùng yêu cầu áp dụng QĐ-HL-09 được gửi lại do mất kết nối, dùng liên kết quyết định–lần đăng ký và kết quả đã xử lý để nhận diện lặp, như NT-4. Nếu đó là quyết định xét lại mới có thẩm quyền, phải mở sự kiện mới tham chiếu kết quả cũ, không gán nhầm thành bản gửi lặp và cũng không xóa sự kiện cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu “đã hủy” cho cả rút và hủy lớp | Một nhãn làm mất căn cứ, dễ quy trách nhiệm cho sinh viên | Tách trạng thái lớp, loại kết thúc lần đăng ký và sự kiện nguồn. Sai: ĐK-B1 = hủy lớp; đúng: ĐK-B1 = rút ngày 20, liên kết bối cảnh lớp bị hủy sau đó |
| Đổi mọi hồ sơ của CTDL-01 sang kết thúc do QĐ-HL-09 | Dùng danh sách từng đăng ký thay cho phạm vi còn hoạt động; làm mất lịch sử rút và giảm học phí hai lần | Chốt đối tượng tại hiệu lực ngày 25; chỉ tác động ĐK-A2, ĐK-C1; giữ ĐK-A1 và ĐK-B1 trừ quyết định xét lại riêng |
| Lấy ngày nhân viên duyệt để phân loại mọi yêu cầu | Nhầm mốc chính sách, biến yêu cầu nhận đúng hạn thành ngoài hạn | Với ĐCĐK-2027.1, dùng thời điểm tiếp nhận hợp lệ có bằng chứng; lưu riêng thời điểm duyệt và hiệu lực |
| Hoàn 1.500.000 đồng cho SV-B vì được giảm 50% | Nhầm giảm khoản phải thu với tiền đã đóng; dẫn tới hoàn vượt phần nộp thừa | Đối chiếu nghĩa vụ 3.000.000 − 1.500.000 = 1.500.000 đồng với đã thu 2.000.000 đồng; phần nộp thừa trước đối soát chỉ 500.000 đồng |
| Khôi phục ĐK-A1 hoặc sửa mã lớp trên ĐK-A2 khi chuyển | Ghi đè định danh làm lịch sử như chưa từng hủy hoặc học ở lớp cũ | Giữ bản ghi cũ; tạo lần đăng ký đích và liên kết chuyển/đăng ký lại; kiểm tra tiên quyết, lịch, tín chỉ và suất tại thời điểm xét |
| Gọi người chờ mỗi khi thấy số chỗ trống tăng | Bỏ qua lớp đã bị hủy hoặc yêu cầu gửi lặp; có thể cấp suất vào lớp không còn tổ chức | Kiểm tra hiệu lực lớp và cửa sổ nhận trước lời mời; một kết thúc chỉ giải phóng suất một lần; lớp hủy không gọi SV-D |

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập, không cộng dồn số tiền hoặc đăng ký giữa các bài. Dùng phạm vi CSĐT-A, HK1-2027, K2026, CNTT-K2026-v2 và ĐCĐK-2027.1 ở mục 5; số tiền đều tính bằng đồng.

### Bài 1. Phân loại theo căn cứ

Đầu vào: CTDL-01 bị hủy bởi QĐ-HL-09 có hiệu lực ngày 25. ĐK-P1 của SV-P đã hủy hợp lệ ngày 12; ĐK-Q1 của SV-Q đã rút hợp lệ ngày 30 ở một lớp khác CTDL-03 không thuộc quyết định; ĐK-R1 của SV-R còn hoạt động trong CTDL-01 ngay trước ngày 25. Mỗi lần đăng ký có khoản phải thu gốc 3.000.000, chưa điều chỉnh ngoài các cơ chế đã nêu.

Yêu cầu đầu ra: Lập ba dòng gồm loại kết thúc, căn cứ và nghĩa vụ còn lại; chỉ ra lớp và đăng ký nào chịu tác động của QĐ-HL-09.

### Bài 2. Mốc nhận yêu cầu và khoản nộp thừa

Đầu vào: ĐK-S1 tại CTDL-03 có khoản phải thu 3.000.000, đã thu phân bổ 2.200.000. Yêu cầu rút được tiếp nhận hợp lệ ngày 28 lúc 23:58 theo giờ CSĐT-A, được duyệt ngày 29; quyết định phê duyệt xác định hiệu lực rút tại thời điểm tiếp nhận. Không có quyết định hủy lớp, khoản điều chỉnh hoặc ngoại lệ nào khác.

Yêu cầu đầu ra: Xác định mốc dùng xét mức giảm, kết quả học vụ, mức giảm, nghĩa vụ còn lại và phần nộp thừa trước đối soát. Nêu một bằng chứng thời gian và một bằng chứng tài chính cần giữ.

### Bài 3. Gửi lặp khi có suất cuối

Đầu vào: Ngày 12, CTDL-04 vẫn nhận đăng ký, sức chứa 30 và có 30 suất đang chiếm, không có suất giữ khác. Hủy hợp lệ ĐK-T1 đang chiếm suất được xử lý thành công; cùng yêu cầu đó được gửi lại hai lần. SV-U và SV-V đều qua kiểm tra tiên quyết, lịch, tổng tín chỉ và không có đăng ký trùng, cùng xin suất vừa trống. Quy tắc minh họa bổ sung của bài: yêu cầu hợp lệ được chốt phân bổ trước nhận suất; người còn lại vào danh sách chờ và không giữ suất. Bằng chứng chốt cho thấy SV-U trước SV-V.

Yêu cầu đầu ra: Nêu số lần kết thúc nghiệp vụ, số suất giải phóng, kết quả U/V, số suất đang chiếm sau xử lý và điều kiện cần kiểm tra lại trước khi người chờ được nhận suất sau này.

### Bài 4. Thiết kế hồ sơ sau hủy lớp

Đầu vào: CTDL-05 bị hủy hiệu lực ngày 25 theo QĐ-HL-10, chỉ kết thúc đăng ký còn hoạt động; không quyết định kết quả đã thi. ĐK-M1 còn hoạt động ngày 25, có THI-M1 đang phúc khảo; ĐK-N1 đã rút ngày 20. Quyết định công nhận tín chỉ CN-02 riêng của SV-N có hiệu lực ngày 24, chưa có quyết định xét lại ĐK-N1. CTDL-06 được đề xuất thay thế nhưng đã đủ 30/30 suất và lịch học trùng một lớp đang hiệu lực của SV-M. Chưa có quyết định tăng sức chứa hoặc xử lý trùng lịch.

Yêu cầu đầu ra: Viết bốn tiêu chí Given–When–Then cho kết thúc M1/N1, phúc khảo, công nhận tín chỉ và chuyển lớp; liệt kê liên kết hồ sơ tối thiểu để giải thích quyết định mà không tự tạo điểm, tự đóng phúc khảo hay tự đăng ký lớp đích.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. **Bài 1:** ĐK-P1 hủy sớm ngày 12 theo ĐCĐK-2027.1, nghĩa vụ 0; không bị đổi loại khi QĐ-HL-09 áp dụng. ĐK-Q1 rút ngày 30 theo cùng chính sách, giữ W không tính GPA và nghĩa vụ 3.000.000 vì thuộc ngày 29–42; CTDL-03 nằm ngoài quyết định. ĐK-R1 kết thúc do CTDL-01 bị hủy ngày 25, nghĩa vụ 0 theo QĐ-HL-09. Quyết định tác động CTDL-01 và ĐK-R1, không phải mọi lớp CTDL hay mọi hồ sơ từng có trong lớp.
2. **Bài 2:** Mốc xét là tiếp nhận hợp lệ ngày 28 lúc 23:58, không phải ngày duyệt. Rút tạo W không tính GPA; giảm 1.500.000, nghĩa vụ còn 1.500.000, nộp thừa 2.200.000 − 1.500.000 = 700.000 trước đối soát. Giữ bản ghi tiếp nhận theo giờ cơ sở và quyết định hiệu lực; giữ tham chiếu thu tiền/phân bổ vào ĐK-S1. Chưa có bằng chứng hoàn nên không được ghi “đã hoàn 700.000”.
3. **Bài 3:** ĐK-T1 kết thúc một lần và giải phóng một suất; hai bản gửi lặp không làm tăng kết quả nghiệp vụ. U được nhận, V vào danh sách chờ không chiếm suất; cuối cùng vẫn 30/30 suất đang chiếm. Khi có suất sau này phải kiểm tra lại lớp còn mở, thời hạn, thứ tự chờ, tiên quyết, lịch, tín chỉ và đăng ký đang hiệu lực của V vì kết quả ngày 12 có thể không còn phù hợp tại thời điểm mới.
4. **Bài 4:** Có thể viết bốn tiêu chí sau:
   - Given M1 còn hoạt động và N1 đã rút trước ngày 25, When QĐ-HL-10 có hiệu lực, Then chỉ M1 kết thúc do hủy lớp; N1 giữ kết quả rút, vì không có quyết định xét lại.
   - Given THI-M1 đang phúc khảo và quyết định chưa xử lý kết quả thi, When M1 kết thúc do hủy lớp, Then giữ liên kết phúc khảo và chuyển cơ quan có thẩm quyền xác định hiệu lực kết quả; không tự đóng hoặc tạo điểm 0.
   - Given CN-02 hiệu lực ngày 24, When xét hồ sơ N1, Then lưu công nhận tín chỉ theo phạm vi hợp lệ riêng; không đổi rút ngày 20 thành hủy sớm hoặc hoàn thêm vì CN-02 không phải quyết định xét lại đó.
   - Given lớp đích đầy và trùng lịch, When đề xuất chuyển M sang CTDL-06, Then chưa xác nhận đăng ký đích; chỉ tiếp tục khi có phương án hợp lệ giải quyết cả suất và lịch cùng các điều kiện khác.
   Liên kết tối thiểu: sinh viên–học phần–lớp–kỳ–lần đăng ký; cơ sở/khóa/chương trình/chính sách; QĐ-HL-10 và kết thúc M1; sự kiện rút N1; THI-M1–kết quả–phúc khảo; CN-02 và học phần được công nhận; đề xuất chuyển–lớp đích–kết quả kiểm tra suất/lịch; khoản phải thu và tác động tài chính nếu phát sinh. Những liên kết này giải thích từng căn cứ độc lập thay vì suy diễn từ một nhãn “hủy”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người bấm nút hủy không đủ để phân biệt sinh viên hủy đăng ký với nhà trường hủy lớp?
2. Hai lần đăng ký cùng học phần, cùng lớp của một sinh viên có luôn là đăng ký trùng không?
3. Yêu cầu rút đang chờ phê duyệt khác kết quả rút đã có hiệu lực ở điểm nào?
4. Vì sao giảm nghĩa vụ 100% không tự chứng minh rằng sinh viên đã được hoàn tiền?
5. Nếu chính sách phiên bản mới kéo dài hạn rút, có được thay mã chính sách trên sự kiện cũ không?
6. Vì sao lớp bị hủy không tự sinh lần thi trượt hay tín chỉ được công nhận để bù tiến độ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Người thao tác có thể xử lý thay theo thẩm quyền; bản chất được xác định bởi đối tượng quyết định, căn cứ và phạm vi. Một nhân viên hủy một lần đăng ký theo yêu cầu sinh viên không đồng nghĩa đã có quyết định hủy cả lớp.
2. Không. Một lần có thể đã kết thúc và lần sau mới đang hiệu lực; cần định danh riêng và kiểm tra trùng theo các đăng ký hiệu lực. Gộp hai lần sẽ xóa mất lịch sử hủy rồi đăng ký lại.
3. Yêu cầu chờ duyệt là trạng thái quy trình, chưa đủ khẳng định thay đổi quyền học. Kết quả rút đã hiệu lực cần có quyết định, mốc hiệu lực và tác động theo chính sách; không lấy thời điểm tiếp nhận thay cho mọi kết luận khi chưa đủ căn cứ.
4. Giảm nghĩa vụ chỉ điều chỉnh khoản phải thu. Tiền hoàn còn cần số đã thu phân bổ, đối soát/cấn trừ và bằng chứng giao dịch thực hiện; có thể không có tiền đã nộp để hoàn.
5. Không tự thay. Phải kiểm tra phạm vi và quy tắc chuyển tiếp hoặc quyết định xét lại; nếu được áp dụng lại thì ghi sự kiện điều chỉnh tham chiếu bản cũ để vẫn giải thích được quyết định ban đầu.
6. Hủy lớp là quyết định tổ chức đào tạo, không phải kết luận đánh giá học thuật hay công nhận tương đương. Lần thi, kết quả, phúc khảo và công nhận tín chỉ cần căn cứ có thẩm quyền riêng, tránh tạo thành tích hoặc thất bại không có thực.

</details>

## Checklist nghiệm thu / rà soát

Trước khi chốt thiết kế nghiệp vụ, cần trả lời được:

- [ ] Đang kết thúc một lần đăng ký hay hủy một lớp học phần?
- [ ] Học phần, lớp, kỳ, lần đăng ký và lần thi có định danh tách biệt không?
- [ ] Loại kết thúc có phản ánh đúng căn cứ, không chỉ người bấm thao tác?
- [ ] Có lưu được cơ sở đào tạo, chương trình/khóa và phiên bản chính sách áp dụng?
- [ ] Mốc xét hạn, múi giờ, thời điểm hiệu lực và thời điểm ghi nhận có rõ không?
- [ ] Yêu cầu chưa duyệt có bị nhầm với kết quả đã có hiệu lực không?
- [ ] Đăng ký lại có tạo lần mới và kiểm tra lại điều kiện tiên quyết, lịch, tín chỉ, suất?
- [ ] Gửi lặp và tranh suất cuối có tránh được kết thúc/hoàn tiền/cấp suất hai lần?
- [ ] Hủy lớp có dừng tiếp nhận và gọi danh sách chờ đúng lúc không?
- [ ] Hồ sơ đã hủy/rút trước quyết định có được giữ nguyên hoặc xét lại theo căn cứ riêng?
- [ ] Bảng điểm, học lại, lần thi, phúc khảo và công nhận tín chỉ có được xử lý bằng quy định riêng thay vì suy diễn?
- [ ] Điều chỉnh khoản phải thu có tách khỏi hoàn tiền thực tế?
- [ ] Chuyển lớp và sửa sai có giữ được lịch sử, không ghi đè quá khứ?
- [ ] Báo cáo có tách số yêu cầu, lần đăng ký, sinh viên và lớp bị hủy?
- [ ] Mỗi kết quả có thể giải thích được bằng một chuỗi sự kiện và căn cứ có thẩm quyền?

## Kết luận

**Hủy đăng ký và rút học phần là kết quả ở cấp lần đăng ký; nhà trường hủy lớp là quyết định ở cấp lớp, rồi mới tạo tác động xuống các lần đăng ký liên quan.** Cùng kết quả “không còn học lớp này” nhưng trách nhiệm, quyền lợi và cách báo cáo có thể khác nhau.

Lịch sử đúng không chỉ cho biết hiện đang ở trạng thái nào. Nó phải trả lời được: ai quyết định, tác động lên đối tượng nào, có hiệu lực khi nào, dựa vào chương trình và chính sách nào, đã xử lý học vụ/tài chính đến đâu, và sự kiện nào xảy ra trước hoặc sau mà không viết lại quá khứ.

## Tài liệu tham khảo

Các nguồn dưới đây dùng đối chiếu thuật ngữ và thiết kế quy tắc theo từng cơ sở, không thay thế chính sách có hiệu lực của cơ sở triển khai. Mốc ngày, W và tỷ lệ học phí trong bài chỉ thuộc chính sách giả định ĐCĐK-2027.1, không phải trích quy định chung từ các nguồn này.

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học** ([cổng thông tin chính thức](https://moet.gov.vn/)). Tra cứu khung tổ chức đào tạo, đăng ký học tập và trách nhiệm cụ thể hóa quy chế của cơ sở; cần đối chiếu văn bản áp dụng và các sửa đổi tại thời điểm triển khai.
2. **Stanford Student Services – Course Enrollment, Add/Drop/Withdraw và Academic Calendar** ([trang chính thức](https://studentservices.stanford.edu/)). Đối chiếu cách một cơ sở công bố quy trình thay đổi đăng ký, thời hạn và dấu vết rút học phần; không chuyển nguyên hạn hoặc ký hiệu sang CSĐT-A.
3. **MIT Registrar – Registration, Adding and Dropping Subjects** ([trang chính thức](https://registrar.mit.edu/)). Tra cứu quy trình thêm/bỏ học phần và yêu cầu xử lý thay đổi đăng ký để phân tích căn cứ, thời hạn và ngoại lệ riêng, thay vì gộp mọi trường hợp thành xóa đăng ký.
