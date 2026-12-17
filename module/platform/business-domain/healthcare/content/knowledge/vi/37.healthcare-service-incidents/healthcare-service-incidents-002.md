# Đánh mã tạm và đối chiếu hồ sơ giấy sau khi khôi phục

> **Trọng tâm bài học:** Phân tích token tạm trong đúng phạm vi bộ thẻ, tách nhãn loại đối tượng khỏi lịch sử phiên bản và cờ lưu ý. **Nguyên tắc cốt lõi:** Chỉ kết luận điều mặt ngoài đạo cụ chứng minh được, giữ nguyên mọi khác biệt và không biến sự giống nhau của token thành xác nhận danh tính hay quyết định sửa dữ liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt mã thẻ, token tạm và kết luận đối chiếu bằng các thẻ G/S được cấp.
2. So sánh đúng phạm vi, token và năm nhãn loại Hồ sơ, Lịch hẹn, Lượt khám, Chỉ định, Kết quả mà không suy ra quan hệ ngoài đề.
3. Phân loại bảy thẻ G theo sáu nhóm nhận xét chính và giải thích thứ tự ưu tiên của quy ước lớp học.
4. Chỉ ra khác biệt giữa nhãn dòng lịch sử, phiên bản và cờ, kể cả khi một chiều đã giống nhau.
5. Tính riêng mức bao phủ phân loại và mức nhất quán theo đề, giữ rõ mẫu số là số thẻ G.
6. Viết nhận xét có giới hạn khi thiếu nhãn hoặc có nhiều ứng viên, không thay đổi đạo cụ và không suy diễn về hồ sơ thật.

> **Phạm vi học tập:** Bài thuộc chương **Sự cố vận hành** của BUSINESS_DOMAIN_HEALTHCARE. Toàn bộ ví dụ chỉ dùng **thẻ giấy và thẻ sổ bộ hư cấu, niêm phong, do giảng viên cấp sẵn**, cùng token tạm in trên mặt ngoài. Người học so sánh nhãn, lịch sử phiên bản và cờ của các thẻ. Đây không phải quy trình sử dụng hồ sơ thật, biểu mẫu nghiệp vụ hay hướng dẫn ứng phó sự cố tại cơ sở y tế.

## 1. Câu hỏi nghiệp vụ cần làm rõ

Trong tình huống giả lập, giảng viên công bố mốc “đã khôi phục” rồi đưa ra hai bộ thẻ tĩnh để lớp đối chiếu. Mốc này là **giả định đầu vào của bài tập**. Người học không xác định nguyên nhân sự cố, không đánh giá khả năng khôi phục và không thực hiện thao tác trên hệ thống.

Câu hỏi của bài là: **Khi một thẻ mang token tạm, có thể kết luận điều gì từ các nhãn được cung cấp, và điều gì vẫn chưa đủ căn cứ kết luận?**

Các điểm cần hiểu:

- Vai trò của token tạm khác với mã thẻ và khác với sự xác nhận đối tượng được nhắc đến.
- Vì sao nhãn hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả phải được phân biệt, ngay cả khi chuỗi token giống nhau.
- Vì sao hai lịch sử có phiên bản cuối nhìn giống nhau vẫn có thể khác nguồn gốc.
- Vì sao “đã xem hết thẻ” và “các thẻ nhất quán” là hai kết quả khác nhau.
- Vì sao cờ chưa rõ phải được giữ trong nhận xét học tập, thay vì bị xóa để tạo một kết quả đẹp.

Kiến thức BA nền tảng đã có ở BUSINESS_ANALYSIS. Bài này không lặp lại cách phỏng vấn, dựng yêu cầu hay quản lý backlog; trọng tâm là phân tích ý nghĩa nghiệp vụ của **mã tạm và bằng chứng đối chiếu** trong ngữ cảnh y tế đã được trừu tượng hóa.

### Giới hạn của tình huống

Không có tên người, thông tin nhận dạng, dữ liệu y khoa, nội dung hồ sơ hay dữ liệu thật trong bộ thẻ. Người học không mở niêm phong và không điền bất kỳ biểu mẫu vận hành nào. Bài không hướng dẫn tiếp nhận, phân loại người bệnh, chăm sóc, chẩn đoán, điều trị, thanh toán, xử lý gián đoạn kỹ thuật, khôi phục, phát lại giao dịch hay truy cập hệ thống.

Các chủ đề rộng của module như đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả chỉ được nhắc đến để nhận diện **ranh giới đối tượng**. Không có quyết định đặt lịch, gộp hồ sơ, hủy dịch vụ, điều chỉnh nội dung kết quả hay phân bổ viện phí trong bài này. Các nhãn loại thẻ không cho phép suy ra quyền lợi hoặc nghĩa vụ tài chính của bất kỳ bên nào.

## 2. Hiểu đúng “đánh mã tạm” trong bài

### 2.1. Ba thứ dễ bị đánh đồng

| Khái niệm | Ý nghĩa trong lớp học | Không được suy ra |
|---|---|---|
| Mã thẻ, ví dụ G-A1 | Phân biệt một vật phẩm học tập với thẻ khác | Không phải mã người bệnh hay mã giao dịch |
| Token tạm, ví dụ T-01 | Nhãn giả lập đã được giảng viên in sẵn để tạo các trường hợp so sánh | Không chứng minh hai thẻ nói về cùng một người hoặc cùng một đối tượng thực |
| Kết luận đối chiếu | Nhận xét có giới hạn về sự phù hợp của các nhãn nhìn thấy | Không phải xác nhận một hồ sơ thật đã được đồng bộ, gộp hoặc phục hồi |

Tên bài dùng cụm “đánh mã tạm”, nhưng người học **không thiết kế cách sinh mã, không cấp mã cho ai và không đổi mã trên thẻ**. Công việc học tập là giải thích được nhãn đã cấp có phạm vi nào, đang giúp phân biệt điều gì và còn để lại mâu thuẫn nào.

Ví dụ, G-A1 và S-A1 là hai mã thẻ khác nhau. Cả hai có thể cùng mang token T-01 trong bộ LAB-A. Điều đó tạo một cặp để so sánh theo đề bài, nhưng bản thân chuỗi T-01 không phải chứng cứ nhận dạng người bệnh.

### 2.2. Token cần được đọc cùng phạm vi

Bộ đề sử dụng ba lớp ngữ cảnh in sẵn:

1. **Nguồn cấp:** GIANGVIEN, giống nhau trên tất cả thẻ của bài.
2. **Bộ học tập:** LAB-A hoặc LAB-B.
3. **Token:** T-01, T-02 và các giá trị khác được liệt kê trong đề.

Vì vậy, LAB-A/T-01 và LAB-B/T-01 là hai nhãn có phạm vi khác nhau. Người học không bỏ phần LAB-A hoặc LAB-B chỉ vì phần T-01 giống nhau. Loại đối tượng tiếp tục là một chiều so sánh riêng; cùng phạm vi và token vẫn có thể xuất hiện lỗi khác loại.

Khái niệm phạm vi mã có điểm tương đồng với Identifier trong FHIR R4: tài liệu mô tả mã gắn với đối tượng trong một hệ thống, tách không gian tên khỏi giá trị và có cách biểu thị mục đích dùng tạm. Đây chỉ là liên hệ khái niệm; token của lớp học không được tuyên bố là mã FHIR hợp lệ hoặc mã sử dụng trong một hệ thống y tế. [HL7 FHIR R4, Identifier](https://hl7.org/fhir/R4/datatypes.html#Identifier).

### 2.3. Không biến nhãn tạm thành kết luận chính thức

Có ba mức phát biểu khác nhau:

- “Hai thẻ có cùng chuỗi token” là mô tả một thuộc tính nhìn thấy.
- “Hai thẻ nhất quán theo dữ kiện của đề” là kết quả so sánh một tập thuộc tính đã quy định.
- “Hai hồ sơ thuộc cùng một người và được phép hợp nhất” là kết luận vượt hoàn toàn khỏi dữ liệu và quyền hạn của bài.

Chỉ hai mức đầu có thể xuất hiện trong lời giải. Người học không chọn một thẻ làm hồ sơ chính, không hợp nhất lịch sử và không thay token bằng một mã chính thức tự nghĩ ra.

## 3. Ranh giới giữa năm loại đối tượng

Trên mặt ngoài thẻ, giảng viên in một trong năm nhãn loại dưới đây. Bảng giải thích cách đọc **nhãn trong bài tập**, không mô tả nội dung bên trong một hồ sơ y tế.

| Nhãn loại | Ý nghĩa phân biệt ở mức nghiệp vụ | Ranh giới khi đối chiếu thẻ |
|---|---|---|
| Hồ sơ | Đại diện khái niệm hồ sơ người bệnh trong mô hình của môn học | Không được coi là lịch hẹn, lượt khám, chỉ định hoặc kết quả |
| Lịch hẹn | Đại diện khái niệm một sắp xếp dự kiến | Nhãn này không chứng minh có một lượt khám đã diễn ra |
| Lượt khám | Đại diện khái niệm một lượt hoạt động trong mô hình | Không đồng nhất với hồ sơ tổng thể hay một chỉ định |
| Chỉ định | Đại diện khái niệm một yêu cầu dịch vụ trong mô hình | Không chứng minh có kết quả tương ứng |
| Kết quả | Đại diện khái niệm một sản phẩm kết quả có lịch sử phiên bản | Không cho phép đọc hoặc suy diễn nội dung y khoa |

Việc phân biệt các loại này giúp nhận ra lỗi **gắn nhầm loại đối tượng**. Ví dụ, G-A2 mang nhãn Lịch hẹn trong khi S-A2 mang nhãn Lượt khám. Dù token và dòng lịch sử giống nhau, người học vẫn phải chỉ ra khác biệt về loại; không dùng sự giống nhau của token để xóa ranh giới đó.

Bộ đề không cung cấp quan hệ phụ thuộc giữa năm loại. Không được tự dựng một chuỗi hồ sơ → lịch hẹn → lượt khám → chỉ định → kết quả từ những thẻ có số gần nhau. Số thứ tự mã thẻ chỉ giúp gọi tên vật phẩm học tập.

## 4. Lịch sử phiên bản và cờ là hai chiều độc lập

### 4.1. Đọc lịch sử mà không đọc nội dung

Một nhãn như **D1:v1→v2** có nghĩa rất hẹp:

- D1 là nhãn dòng lịch sử do giảng viên quy định.
- v1 và v2 là ký hiệu phiên bản trong dòng đó.
- Mũi tên là quan hệ kế tiếp đã được in sẵn.

Không có nội dung của v1 hoặc v2. Không có giả định rằng v2 đúng hơn về nghiệp vụ hoặc được phép sử dụng ngoài lớp. Người học chỉ nhận xét nhãn lịch sử có giống nhau hay không.

Hai dòng D3:v1 và D4:v1 có cùng ký hiệu v1 nhưng khác dòng lịch sử. Hai dòng D6:v1 và D6:v1→v2 cùng mang D6 nhưng khác độ đầy đủ của lịch sử được in. Không trường hợp nào cho phép tự chép phần còn thiếu từ thẻ này sang thẻ kia.

FHIR R4 Provenance mô tả nguồn gốc của phiên bản tài nguyên qua hoạt động và các bên liên quan. Bài vận dụng ý tưởng **giữ nguồn gốc cùng phiên bản** để giải thích vì sao không nên làm mất dấu lịch sử khi viết nhận xét. Bài không triển khai tài nguyên, chữ ký, nhật ký hay cơ chế tích hợp FHIR. [HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html).

FHIR R4 còn phân biệt phiên bản bản ghi, phiên bản nghiệp vụ và phiên bản đặc tả. Vì vậy, không gọi v2 trên đạo cụ là “phiên bản FHIR” hoặc bằng chứng nội dung đúng; đây là liên hệ khái niệm, không phải ánh xạ hay hướng dẫn triển khai. [HL7 FHIR R4, Resource — Meta và các loại phiên bản](https://hl7.org/fhir/R4/resource.html#Meta).

### 4.2. Cờ không được suy từ phiên bản

Đề chỉ có hai cờ in sẵn:

| Cờ trên thẻ | Ý nghĩa duy nhất trong bài |
|---|---|
| C0 | Không có cờ lưu ý bổ sung trên thẻ đó |
| C1 | Có cờ lưu ý để giảng viên giải thích khi thảo luận |

C0 không có nghĩa “đã xác minh đúng”. C1 không có nghĩa “sai” hoặc “có vấn đề y khoa”. Cờ chỉ là dữ kiện học tập cần giữ nguyên.

Một cặp có lịch sử giống nhau vẫn có thể khác cờ. Ngược lại, hai thẻ cùng C0 vẫn có thể khác loại, khác lịch sử hoặc thuộc hai bộ đề khác nhau. Nhận xét cần ghi rõ chiều nào nhất quán và chiều nào chưa nhất quán.

### 4.3. Bằng chứng quan sát và nhận xét phải tách nhau

Mặt ngoài thẻ là bằng chứng tĩnh. Lời giải là diễn giải của người học. Khi người học thay đổi nhận xét sau thảo luận, dữ kiện ban đầu trên thẻ vẫn giữ nguyên.

Ví dụ, ban đầu nhận xét “G-A6 khớp S-A6” là thiếu chính xác nếu bỏ qua cờ. Nhận xét sửa lại nên nêu “cùng phạm vi, token, loại và lịch sử; khác cờ C1/C0”. Không được sửa C1 trên thẻ thành C0 để làm cho nhận xét ban đầu trở nên đúng.

## 5. Bộ thẻ hư cấu dùng xuyên suốt

### 5.1. Quy ước chung

Giảng viên cấp **14 thẻ niêm phong**: 7 thẻ giấy ký hiệu G và 7 thẻ sổ bộ ký hiệu S. “Thẻ sổ bộ” chỉ là vật phẩm học tập bằng giấy, không phải bản trích xuất hay giao diện của một sổ thật. Tất cả có nguồn cấp GIANGVIEN và tình trạng niêm phong nguyên vẹn.

Các bảng sau mô tả **mặt ngoài in sẵn của bộ đạo cụ**. Chúng không phải biểu mẫu tiếp nhận, sổ quản lý hoặc cấu trúc để điền dữ liệu thật. Người học không mở thẻ, thêm thuộc tính hoặc thay nhãn. Chỉ các dữ kiện được liệt kê mới được dùng để giải bài.

### 5.2. Bảy thẻ giấy G

| Mã thẻ | Bộ học tập | Token | Nhãn loại | Lịch sử in sẵn | Cờ |
|---|---|---|---|---|---|
| G-A1 | LAB-A | T-01 | Hồ sơ | D1:v1→v2 | C0 |
| G-A2 | LAB-A | T-02 | Lịch hẹn | D2:v1 | C0 |
| G-A3 | LAB-A | T-03 | Lượt khám | D3:v1 | C0 |
| G-A4 | LAB-A | T-04 | Chỉ định | D5:v1 | C0 |
| G-A5 | LAB-A | T-05 | Kết quả | D6:v1→v2 | C0 |
| G-A6 | LAB-A | T-06 | Lịch hẹn | D7:v1 | C1 |
| G-B1 | LAB-B | T-01 | Hồ sơ | D8:v1 | C0 |

### 5.3. Bảy thẻ sổ bộ S

| Mã thẻ | Bộ học tập | Token | Nhãn loại | Lịch sử in sẵn | Cờ |
|---|---|---|---|---|---|
| S-A1 | LAB-A | T-01 | Hồ sơ | D1:v1→v2 | C0 |
| S-A2 | LAB-A | T-02 | Lượt khám | D2:v1 | C0 |
| S-A3a | LAB-A | T-03 | Lượt khám | D3:v1 | C0 |
| S-A3b | LAB-A | T-03 | Lượt khám | D4:v1 | C0 |
| S-A5 | LAB-A | T-05 | Kết quả | D6:v1 | C0 |
| S-A6 | LAB-A | T-06 | Lịch hẹn | D7:v1 | C0 |
| S-B1 | LAB-B | T-01 | Hồ sơ | D8:v1 | C0 |

Không có S-A4. Sự vắng mặt này là dữ kiện có chủ ý của đề. Không tự bổ sung một thẻ để tạo cặp cho G-A4. Không xem S-A3a và S-A3b là hai bản trùng có thể bỏ bớt.

### 5.4. Vai trò trong lớp

- **Giảng viên:** cấp bộ thẻ, quy định ý nghĩa các ký hiệu, giải thích dữ kiện còn thiếu khi thảo luận. Chỉ giảng viên mới có thể cấp một bộ đề mới hoặc thay đổi giả định của một lượt học mới.
- **Người so sánh:** đọc phần mặt ngoài được cấp, mô tả điểm giống và khác, phân loại nhận xét theo tiêu chí của đề.
- **Người phản biện:** kiểm tra lập luận có dùng đúng dữ kiện hay đang suy diễn. Vai trò này không được tự công nhận một cặp mâu thuẫn là nhất quán.

Quyền hạn trên chỉ thuộc hoạt động lớp học. Không có tài khoản, quyền truy cập, cách xác thực, cơ chế vượt quyền hoặc quyền thao tác trên dữ liệu thật được trình bày.

## 6. Cách lập luận trên bộ thẻ tĩnh

### 6.1. Quy tắc phân loại của riêng đề này

Để mỗi thẻ G có đúng một nhãn kết luận chính, đề quy định thứ tự nhận xét sau. Đây là quy ước chấm bài, không phải thuật toán đối sánh hồ sơ người bệnh:

1. Chỉ so sánh với thẻ S cùng nguồn cấp và cùng bộ học tập.
2. Nếu không có thẻ S mang cùng token trong phạm vi đó, nhận xét **Thiếu đối chiếu**.
3. Nếu có cùng token nhưng không có thẻ nào cùng nhãn loại, nhận xét **Khác loại**.
4. Nếu có từ hai thẻ S cùng phạm vi, token và nhãn loại, nhận xét **Nhiều ứng viên**. Không chọn ứng viên dựa vào việc một lịch sử trông giống hơn.
5. Nếu chỉ có một thẻ S đáp ứng phạm vi, token và loại, so sánh toàn bộ nhãn lịch sử. Khác nhau thì nhận xét **Khác lịch sử**.
6. Nếu lịch sử giống nhau, so sánh cờ. Khác cờ thì nhận xét **Khác cờ**.
7. Chỉ khi các chiều trên đều nhất quán mới nhận xét **Nhất quán theo đề**.

Thứ tự này làm cho các nhóm chính không chồng lấn khi đếm. Nếu một thẻ có nhiều dấu hiệu cần bàn luận, có thể mô tả thêm, nhưng không cộng cùng một thẻ vào nhiều nhóm chính.

### 6.2. Vì sao nhiều ứng viên không được tự thu hẹp

Ở G-A3, S-A3a có lịch sử giống G-A3, còn S-A3b có lịch sử khác. Có thể muốn chọn S-A3a ngay. Tuy nhiên, đề quy định token và loại đang dẫn tới **hai ứng viên**, còn không có xác nhận bổ sung nào về quan hệ giữa các vật phẩm.

Điểm cần học là nêu được hai điều cùng lúc:

- Có một ứng viên có lịch sử nhìn giống G-A3.
- Sự tồn tại của ứng viên thứ hai vẫn là mâu thuẫn chưa được giải thích theo quy ước của đề.

Lời giải đúng giữ cả hai nhận xét, không xóa S-A3b và không tuyên bố đã gộp hay làm sạch dữ liệu. Sự giống nhau chỉ ở mặt ngoài thẻ không đủ để kết luận về một người hoặc một đối tượng thật.

### 6.3. Sơ đồ các chiều quan sát

Sơ đồ chỉ tóm tắt việc đọc nhãn trên đạo cụ. Không nhánh nào tương ứng với thao tác trên hệ thống y tế.

```mermaid
flowchart TD
    A["Thẻ G do giảng viên cấp"] --> B["Phạm vi và token in sẵn"]
    B --> C{"Thẻ S cùng phạm vi và token?"}
    C -->|Không có| D["Nhận xét thiếu đối chiếu"]
    C -->|Có| E{"Có cùng nhãn loại?"}
    E -->|Không| F["Nhận xét khác loại"]
    E -->|Có| G{"Một hay nhiều ứng viên cùng loại?"}
    G -->|Nhiều| H["Giữ nhận xét nhiều ứng viên"]
    G -->|Một| I{"Lịch sử giống nhau?"}
    I -->|Không| J["Nhận xét khác lịch sử"]
    I -->|Có| K{"Cờ giống nhau?"}
    K -->|Không| L["Nhận xét khác cờ"]
    K -->|Có| M["Nhất quán theo đề"]
    D --> N["Giữ nguyên mọi thẻ và giới hạn kết luận"]
    F --> N
    H --> N
    J --> N
    L --> N
    M --> N
```

## 7. Sản phẩm mẫu: phân tích trọn bộ thẻ hư cấu

Nên tự viết nhận xét cho bảy thẻ G trước khi đọc phần này. Lời giải chỉ nói về bộ đạo cụ ở mục 5.

**Đầu vào:** Giảng viên đã công bố giả định “đã khôi phục” và cấp đủ 14 thẻ niêm phong ở mục 5, có nguồn GIANGVIEN, thuộc LAB-A hoặc LAB-B. Không có thao tác xác minh mốc khôi phục. **Đầu ra học tập:** Bảy nhận xét chính trong bảng dưới, các số đếm ở mục 7.2 và phát biểu giới hạn ở mục 7.5; không phải biểu mẫu để điền hồ sơ thật. Người so sánh đọc nhãn, người phản biện kiểm tra theo mục 6, rồi cùng giữ lại cả nhận xét nhất quán lẫn các khác biệt chưa được giải thích.

| Thẻ G | Thẻ S liên quan trong đúng phạm vi | Nhận xét chính | Lý do và giới hạn |
|---|---|---|---|
| G-A1 | S-A1 | Nhất quán theo đề | Cùng LAB-A/T-01, loại Hồ sơ, D1:v1→v2 và C0; không kết luận về người thật |
| G-A2 | S-A2 | Khác loại | Cùng LAB-A/T-02 nhưng Lịch hẹn khác Lượt khám; không đổi nhãn để tạo cặp |
| G-A3 | S-A3a, S-A3b | Nhiều ứng viên | Có hai thẻ cùng LAB-A/T-03 và loại Lượt khám; lịch sử giống ở một ứng viên không xóa mâu thuẫn |
| G-A4 | Không có | Thiếu đối chiếu | Không có thẻ S mang LAB-A/T-04; không tự tạo S-A4 |
| G-A5 | S-A5 | Khác lịch sử | D6:v1→v2 khác D6:v1; không sao chép v2 và không sửa một thẻ theo thẻ kia |
| G-A6 | S-A6 | Khác cờ | Cùng LAB-A/T-06, loại Lịch hẹn và D7:v1, nhưng C1 khác C0; giữ nguyên cả hai cờ |
| G-B1 | S-B1 | Nhất quán theo đề | Cùng LAB-B/T-01, loại Hồ sơ, D8:v1 và C0; không ghép chéo sang LAB-A |

### 7.1. Nhận xét về phiên bản ở G-A5

Đề không cho biết vì sao S-A5 chỉ có D6:v1. Có thể xác định khác biệt lịch sử, nhưng không được khẳng định rằng một bên “đã làm mất kết quả” hoặc bên kia “đã điều chỉnh đúng”. Đó đều là câu chuyện tự thêm vào dữ kiện.

Nhãn Kết quả được giữ để người học nhận ra đối tượng kết quả có thể có nhiều phiên bản. Không có giá trị kết quả, nội dung chuyên môn hay quyết định sử dụng kết quả. Quan hệ v1→v2 chỉ là một quan hệ in sẵn cần được giữ khi mô tả khác biệt.

### 7.2. Các số đếm nói gì?

Đơn vị đếm là **thẻ G**, không phải số thẻ S và không phải số đối tượng thật:

| Chỉ số học tập | Giá trị | Cách hiểu được phép |
|---|---|---|
| Thẻ G đã được phân loại | 7/7 | Mỗi thẻ giấy của đề có một nhận xét chính |
| Nhất quán theo đề | 2/7 | G-A1 và G-B1 nhất quán ở các chiều đã cho |
| Cần giữ nhận xét khác biệt | 5/7 | G-A2 đến G-A6 còn khác biệt hoặc thiếu căn cứ |
| Tổng nhóm nhận xét chính | 2 + 1 + 1 + 1 + 1 + 1 = 7 | Không bỏ sót và không đếm lặp thẻ G |

Tỷ lệ đã phân loại là 100%, nhưng tỷ lệ nhất quán theo đề chỉ là 2/7, xấp xỉ 28,57%. Hai tỷ lệ không thay thế nhau. Không chỉ số nào chứng minh một hệ thống đã sẵn sàng vận hành hoặc dữ liệu thật đã được xác minh.

Có bảy thẻ S không có nghĩa sẽ tạo được bảy cặp nhất quán. Một token có thể dẫn tới nhiều thẻ S, trong khi token khác không có thẻ S nào. Tổng số vật phẩm bằng nhau không chứng minh quan hệ giữa chúng đầy đủ.

### 7.3. Các điểm phân tích thiết kế

1. **Phạm vi đứng trước chuỗi token:** LAB-A/T-01 và LAB-B/T-01 được đọc riêng để tránh ghép chéo G-A1 với S-B1. Đây là lựa chọn của bộ đề, không phải bằng chứng nhận dạng người bệnh.
2. **Số ứng viên được xét trước lịch sử:** G-A3 giữ nhận xét Nhiều ứng viên dù S-A3a giống D3:v1. Cách này làm lộ điểm chưa đủ căn cứ thay vì tạo một liên kết có vẻ thuyết phục rồi giấu S-A3b.
3. **Loại, lịch sử và cờ là các chiều độc lập:** G-A2 không vượt qua khác loại nhờ token giống; G-A5 không vượt qua khác lịch sử nhờ C0; G-A6 không vượt qua khác cờ nhờ D7:v1 giống nhau.
4. **Một thẻ G có một nhãn chính:** Quy ước ưu tiên giúp tổng sáu nhóm bằng bảy, nhưng vẫn cho phép mô tả dấu hiệu phụ. Mức bao phủ 7/7 và mức nhất quán 2/7 trả lời hai câu hỏi khác nhau nên phải báo riêng.

### 7.4. Tiêu chí chấp nhận lời giải mẫu

Các tiêu chí Given–When–Then chỉ kiểm tra lời giải trên đạo cụ cố định, không phải điều kiện chấp nhận một hồ sơ hay hệ thống y tế.

| Mã | Given — dữ kiện đã cấp | When — việc đọc nhãn trong lớp | Then — nhận xét cần có |
|---|---|---|---|
| AC-1 | G-A1 và S-A1 cùng phạm vi, token, loại, lịch sử, cờ | So sánh đủ các chiều | Nhất quán theo đề; không tuyên bố cùng một người thật |
| AC-2 | G-A2 là Lịch hẹn, S-A2 là Lượt khám | Token T-02 giống nhau | Khác loại; không đổi nhãn để làm cho giống |
| AC-3 | G-A3 có S-A3a và S-A3b cùng phạm vi, token, loại | Một ứng viên có lịch sử giống hơn | Nhiều ứng viên; cả hai thẻ S vẫn được nhắc đến |
| AC-4 | Không có S-A4 trong bộ đề | Đọc G-A4 có LAB-A/T-04 | Thiếu đối chiếu; không tạo thẻ thay thế trong lời giải |
| AC-5 | G-A5 và S-A5 cùng C0 nhưng khác lịch sử D6 | So sánh toàn bộ nhãn lịch sử | Khác lịch sử; không tự sao chép v2 hoặc suy ra bản nào đúng |
| AC-6 | G-A6 và S-A6 cùng D7:v1 nhưng khác C1/C0 | So sánh cờ sau lịch sử | Khác cờ; không xóa cờ vì các chiều khác đã giống |

### 7.5. Kết thúc ví dụ và giữ nhánh ngoại lệ

Sau khi người phản biện kiểm tra từng lý do, kết luận là: “Đã phân loại 7/7 thẻ G; 2/7 nhất quán theo đề và 5/7 còn khác biệt hoặc thiếu căn cứ; mọi đạo cụ giữ nguyên.” G-B1 chỉ được nhận xét cùng S-B1 trong LAB-B. Các trường hợp G-A3 nhiều ứng viên và G-A4 thiếu đối chiếu vẫn được giữ trong sản phẩm cuối, không được biến thành cặp nhất quán để nâng tỷ lệ.

Nếu một mặt ngoài không đọc được hoặc thiếu nhãn, điều kiện đầu vào của ví dụ đầy đủ không còn được đáp ứng. Khi đó chỉ nêu giới hạn bằng chứng và để giảng viên quyết định về đạo cụ; không áp dụng bừa nhãn Nhất quán theo đề, không mở niêm phong và không lấy kết luận 2/7 của bộ đầy đủ làm kết quả cho bộ thiếu dữ kiện.

## 8. Ngoại lệ và những điều không được tự suy diễn

### 8.1. Giới hạn bằng chứng nhìn thấy

Nếu giảng viên đưa một thẻ có mặt ngoài không đọc được, thiếu nhãn hoặc không còn nguyên niêm phong, đó là tình huống thiếu dữ kiện của lớp học. Người học nêu đúng giới hạn và để giảng viên quyết định có cấp đạo cụ thay thế hay không. Không mở thẻ hoặc dùng câu chuyện tưởng tượng để điền phần thiếu.

Một thẻ mới do giảng viên cấp thuộc một phiên bản đề khác phải được phân biệt với bộ cũ. Nhận xét cũ không bị xóa khỏi phần thảo luận chỉ vì bài tập đã có dữ kiện mới. Người học cũng không cộng số đếm của hai bộ đề độc lập thành một kết quả chung.

### 8.2. Ranh giới với các nghiệp vụ khác trong module

- Hai nhãn Hồ sơ giống nhau không phải cơ sở để gộp hồ sơ trùng. Bài không có dữ liệu nhận dạng hoặc quyết định hợp nhất.
- Hai nhãn Lịch hẹn giống nhau không chứng minh đặt trùng lịch. Bài không có thông tin lịch hoặc quyết định sắp xếp.
- Nhãn Chỉ định không chứng minh dịch vụ đã được thực hiện, đã thu tiền hay được phép hủy.
- Nhãn Kết quả cùng lịch sử phiên bản không xác nhận tính đúng đắn của nội dung chuyên môn.
- Cờ học tập không xác lập quyền truy cập, trách nhiệm chi trả hay chấp thuận thay đổi dữ liệu.

Giữ những ranh giới này giúp nội dung tập trung vào nghiệp vụ y tế mà không biến bài tập phân tích thành hướng dẫn vận hành hoặc quyết định chuyên môn.

## 9. Yêu cầu đối với một lời giải có căn cứ

Một lời giải tốt cần thể hiện rõ:

1. **Đúng phạm vi phát biểu:** chỉ nói về các thẻ hư cấu được cấp, không gọi token là danh tính người bệnh.
2. **Đủ chiều so sánh:** không bỏ phạm vi, loại, lịch sử hoặc cờ chỉ vì token đã giống nhau.
3. **Giữ mâu thuẫn:** nêu được thẻ thiếu, thẻ nhiều ứng viên và các nhãn khác nhau mà không tự sửa đạo cụ.
4. **Giữ nguồn gốc:** khi nhắc một lịch sử, gọi đúng thẻ và đúng dòng D đi kèm.
5. **Đếm minh bạch:** bảy thẻ G có bảy nhận xét chính; nêu riêng hai nhất quán và năm còn khác biệt.
6. **Không vượt thẩm quyền học tập:** không mở niêm phong, truy cập hệ thống, dùng dữ liệu thật hoặc đề xuất xử lý người bệnh, dịch vụ hay tiền.

Một phát biểu tổng kết phù hợp cho bộ đề là:

> Đã phân loại đủ 7 thẻ G của LAB-A và LAB-B theo quy ước lớp học. Có 2 thẻ nhất quán theo các nhãn được cung cấp và 5 thẻ có khác biệt hoặc thiếu căn cứ. Mọi thẻ, lịch sử và cờ giữ nguyên. Kết quả này không phải xác nhận về hồ sơ thật hoặc tình trạng khôi phục hệ thống.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân nhầm lẫn | Hệ quả trong lời giải | Cách sửa cụ thể |
|---|---|---|---|
| Trùng token là cùng đối tượng | Đọc mỗi T-01 mà bỏ phạm vi | Bỏ qua LAB-A/LAB-B và loại thẻ | Nêu phạm vi, token và loại trước khi bàn lịch sử; G-A1 không ghép với S-B1 |
| Số thẻ gần nhau là có quan hệ | Coi số thứ tự vật phẩm là quan hệ nghiệp vụ | Tự nối lịch hẹn với lượt khám hoặc chỉ định | Chỉ nói về quan hệ đã được đề cung cấp; A2/A3 không tự tạo một chuỗi hoạt động |
| Cùng v1 là cùng lịch sử | Đọc phiên bản rời khỏi nhãn dòng D | Bỏ mất D3/D4 | Ghi cả nhãn dòng lịch sử và phiên bản; D3:v1 khác D4:v1 |
| Có thẻ giống hơn thì chọn luôn | Dùng một điểm giống để che số ứng viên | Tự loại một ứng viên ở G-A3 | Giữ nhận xét nhiều ứng viên theo quy ước đề; nêu cả S-A3a và S-A3b |
| Bản dài hơn chắc chắn đúng | Đồng nhất độ dài nhãn với thẩm quyền nội dung | Biến G-A5 thành quyết định sửa dữ liệu | Chỉ nêu khác biệt lịch sử, không quyết định nội dung đúng; giữ D6:v1→v2 và D6:v1 nguyên trạng |
| C0 là đã được xác minh | Đọc cờ lưu ý như dấu phê duyệt | Biến một cờ thành phê duyệt | Đọc C0 đúng là không có cờ lưu ý bổ sung trên thẻ; G-A5 vẫn Khác lịch sử |
| Đã phân loại hết là đã hoàn thành đối chiếu | Gộp mức bao phủ với mức nhất quán | Che năm thẻ còn khác biệt | Tách mức bao phủ khỏi mức nhất quán; ghi 7/7 đã phân loại và 2/7 nhất quán |
| Sổ bộ luôn là nguồn đúng tuyệt đối | Tự thêm thứ bậc thẩm quyền không có trong đề | Sửa thẻ G theo thẻ S | Không thẻ nào được đề mặc định có thẩm quyền cao hơn; mô tả khác biệt thay vì sửa nhãn |

## Bài thực hành

Mỗi bài độc lập, dùng dữ kiện mặt ngoài của các thẻ niêm phong hư cấu do giảng viên cấp ở mục 5. Không cần kết quả bài trước, không thay nhãn, không mở thẻ và không dùng hồ sơ thật. Nguồn cấp của tất cả thẻ đều là GIANGVIEN.

1. **Phạm vi token — cơ bản.** G-A1 là LAB-A/T-01, Hồ sơ, D1:v1→v2, C0. S-A1 có cùng các nhãn này; S-B1 là LAB-B/T-01, Hồ sơ, D8:v1, C0. Viết ba câu: thẻ nào nằm trong phạm vi so sánh với G-A1, vì sao thẻ còn lại bị loại khỏi phạm vi, và vì sao T-01 không xác nhận danh tính người bệnh.
2. **Nhiều ứng viên — trường hợp biên.** G-A3 là LAB-A/T-03, Lượt khám, D3:v1, C0. S-A3a có cùng nhãn; S-A3b có cùng bộ, token, loại, cờ nhưng lịch sử D4:v1. Nêu nhãn nhận xét chính, liệt kê đủ ứng viên và phản biện câu “chọn S-A3a vì giống lịch sử”. Đầu ra là một nhận xét có lý do, không phải quyết định liên kết hay hợp nhất.
3. **Hai chiều khác biệt — phân tích độc lập.** Cặp thứ nhất: G-A5/S-A5 đều LAB-A/T-05, Kết quả, C0; lịch sử lần lượt D6:v1→v2 và D6:v1. Cặp thứ hai: G-A6/S-A6 đều LAB-A/T-06, Lịch hẹn, D7:v1; cờ lần lượt C1 và C0. Viết riêng nhãn chính và một câu giải thích cho mỗi cặp, rồi bác bỏ hai suy luận “cùng C0 thì hết khác lịch sử” và “cùng lịch sử thì có thể bỏ C1”. Không cộng hai cặp thành một lịch sử.
4. **Nhận xét toàn bộ — tổng hợp.** Dùng nguyên 14 thẻ ở mục 5 và quy ước mục 6, viết đủ bảy nhãn chính theo mã G, tổng số mỗi nhóm trong sáu nhóm nhận xét, tỷ lệ đã phân loại và tỷ lệ nhất quán. Viết thêm một câu giới hạn để người đọc không nhầm đây là xác nhận khôi phục hoặc xác minh hồ sơ thật. Tổng sáu nhóm phải đúng bảy, không đếm theo số thẻ S.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. S-A1 nằm trong phạm vi GIANGVIEN/LAB-A của G-A1, còn S-B1 thuộc LAB-B nên không thuộc phạm vi so sánh dù cùng T-01. D1:v1→v2 của G-A1 cũng khác D8:v1 của S-B1 nhưng không cần dùng điểm này để bỏ qua kiểm tra phạm vi. T-01 chỉ là nhãn trên đạo cụ, không chứa bằng chứng nhận dạng người bệnh; G-A1/S-A1 chỉ có thể được gọi là Nhất quán theo đề.
2. Nhãn chính là **Nhiều ứng viên**, gồm S-A3a và S-A3b, vì cả hai cùng phạm vi, token và loại với G-A3. Có thể nêu S-A3a giống lịch sử hơn, nhưng quy ước chấm bài xét số ứng viên trước lịch sử; không có dữ kiện nào cho phép bỏ S-A3b hoặc xác nhận một liên kết.
3. Cặp G-A5/S-A5 là **Khác lịch sử**: cùng D6 nhưng D6:v1→v2 khác D6:v1. C0 ở cả hai không sửa được khác biệt ấy vì cờ là chiều độc lập. Cặp G-A6/S-A6 là **Khác cờ**: lịch sử D7:v1 giống nhau nhưng C1 khác C0. C1 là dữ kiện học tập cần giữ, không phải nội dung được phép xóa khi lịch sử giống.
4. G-A1: Nhất quán theo đề; G-A2: Khác loại; G-A3: Nhiều ứng viên; G-A4: Thiếu đối chiếu; G-A5: Khác lịch sử; G-A6: Khác cờ; G-B1: Nhất quán theo đề. Tổng nhóm: Nhất quán theo đề = 2; Khác loại = 1; Nhiều ứng viên = 1; Thiếu đối chiếu = 1; Khác lịch sử = 1; Khác cờ = 1. Tổng 2 + 1 + 1 + 1 + 1 + 1 = 7 thẻ G. Đã phân loại = 7/7 = 100%; nhất quán theo đề = 2/7 ≈ 28,57%; năm thẻ còn lại vẫn giữ khác biệt hoặc thiếu căn cứ. Câu giới hạn: “Các số chỉ mô tả bộ đạo cụ được cấp, không xác nhận hồ sơ thật đã đúng hay hệ thống đã khôi phục.” Hai tỷ lệ khác ý nghĩa vì việc đặt được nhãn không làm biến mất khác biệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không ghép G-A1 với S-B1 dù cả hai cùng có T-01 và nhãn Hồ sơ?
2. Vì sao không chọn S-A3a làm đáp án cuối cùng cho G-A3 chỉ vì cùng D3:v1?
3. G-A5 và S-A5 cùng mang C0. Điều đó có xóa được khác biệt D6:v1→v2 so với D6:v1 không?
4. Có thể báo “đã đối chiếu thành công 100%” sau khi viết đủ bảy nhận xét không? Hãy chỉ rõ mẫu số và ý nghĩa của từng con số.
5. Nếu nhãn loại trên mặt ngoài một đạo cụ không đọc được, vì sao không được suy ra nó là Hồ sơ chỉ từ token hoặc mở niêm phong để tìm thêm bằng chứng?
6. Vì sao nhãn Lịch hẹn không chứng minh đã có Lượt khám, và nhãn Chỉ định không chứng minh đã có Kết quả hoặc đã phát sinh trách nhiệm chi trả?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hai thẻ thuộc hai bộ khác nhau; token phải được đọc trong phạm vi của nó. Hơn nữa, lịch sử D1 và D8 cũng khác.
2. Theo quy ước đề, có hai ứng viên cùng phạm vi, token và loại. Một nét giống ở lịch sử không cho phép bỏ ứng viên còn lại hoặc tự xác nhận liên kết.
3. Không. Cờ và lịch sử là hai chiều độc lập; nhận xét chính của G-A5 vẫn là Khác lịch sử.
4. Không. Có thể báo đã phân loại 7/7 thẻ G, nhưng chỉ 2/7 nhất quán theo đề. Từ “thành công” không nêu tiêu chí sẽ khiến người đọc hiểu nhầm rằng mọi khác biệt đã được giải thích.
5. Token không xác lập loại đối tượng, và dữ kiện bên trong không thuộc phạm vi được cấp cho người học. Cần nêu thiếu bằng chứng nhìn thấy, giữ nguyên niêm phong và để giảng viên quyết định có cấp đạo cụ thay thế hay không; đoán một loại sẽ tạo kết luận không có căn cứ.
6. Đó là các loại đối tượng khác nhau; bộ đề không cung cấp quan hệ phụ thuộc, tình trạng hoạt động hay thông tin tài chính. Suy từ nhãn này sang nhãn kia sẽ tự thêm dữ kiện, nên không được dùng chúng để kết luận về hoạt động thật, quyền truy cập hoặc bên chịu tiền.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ nguyên H1 và chỉ dùng 14 thẻ niêm phong hư cấu do giảng viên cấp ở mục 5 cho ví dụ đầy đủ.
- [ ] Phân biệt mã vật phẩm G/S với token tạm và với kết luận so sánh; không gọi T-01 là danh tính người bệnh.
- [ ] Đọc đủ nguồn GIANGVIEN và bộ LAB-A/LAB-B trước khi so sánh token; không ghép chéo hai bộ.
- [ ] Giữ năm nhãn Hồ sơ, Lịch hẹn, Lượt khám, Chỉ định, Kết quả độc lập; không suy ra một chuỗi hoạt động từ số thẻ.
- [ ] Nêu cả S-A3a và S-A3b ở G-A3, không chọn theo lịch sử giống hơn và không bỏ bớt ứng viên.
- [ ] Giữ thiếu đối chiếu ở G-A4; không tạo S-A4 hoặc lấy một thẻ khác loại làm vật thay thế.
- [ ] Ghi nguyên D6:v1→v2 so với D6:v1 ở G-A5 và C1/C0 ở G-A6, không sửa thẻ cho giống nhau.
- [ ] Tổng sáu nhóm bằng 7 thẻ G, với 2 nhất quán và 5 khác biệt hoặc thiếu căn cứ; không dùng 7 thẻ S làm mẫu số.
- [ ] Báo riêng 7/7 đã phân loại và 2/7 nhất quán theo đề; không biến 100% bao phủ thành xác nhận khôi phục.
- [ ] Với nhãn không đọc được, chỉ nêu giới hạn bằng chứng và vai trò giảng viên; không mở niêm phong hoặc tự bổ sung dữ kiện.
- [ ] Có đáp án 1–4 cho bài thực hành và 1–6 cho tự kiểm tra, nằm trong các khối ẩn đáp án đóng mở đầy đủ.
- [ ] Các nguồn chính thống chỉ hỗ trợ khái niệm; không trình bày quy tắc lớp học như quy trình vận hành thật, hướng dẫn kỹ thuật, chuyên môn, pháp lý hay thanh toán.

## Tài liệu tham khảo

- [HL7 FHIR R4 v4.0.1, Identifier](https://hl7.org/fhir/R4/datatypes.html#Identifier): tham khảo khái niệm không gian mã, giá trị mã và mục đích dùng tạm. Bộ token LAB-A/LAB-B là thiết kế của bài tập, không phải quy định của HL7.
- [HL7 FHIR R4 v4.0.1, Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo khái niệm nguồn gốc gắn với phiên bản. Nhãn dòng lịch sử D và cờ C của bài không phải mô hình triển khai tài nguyên này.
- [HL7 FHIR R4 v4.0.1, Resource — Meta và phân biệt các loại phiên bản](https://hl7.org/fhir/R4/resource.html#Meta): tra cứu sự phân biệt phiên bản bản ghi, phiên bản nghiệp vụ và phiên bản đặc tả. Dùng để tránh suy diễn từ ký hiệu v1/v2 của đạo cụ, không để thiết kế thao tác dữ liệu.

Ba nguồn được dùng ở mức khái niệm. Chúng không xác nhận bộ quy tắc phân loại đạo cụ là quy trình đối chiếu hồ sơ, hướng dẫn lâm sàng, quy định pháp lý hay kế hoạch khôi phục cho bất kỳ cơ sở y tế nào. Các trang đã được mở để đối chiếu khái niệm; bộ quy tắc, ký hiệu và số đếm trong ví dụ là của riêng bài tập.
