# Cấu trúc năm học và các loại kỳ học

> **Trọng tâm bài học:** Phân tích cấu trúc năm học và các loại kỳ để xác định đúng nguồn gốc lớp học phần, lần đăng ký, lần thi và kết quả. **Nguyên tắc cốt lõi:** Mỗi quyết định phải dùng chương trình áp dụng theo khóa, chính sách của đúng cơ sở và phiên bản lịch có hiệu lực; ngày xử lý hay tên gọi kỳ không tự quyết định quyền học vụ.

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Mô tả quan hệ giữa năm học, kỳ học, kỳ thành phần và các mốc học vụ.
- Phân biệt kỳ học với đợt đăng ký, lịch học, đợt thi và thời gian xử lý kết quả.
- Xác định một lớp học phần thuộc kỳ nào, theo lịch nào và chịu chính sách nào.
- Phân tích tác động của kỳ học đến điều kiện đăng ký, học lại, điểm, học phí và xét tốt nghiệp.
- Kiểm chứng các trường hợp giao nhau giữa hai kỳ mà không làm mất lịch sử học tập.

Bài thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung vào nghiệp vụ quản lý đào tạo. Các khái niệm BA cơ bản không được nhắc lại.

> **Phạm vi ví dụ:** Cơ sở đào tạo Hòa Minh, mã `HM`, cùng mọi mã, thời hạn và quy tắc trong bài là tình huống giả định để học phân tích nghiệp vụ. Chính sách minh họa là `HM-DH-QC2027.1`, áp dụng cho chương trình đại học CNTT, khóa tuyển sinh 2027. Đây không phải quy định chung của các trường hoặc quy định pháp luật. Khi áp dụng thực tế, phải đối chiếu văn bản của đúng cơ sở, đối tượng và phiên bản còn hiệu lực.

## 1. Năm học tổ chức hoạt động nào?

Năm học là khung quản lý để cơ sở đào tạo tổ chức các kỳ, phân bổ nguồn lực và tổng hợp kết quả đào tạo. Nhãn “2027–2028” biểu thị một năm học theo cách đặt tên của trường; nó không tự xác định ngày bắt đầu, ngày kết thúc hay số kỳ.

Một cơ sở có thể dùng:

- Một lịch chung cho toàn trường.
- Các lịch khác nhau theo bậc học, chương trình, cơ sở học hoặc hình thức đào tạo.
- Một lịch khung và các lịch triển khai riêng có liên hệ với lịch khung.

Ví dụ, chương trình đại học chính quy bắt đầu vào tháng 9, còn một chương trình liên kết có đợt nhập học vào tháng 1. Hai chương trình có thể dùng cùng nhãn năm học nhưng không cùng các khoảng giảng dạy.

Vì vậy, câu “sinh viên đang học kỳ 1” chưa đủ để ra quyết định. Cần biết:

1. Kỳ nào, thuộc năm học nào?
2. Kỳ đó dành cho đối tượng nào?
3. Lịch phiên bản nào đã được công bố?
4. Chính sách học vụ và chương trình theo khóa nào được áp dụng?

### 1.1. Các đối tượng cần phân biệt

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ trong tình huống HM |
|---|---|---|
| Năm học | Khung tổ chức các kỳ và tổng hợp hoạt động | `HM-NH2027-2028` |
| Kỳ học | Đơn vị tổ chức đào tạo có định danh, phạm vi áp dụng và các mốc riêng | `HM-2027-2028-K2` |
| Học phần | Đơn vị kiến thức trong danh mục và chương trình đào tạo | `CS101` Nhập môn lập trình |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ cụ thể | `CS101-K2-01` |
| Lần đăng ký | Bản ghi một sinh viên đăng ký một lớp học phần, có trạng thái và lịch sử | Sinh viên An đăng ký `CS101-K2-01` để học lại |
| Lần thi | Một lần dự thi hoặc đánh giá có định danh riêng | Lần thi cuối kỳ của An cho lớp `CS101-K2-01` |
| Mốc hoặc khoảng học vụ | Thời điểm hay cửa sổ phục vụ một công việc trong kỳ | Hạn thêm lớp; thời gian giảng dạy; thời gian thi |
| Khóa tuyển sinh | Nhóm đầu vào thường dùng để xác định chương trình áp dụng | Khóa 2027, chương trình `CT-CNTT-K2027-v1` |

Một lần đăng ký ở kỳ sau không được tạo bằng cách chuyển kỳ của bản ghi đã trượt ở kỳ trước. Một lần thi lại cũng không tự động tạo ra một kỳ học hay một lần đăng ký học lại. Cách liên kết thi lại với hồ sơ học tập phải theo chính sách của trường.

### 1.2. “Kỳ 1” khác “học kỳ thứ nhất của sinh viên”

“Kỳ 1 năm học 2027–2028” là một kỳ của cơ sở đào tạo. “Học kỳ thứ ba trong tiến độ chương trình” là vị trí học tập dự kiến của sinh viên.

Sinh viên bảo lưu một kỳ có thể trở lại vào kỳ 1 của trường nhưng đang học các học phần dự kiến ở học kỳ thứ ba của chương trình. Không nên suy chương trình áp dụng, quyền đăng ký hoặc số tín chỉ tích lũy chỉ từ số thứ tự kỳ.

## 2. Cấu trúc năm học, kỳ học và các lớp học phần

Một mô hình nghiệp vụ cơ bản:

```mermaid
flowchart TD
    A[Năm học] --> B[Kỳ học]
    B --> C[Kỳ thành phần nếu có]
    B --> D[Các mốc và cửa sổ học vụ]
    B --> E[Lớp học phần]
    C -. gắn trực tiếp khi tổ chức theo kỳ thành phần .-> E
    F[Học phần] --> E
    G[Chương trình áp dụng theo khóa] --> H[Điều kiện và phạm vi học phần]
    H --> I[Kiểm tra đăng ký]
    E --> I
    I --> J[Lần đăng ký của sinh viên]
    J --> K[Các lần thi hoặc đánh giá]
```

Các mũi tên chỉ quan hệ nghiệp vụ, không quy định thiết kế bảng dữ liệu.

Nếu một kỳ dài được chia thành hai kỳ thành phần, trường cần quy định rõ:

- Lớp gắn trực tiếp với kỳ dài hay với kỳ thành phần.
- Hạn đăng ký, rút học phần và khóa điểm theo cấp nào.
- Giới hạn tín chỉ được tính trên từng kỳ thành phần, toàn kỳ dài hay cả hai.
- Kết quả được tổng hợp lên cấp cha như thế nào.

Một lớp đã gắn với kỳ thành phần phải có quan hệ suy ra được với kỳ cha. Không ghi nhận cùng lần đăng ký hai lần để biểu diễn cả hai cấp. Khi báo cáo toàn kỳ, cộng các lần đăng ký phân biệt thuộc phạm vi đó, không cộng số tổng hợp cấp cha thêm lần nữa vào tổng cấp con.

## 3. Các loại kỳ học thường gặp

Tên gọi khác nhau giữa các cơ sở. Phân loại dưới đây là khung để hỏi đúng nghiệp vụ, không phải danh sách bắt buộc cho mọi trường.

| Cách tổ chức | Đặc điểm | Những quyết định cần làm rõ |
|---|---|---|
| Học kỳ chính | Kỳ trong tiến độ đào tạo thông thường của chương trình | Đối tượng được đăng ký, tải học tập, lớp bắt buộc, cách tính kết quả kỳ |
| Kỳ hè hoặc kỳ phụ | Kỳ bổ sung, có thể dùng để học lại, cải thiện hoặc học theo kế hoạch được phép | Có giới hạn đối tượng không; có mở học phần mới không; giới hạn tín chỉ và học phí nào |
| Hệ ba kỳ hoặc nhiều kỳ chính | Năm học có ba hay nhiều kỳ theo cấu trúc chương trình | Không được mặc định kỳ thứ ba là kỳ phụ hoặc có quy tắc như kỳ hè |
| Kỳ ngắn, học theo khối | Thời gian học tập trung cho một nhóm học phần | Khối có là kỳ độc lập không; lịch học có chồng lấn; tổng tải học tập tính thế nào |
| Kỳ thành phần | Phần của một kỳ dài, chẳng hạn nửa đầu và nửa sau | Quy tắc của kỳ cha và kỳ con, mốc riêng, cách tránh tính trùng |
| Kỳ thực tập, thực tế hoặc nghiên cứu | Đợt tổ chức đào tạo theo hình thức chuyên biệt | Có phải kỳ riêng hay chỉ là loại hoạt động của lớp; cách theo dõi tiến độ và đánh giá |
| Lịch theo đợt nhập học hoặc cuốn chiếu | Các nhóm bắt đầu ở những thời điểm khác nhau | Cách gán năm học, kỳ, khóa và cửa sổ học vụ cho từng nhóm |

### Những tên gọi không đủ để kết luận là một kỳ

- **Đợt đăng ký:** khoảng cho phép thực hiện đăng ký vào một hay nhiều kỳ.
- **Đợt thi lại:** khoảng tổ chức các lần thi bổ sung theo chính sách.
- **Tuần định hướng:** hoạt động đầu khóa, có thể thuộc lịch năm học nhưng không phải kỳ.
- **Đợt xét tốt nghiệp:** đợt ra quyết định xét điều kiện, có thể nhận kết quả của nhiều kỳ.
- **Đợt thu học phí:** mốc tài chính; không nhất thiết trùng ranh giới kỳ học.

Ví dụ, trường tổ chức thi lại học phần của kỳ 1 trong tháng 2, khi kỳ 2 đã bắt đầu. Kết quả thi lại vẫn phải truy về lần đăng ký hoặc hồ sơ học tập mà chính sách quy định; không đổi nguồn gốc sang kỳ 2 chỉ vì ngày thi nằm trong tháng 2.

## 4. Ví dụ cấu trúc năm học của HM

### 4.1. Phạm vi áp dụng

| Thành phần | Giá trị giả định |
|---|---|
| Cơ sở đào tạo | `HM` |
| Đối tượng | Đại học CNTT chính quy, khóa 2027 |
| Chương trình áp dụng | `CT-CNTT-K2027-v1` |
| Chính sách học vụ | `HM-DH-QC2027.1` |
| Năm học | `HM-NH2027-2028`, từ 01/09/2027 đến hết 31/08/2028 |
| Lịch được công bố | `HM-CAL-2027-2028-v1` |
| Múi giờ của các mốc | `Asia/Ho_Chi_Minh` |

### 4.2. Các kỳ trong lịch mẫu

| Kỳ | Loại | Giảng dạy | Thi cuối kỳ dự kiến | Hạn công bố điểm lần đầu |
|---|---|---|---|---|
| `HM-2027-2028-K1` | Chính | 06/09–26/12/2027 | 03–16/01/2028 | 23/01/2028 |
| `HM-2027-2028-K2` | Chính | 31/01–21/05/2028 | 29/05–11/06/2028 | 18/06/2028 |
| `HM-2027-2028-HE` | Phụ | 26/06–20/08/2028 | 21–27/08/2028 | 03/09/2028 |

Các ngày trong bảng chỉ mô tả lịch mẫu. Khoảng giảng dạy, khoảng thi và hạn công bố điểm là các thuộc tính khác nhau, không phải ba định nghĩa cạnh tranh về ngày kết thúc kỳ.

Điểm kỳ hè công bố ngày 03/09/2028 vẫn thuộc kỳ hè năm học 2027–2028. Không tự chuyển sang năm học tiếp theo theo ngày nhập điểm. Trong tình huống này, HM cho phép một số công việc kết quả kéo dài sau ngày kết thúc khung năm học; phạm vi được phép cần được xác nhận trong lịch và chính sách của trường.

### 4.3. Một kỳ có nhiều cửa sổ

Đối với kỳ hè, HM quy định riêng:

| Cửa sổ hoặc mốc | Quy tắc minh họa |
|---|---|
| Đăng ký chính thức | Từ 08:00 ngày 20/06 đến trước 17:00 ngày 24/06/2028 |
| Thêm hoặc đổi lớp | Từ 08:00 ngày 26/06 đến trước 17:00 ngày 30/06/2028 |
| Rút học phần | Theo mốc riêng được công bố; không mặc định bằng hạn thêm lớp |
| Giảng dạy | Theo ngày học thực tế của từng lớp trong khoảng kỳ hè |
| Phúc khảo | Theo thời điểm công bố điểm của từng kết quả và chính sách phúc khảo |
| Xét tốt nghiệp | Theo đợt xét có ngày chốt dữ liệu riêng |

Cửa sổ đăng ký được hiểu là khoảng **bao gồm mốc bắt đầu, không bao gồm mốc kết thúc**. Yêu cầu đến đúng 17:00 ngày 24/06 đã ngoài đợt đăng ký chính thức này. Trường phải công bố mốc được dùng để xét hạn: lúc tiếp nhận yêu cầu, lúc xác nhận đăng ký hay một mốc khác. HM dùng thời điểm hệ thống tiếp nhận yêu cầu hợp lệ cho kiểm tra hạn; chỗ học chỉ được xác nhận khi nghiệp vụ giữ chỗ hoàn tất.

Một yêu cầu được tiếp nhận đúng hạn chưa đồng nghĩa có suất. Người học còn phải thỏa điều kiện, không trùng lịch và còn chỗ theo quy tắc cấp suất.

## 5. Lịch học vụ khác lịch học và lịch thi

**Lịch học vụ** xác định các khung và mốc quản lý. **Lịch học** mô tả các buổi học cụ thể của lớp. **Lịch thi** mô tả các ca thi cụ thể.

Ví dụ, khoảng giảng dạy kỳ hè kéo dài từ 26/06 đến 20/08 không có nghĩa mọi lớp học cùng số tuần hoặc cùng ngày. Một lớp có thể:

- Chỉ học trong bốn tuần đầu.
- Học vào các tuần xen kẽ.
- Có lịch thực hành tách khỏi lịch lý thuyết.
- Có buổi học bù ngoài mẫu lặp ban đầu theo quyết định được phép.

Kiểm tra trùng lịch phải xét các buổi thực sự giao nhau về ngày và giờ, với điều kiện nghiệp vụ về hình thức học hoặc thời gian di chuyển nếu trường có quy định. Hai lớp cùng kỳ chưa chắc trùng. Hai lớp khác kỳ vẫn có thể trùng.

Ví dụ:

- Lớp A và B đều học thứ Ba, 08:00–10:00, nhưng A học tháng 6 còn B học tháng 8: không kết luận trùng chỉ từ thứ và giờ.
- Lớp A thuộc cuối kỳ 2, lớp B thuộc đầu kỳ hè và có cùng một buổi học bù: cần kiểm tra dù mã kỳ khác nhau.
- Lớp C có lịch học không trùng nhưng ca thi trùng với lớp D: phải xử lý xung đột thi riêng, không coi kiểm tra lịch học là đã đủ.

Một quy tắc “hai lớp thuộc hai kỳ khác nhau thì bỏ qua kiểm tra lịch” dễ tạo đăng ký không thể thực hiện được.

## 6. Những định danh và phạm vi phải được giữ riêng

### 6.1. Mã kỳ và nhãn hiển thị

Nhãn “Kỳ hè 2028” phục vụ người dùng. Định danh kỳ phục vụ việc liên kết và truy vết.

Không nên dùng riêng nhãn “Kỳ 1” làm khóa chung cho mọi trường, mọi chương trình và mọi năm. Một mã nghiệp vụ có thể kết hợp cơ sở, năm học và ký hiệu kỳ, nhưng hệ thống vẫn phải lưu quan hệ rõ ràng thay vì chỉ tách chuỗi để suy nghĩa.

Một kỳ nên xác định được tối thiểu:

| Nhóm dữ liệu | Nội dung cần biết |
|---|---|
| Định danh | Mã kỳ, tên hiển thị, năm học chủ quản |
| Cấu trúc | Loại kỳ; kỳ cha nếu có; thứ tự trong lịch áp dụng |
| Phạm vi | Cơ sở, chương trình hoặc tập đối tượng được áp dụng |
| Thời gian | Các khoảng giảng dạy, đăng ký, thi và các mốc xử lý liên quan |
| Trách nhiệm | Đơn vị lập, phê duyệt và công bố lịch |
| Truy vết | Phiên bản lịch, quyết định phê duyệt, ngày hiệu lực, lịch sử thay đổi |

### 6.2. Ba phiên bản không được nhập làm một

| Phiên bản | Trả lời câu hỏi |
|---|---|
| Chương trình theo khóa | Sinh viên cần học gì, học phần nào thay thế hoặc tương đương theo chương trình? |
| Chính sách học vụ | Điều kiện, quyền hạn và cách xử lý nghiệp vụ nào áp dụng? |
| Lịch học vụ | Các hoạt động diễn ra vào những mốc nào trong phạm vi nào? |

Đổi lịch thi không tự đổi điều kiện tiên quyết. Cập nhật chương trình khóa mới không tự thay chương trình của khóa 2027. Đổi chính sách cũng không mặc nhiên hồi tố tất cả lần đăng ký đã hoàn tất.

Khi xử lý một yêu cầu, cần xác định bộ căn cứ thích hợp cho sinh viên và thời điểm nghiệp vụ, đồng thời lưu được căn cứ đã dùng. Nếu chính sách có điều khoản chuyển tiếp, phải thể hiện điều khoản đó thay vì luôn lấy bản có ngày cập nhật mới nhất.

## 7. Kỳ học chi phối các quyết định học vụ thế nào?

### 7.1. Mở lớp và tải học tập

Kỳ học là căn cứ để dự kiến nhu cầu, mở lớp, phân giảng viên và kiểm tra nguồn lực. Tuy nhiên, “học phần nằm trong chương trình” không đồng nghĩa “kỳ nào cũng mở lớp”.

HM minh họa hai giới hạn:

- Kỳ chính: tối đa 22 tín chỉ đăng ký đang hiệu lực.
- Kỳ hè: tối đa 8 tín chỉ đăng ký đang hiệu lực.

Các con số này chỉ thuộc `HM-DH-QC2027.1`. Trường khác có thể phân loại theo kết quả học tập, đối tượng hoặc yêu cầu phê duyệt khác.

Cần xác định rõ trạng thái nào được đưa vào tổng: đăng ký đã xác nhận, giữ chỗ, danh sách chờ, đã rút, lớp bị hủy. Trong ví dụ HM, danh sách chờ không phải đăng ký có hiệu lực và chưa tính vào tải đăng ký. Khi chuyển từ chờ sang đăng ký, phải kiểm tra lại giới hạn.

Nếu có kỳ thành phần, phải biết 22 tín chỉ là trần toàn kỳ hay trần từng phần. Không cho phép hai kỳ thành phần mỗi kỳ 22 tín chỉ nếu chính sách chỉ cho 22 trên toàn kỳ cha.

### 7.2. Điều kiện tiên quyết gắn với chương trình của sinh viên

Theo `CT-CNTT-K2027-v1`:

- `CS101` Nhập môn lập trình: 3 tín chỉ.
- `CS102` Cấu trúc dữ liệu: 3 tín chỉ.
- Đăng ký `CS102` yêu cầu đã đạt `CS101`, hoặc có quyết định công nhận tương đương hợp lệ.

HM chỉ chấp nhận kết quả đã được công bố chính thức hoặc quyết định công nhận đã có hiệu lực tại thời điểm kiểm tra; điểm tạm và hồ sơ công nhận đang chờ không đủ.

Việc kỳ 2 kết thúc giảng dạy trước ngày đăng ký kỳ hè không chứng minh sinh viên đã đạt học phần tiên quyết. Điểm có thể chưa công bố, đang thiếu thành phần hoặc chưa được xác nhận.

Nếu trường cho phép đăng ký có điều kiện khi đang chờ kết quả, đó phải là quy tắc riêng: ai được phép, hạn bổ sung kết quả, khi nào hủy đăng ký và hệ quả học phí. Không tự suy ra quyền này từ việc hai kỳ nối tiếp nhau.

### 7.3. Học lại và các lần thi

Sinh viên An không đạt `CS101` ở kỳ 1 rồi học lại ở kỳ 2:

| Hồ sơ | Kỳ hoặc nguồn gốc | Ý nghĩa |
|---|---|---|
| Lần đăng ký thứ nhất | Lớp `CS101-K1-01`, kỳ 1 | Lịch sử học lần đầu |
| Lần đăng ký thứ hai | Lớp `CS101-K2-01`, kỳ 2 | Một lần học lại độc lập |
| Lần thi của lần học lại | Gắn với hồ sơ đánh giá của lần đăng ký thứ hai | Chứng minh kết quả lần học lại |
| Kết quả đáp ứng chương trình | Được xác định theo chính sách chọn kết quả | Dùng khi xét điều kiện hoặc tích lũy |

Học lại không xóa lần đăng ký cũ. Thi lại có thể có cách tổ chức khác học lại; không tự coi hai tên gọi là một.

Chính sách phải nói rõ kết quả nào dùng cho điểm trung bình kỳ, điểm trung bình tích lũy, kiểm tra tiên quyết và tốt nghiệp. Không mặc định mọi mục đích đều dùng điểm cao nhất hoặc điểm mới nhất. Trong ví dụ HM, học lại không làm tích lũy hai lần tín chỉ của cùng yêu cầu chương trình; điểm kỳ vẫn được xử lý theo quy tắc kết quả của từng lần đăng ký.

### 7.4. Học phí và rút học phần

Khoản phải thu có thể phụ thuộc vào kỳ, loại lớp, lần học, đơn giá có hiệu lực và mốc rút học phần. Không dùng mỗi nhãn “kỳ hè” để quyết định mức thu.

Ví dụ, một quyết định kéo dài thời gian thêm lớp có thể không kéo dài thời gian được hoàn học phí. Nếu hai mốc được điều chỉnh cùng nhau, văn bản thay đổi phải nêu rõ.

Một sinh viên rút lớp vẫn có thể còn nghĩa vụ tài chính tùy chính sách. Vì vậy trạng thái học vụ, quyền dự học và trạng thái công nợ phải được phân biệt.

### 7.5. Phúc khảo và công nhận tín chỉ

Phúc khảo có thể làm thay đổi kết quả sau khi kỳ đã kết thúc. Công nhận tín chỉ có thể được duyệt vào một ngày khác ngày sinh viên nộp hồ sơ.

Cần giữ riêng:

- Ngày kết quả hoặc quyết định có hiệu lực.
- Ngày hệ thống ghi nhận.
- Kỳ hoặc lần đăng ký nguồn, nếu có.
- Chương trình và yêu cầu được đáp ứng.
- Quyết định điều chỉnh, người có thẩm quyền và kết quả trước điều chỉnh.

HM không tạo một lớp học phần giả trong kỳ hiện tại để biểu diễn tín chỉ được công nhận từ nơi khác. Quyết định công nhận là căn cứ riêng, được ánh xạ đến yêu cầu chương trình. Nếu quy định báo cáo cần gán vào một kỳ ghi nhận, kỳ đó không biến thành kỳ đã học tại HM.

Nếu điểm thay đổi sau một quyết định đăng ký hay xét tốt nghiệp, phải đánh giá tác động theo quy tắc của trường. Không âm thầm sửa lại lịch sử như thể kết quả mới đã luôn tồn tại.

### 7.6. Xét tốt nghiệp

“Đã kết thúc kỳ cuối” chưa đồng nghĩa đủ điều kiện tốt nghiệp. Đợt xét có ngày chốt dữ liệu và tập điều kiện riêng: hoàn thành chương trình, kết quả hợp lệ, nghĩa vụ tài chính và các yêu cầu khác của trường.

Một kết quả kỳ hè công bố sau ngày chốt đợt xét chỉ được bổ sung nếu chính sách hoặc quyết định có thẩm quyền cho phép. Không đưa kết quả vào chỉ vì nó thuộc cùng năm học.

## 8. Tranh suất cuối và danh sách chờ trong một kỳ

Kỳ hè HM có lớp `CS102-HE-01`, sĩ số 30. Đang có 29 đăng ký đã xác nhận, không có chỗ giữ tạm còn hiệu lực.

An và Bình gửi yêu cầu gần như đồng thời:

1. Mỗi yêu cầu phải được kiểm tra với đúng chương trình, chính sách và cửa sổ của kỳ hè.
2. Chỉ một yêu cầu được xác nhận cho suất cuối theo quy tắc ưu tiên đã công bố.
3. Yêu cầu còn lại chỉ được vào danh sách chờ nếu chính sách và lựa chọn của sinh viên cho phép.
4. Hai thông báo thành công cho cùng một suất là sai nghiệp vụ, dù cả hai yêu cầu đều đến đúng hạn.

Trong tình huống HM, thứ tự được xác định theo dấu thời gian tiếp nhận hợp lệ và số thứ tự tiếp nhận khi bằng thời gian. Các cơ sở có thể dùng ưu tiên khác; không áp dụng thứ tự này cho mọi trường.

Nếu dùng cơ chế mời nhận chỗ:

- Suất được giữ cho đúng người trong thời hạn được công bố.
- Tổng chỗ đã xác nhận và chỗ giữ tạm còn hiệu lực không vượt sĩ số.
- Một lời mời hết hạn phải giải phóng chỗ theo quy tắc.
- Nhận chỗ phải kiểm tra lại điều kiện, giới hạn tín chỉ và trùng lịch.
- Không chuyển một người từ chờ sang có suất sau hạn bằng cách bỏ qua cửa sổ học vụ, trừ khi có ngoại lệ được phê duyệt.

HM cho lời mời có hiệu lực tối đa hai giờ, nhưng không muộn hơn hạn kết thúc cửa sổ nhận chỗ tương ứng. Vào danh sách chờ không phải là đã đăng ký; lời mời cũng chưa phải đăng ký được xác nhận.

Thay đổi lịch của lớp trong lúc người học đang chờ có thể làm họ không còn đủ điều kiện nhận chỗ. Vì vậy, việc hợp lệ khi vào hàng chờ không bảo đảm hợp lệ khi được mời.

## 9. Công bố và thay đổi lịch học vụ

### 9.1. Trạng thái của lịch không thay thế trạng thái của từng nghiệp vụ

Một vòng đời lịch có thể là:

```text
Dự thảo → Đã phê duyệt → Đã công bố → Được thay thế bởi phiên bản mới
```

Trong khi đó, một kỳ đã kết thúc giảng dạy vẫn có thể đang:

- Chờ hoàn tất thi.
- Chờ công bố điểm.
- Còn nhận phúc khảo.
- Được điều chỉnh điểm có phê duyệt.
- Đang đối soát học phí.

Không nên có một cờ “đóng kỳ” duy nhất rồi chặn tất cả thao tác nếu chính sách vẫn cho phép một số nghiệp vụ. Cần xác định khóa nào đã áp dụng: khóa đăng ký, khóa lịch, khóa nhập điểm thông thường hay khóa kết quả để xét một đợt cụ thể.

### 9.2. Thay đổi phải có phạm vi và hậu quả

Giả sử HM công bố `HM-CAL-2027-2028-v2` để lùi một số buổi học:

- Kỳ học vẫn giữ định danh nếu đây chỉ là sửa lịch của cùng kỳ.
- Phiên bản mới phải nêu phần thay đổi và thời điểm áp dụng.
- Các lớp, sinh viên và sự kiện bị ảnh hưởng cần được xác định.
- Phải kiểm tra lại xung đột lịch học, lịch thi và các mốc phụ thuộc.
- Không tự kéo dài hạn đăng ký, rút lớp hay đóng học phí nếu quyết định không nêu.
- Lịch cũ và căn cứ của các quyết định đã thực hiện phải còn truy vết được.

Khi buổi học bù vượt ra ngoài khoảng giảng dạy đã công bố, cần một điều chỉnh hoặc ngoại lệ được phê duyệt đúng phạm vi. Không chỉ sửa giờ của buổi học rồi để lịch khung tiếp tục mâu thuẫn.

### 9.3. Ngoại lệ không phải một kỳ học mới

Cho phép một sinh viên đăng ký muộn là ngoại lệ của yêu cầu đăng ký, không phải lý do tạo “kỳ học đặc biệt” mới. Ngoại lệ cần chỉ rõ đối tượng, lớp, thời hạn, người phê duyệt và điều kiện nào được miễn.

Ví dụ, được miễn kiểm tra hạn không đồng nghĩa được miễn tiên quyết, bỏ qua trùng lịch hoặc vượt sĩ số.

## 10. Các bất biến nghiệp vụ cần kiểm chứng

Các bất biến sau phải được cụ thể hóa theo chính sách của cơ sở:

| Nội dung | Điều cần giữ đúng |
|---|---|
| Nguồn gốc kỳ | Mỗi lớp học phần có một kỳ tổ chức xác định; nếu dùng kỳ thành phần phải truy ra kỳ cha |
| Khóa và chương trình | Sinh viên được đánh giá bằng chương trình áp dụng của mình, không mặc định chương trình mới nhất |
| Cửa sổ học vụ | Đăng ký, rút lớp, thu phí và phúc khảo dùng đúng mốc của từng nghiệp vụ |
| Trùng lịch | Xét giao nhau của buổi học hoặc ca thi thực tế, không chỉ so mã kỳ |
| Sĩ số | Không có hai người cùng được xác nhận cho một suất duy nhất |
| Danh sách chờ | Không đồng nhất trạng thái chờ với quyền dự học hoặc đăng ký đã xác nhận |
| Lần học và lần thi | Giữ riêng lần đăng ký, lần thi và nguồn của từng kết quả |
| Tín chỉ | Không đếm trùng cùng yêu cầu chương trình do học lại, học phần thay thế hoặc công nhận |
| Kết quả muộn | Ghi nhận đúng kỳ nguồn và lịch sử điều chỉnh; không gán kỳ chỉ theo ngày nhập |
| Thay đổi chính sách | Có phạm vi, thời điểm hiệu lực và quy tắc chuyển tiếp rõ ràng |
| Báo cáo | Tổng cấp cha không cộng lại lần nữa với dữ liệu cấp con |
| Kết thúc kỳ | Không đồng nhất hết giảng dạy với hết mọi quyền xử lý kết quả |

Một số ràng buộc ngày cần kiểm tra như ngày bắt đầu không sau ngày kết thúc, kỳ thành phần nằm trong khung cho phép của kỳ cha và các mốc dùng đúng múi giờ. Những trường hợp xử lý điểm vượt khung năm học phải được mô hình hóa riêng, không ép tất cả ngày nghiệp vụ vào cùng một khoảng để “hợp lệ dữ liệu”.

## 11. Sản phẩm mẫu: từ lịch năm học đến quyết định học vụ

### 11.1. Bối cảnh và dữ kiện đầu vào

Dùng nguyên phạm vi HM và các phiên bản ở mục 4. Ngoài ra:

1. An thuộc khóa 2027, áp dụng `CT-CNTT-K2027-v1`.
2. An đã đăng ký `CS101` kỳ 1 và không đạt. An học lại ở kỳ 2; kết quả đạt được công bố chính thức ngày 18/06/2028.
3. Bình cùng khóa, chỉ có điểm tạm đạt `CS101`; chưa có kết quả chính thức khi đăng ký kỳ hè.
4. Chi cùng khóa, có quyết định công nhận tương đương `CS101`, có hiệu lực từ ngày 19/06/2028 và đã được ghi nhận trước khi đăng ký.
5. Lớp `CS102-HE-01` có 30 chỗ, đã xác nhận 29, không có giữ chỗ. An và Chi cùng gửi yêu cầu hợp lệ lúc 08:01 ngày 20/06. Hệ thống cấp số tiếp nhận cho An trước Chi. Không ai có xung đột lịch, đều còn đủ giới hạn tín chỉ.
6. Chính sách HM cho phép người không được suất chọn vào danh sách chờ. Chi đã chọn phương án này.
7. Sau đó, một sinh viên rút lớp trong cửa sổ thêm hoặc đổi lớp. Chi được mời nhận chỗ lúc 10:00 ngày 27/06, hạn nhận là 12:00 cùng ngày.
8. Trước khi Chi nhận chỗ, một lớp khác Chi đã đăng ký được đổi lịch có phê duyệt, tạo một buổi trùng với `CS102-HE-01`. HM không cho phép đăng ký trùng buổi trong trường hợp này.
9. Điểm kỳ hè được công bố ngày 03/09/2028. Đợt xét tốt nghiệp giả định chốt dữ liệu ngày 31/08/2028 và không có quyết định bổ sung kết quả sau chốt.

### 11.2. Phạm vi quyết định đầu-cuối

- Xác định kỳ và lần đăng ký nguồn của kết quả học lại của An.
- Giải thích An, Bình và Chi có đáp ứng điều kiện tiên quyết khi đăng ký kỳ hè không.
- Quyết định ai nhận suất cuối và trạng thái của người còn lại.
- Xác định Chi có được tự động chuyển thành đăng ký đã xác nhận lúc nhận lời mời không.
- Xác định năm học của kết quả kỳ hè được công bố ngày 03/09.
- Giải thích kết quả đó có được dùng trong đợt xét đã chốt ngày 31/08 không.
- Nêu các căn cứ phiên bản và lịch sử cần giữ lại.

### 11.3. Bộ kết quả hoàn chỉnh

Bộ kết quả sau là đầu ra mẫu cho cán bộ đào tạo: xác định đúng nguồn học tập, kiểm tra điều kiện, cấp suất, xử lý lời mời và chốt phạm vi kết quả dùng khi xét tốt nghiệp. Đây là các quyết định nghiệp vụ, không phải yêu cầu phải thiết kế một bảng dữ liệu duy nhất.

#### Kỳ nguồn và tiên quyết

- Kết quả học lại của An thuộc lần đăng ký kỳ 2. Lần đăng ký kỳ 1 không bị xóa hay đổi sang kỳ 2.
- An đủ tiên quyết vì kết quả đạt chính thức đã có trước thời điểm kiểm tra.
- Bình chưa đủ theo chính sách HM; điểm tạm không thay thế kết quả chính thức.
- Chi đủ tiên quyết nhờ quyết định công nhận đã có hiệu lực và được ghi nhận. Không cần tạo lần đăng ký `CS101` giả cho Chi.

Đủ tiên quyết chỉ là một điều kiện. An và Chi còn phải vượt các kiểm tra khác đã nêu trong dữ kiện.

#### Suất cuối và nhận chỗ

- An nhận suất cuối vì có số tiếp nhận trước theo quy tắc của HM.
- Chi ở danh sách chờ theo lựa chọn đã có; chưa được tính là đăng ký có hiệu lực.
- Khi có lời mời ngày 27/06, Chi chỉ đang có chỗ giữ tạm đến hạn.
- Tại lúc nhận, Chi đã phát sinh trùng lịch nên không thể xác nhận đăng ký theo chính sách của tình huống. Cách giữ, hết hạn hoặc chuyển lời mời cho người tiếp theo phải theo quy trình chờ đã công bố, không tự bỏ qua xung đột.

#### Kết quả và đợt xét

Điểm công bố ngày 03/09 vẫn thuộc `HM-2027-2028-HE` của năm học 2027–2028. Nó không được dùng như kết quả đã có trong ảnh chụp dữ liệu chốt ngày 31/08, vì dữ kiện không có quyền bổ sung sau chốt.

Cần giữ ít nhất:

- Chương trình `CT-CNTT-K2027-v1` và chính sách `HM-DH-QC2027.1`.
- Lịch học vụ được dùng tại từng quyết định; phiên bản thay đổi lịch lớp nếu có.
- Nguồn điểm của từng lần đăng ký, thời điểm công bố và lịch sử điều chỉnh.
- Quyết định công nhận tín chỉ của Chi và quan hệ với yêu cầu chương trình.
- Số tiếp nhận, kết quả kiểm tra, thời điểm cấp suất và lịch sử danh sách chờ.
- Ngày chốt, tập dữ liệu và căn cứ của đợt xét tốt nghiệp.

#### Tiêu chí nghiệm thu cho bộ quyết định

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả phải kiểm chứng |
|---|---|---|---|
| HM-CAL-AC1 | An đã đạt chính thức ngày 18/06, Chi có công nhận hiệu lực 19/06; hai người đều đủ tải và không trùng lịch | Hai yêu cầu hợp lệ đến cùng lúc 08:01 ngày 20/06, số tiếp nhận của An trước | Chỉ An được xác nhận suất cuối; số xác nhận tăng từ 29 lên 30; Chi ở trạng thái chờ theo lựa chọn, không có quyền dự học từ trạng thái này |
| HM-CAL-AC2 | Bình mới có điểm tạm của `CS101`, chưa có quyết định công nhận thay thế | Bình xin đăng ký `CS102` trong cửa sổ | Không xác nhận vì chưa đạt tiên quyết theo `HM-DH-QC2027.1`; lưu căn cứ kiểm tra, không đánh đồng với lỗi hết chỗ |
| HM-CAL-AC3 | Chi có lời mời 10:00–12:00 ngày 27/06 nhưng phát sinh trùng buổi trước khi nhận | Chi nhận lời mời trong hạn | Không chuyển thành đăng ký đã xác nhận vì phải kiểm tra lại lịch; xử lý chỗ giữ tạm theo quy trình chờ đã công bố, tổng xác nhận và giữ tạm không vượt 30 |
| HM-CAL-AC4 | Kết quả kỳ hè công bố ngày 03/09, đợt xét chốt 31/08 không cho bổ sung | Lập tập kết quả cho đợt xét | Giữ nguồn `HM-2027-2028-HE`, năm học 2027–2028; không đưa kết quả công bố sau chốt vào tập đã chốt |

### 11.4. Vì sao chọn cách phân tích này?

1. **Tách nguồn học tập khỏi ngày xử lý:** Năm học và kỳ nguồn theo lớp/lần đăng ký không bị đổi bởi ngày công bố điểm. Nhờ đó báo cáo kỳ hè và lịch sử học lại vẫn đối soát được khi công việc kéo sang tháng 9.
2. **Tách ba phiên bản căn cứ:** `CT-CNTT-K2027-v1` xác định tiên quyết; `HM-DH-QC2027.1` xác định kết quả nào hợp lệ và thứ tự cấp suất; `HM-CAL-2027-2028-v1` xác định cửa sổ. Đổi một phiên bản không tự đổi hai phiên bản còn lại.
3. **Tách đủ điều kiện, có suất và được mời:** An và Chi cùng đủ tiên quyết nhưng chỉ một người có suất cuối. Lời mời sau đó chỉ giữ chỗ có hạn, chưa tạo quyền học; kiểm tra lại tại lúc nhận ngăn đăng ký không thể tham dự do lịch đã thay đổi.
4. **Giữ ảnh chụp của đợt xét:** Cùng năm học không có nghĩa đã có kết quả vào ngày chốt. Lưu thời điểm công bố và căn cứ xét giúp giải thích vì sao kết quả hợp lệ cho học tập vẫn chưa được dùng ở một đợt xét cụ thể.

Nhánh ngoại lệ trọng yếu là **Chi hợp lệ khi vào danh sách chờ nhưng không còn hợp lệ khi nhận chỗ**. Không xóa lịch sử chờ hoặc sửa ngược kết quả kiểm tra ban đầu; ghi thêm lần kiểm tra mới và lý do không xác nhận. Nếu sau này có ngoại lệ miễn trùng lịch, phải kiểm tra đúng thẩm quyền, phạm vi và thời hạn; dữ kiện hiện tại không có ngoại lệ đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Mặc định mọi năm có hai kỳ chính và một kỳ hè | Lấy cấu trúc quen thuộc thay cho lịch của chương trình; không biểu diễn được chương trình nhiều kỳ hoặc nhập học cuốn chiếu | Khai báo danh sách kỳ theo phạm vi lịch đã duyệt. Sai: luôn tạo K1, K2, HE. Đúng: tạo các kỳ của lịch áp dụng và lưu loại kỳ riêng |
| Dùng ngày hôm nay để gán kỳ cho mọi giao dịch | Nhầm thời điểm xử lý với nguồn học tập; điểm phúc khảo kỳ trước bị chuyển sang kỳ hiện tại | Truy từ kết quả đến lần đăng ký và lớp nguồn, lưu ngày xử lý riêng; điểm hè công bố 03/09 vẫn thuộc `HM-2027-2028-HE` |
| Coi kỳ thứ ba luôn là kỳ phụ | Suy loại kỳ từ thứ tự hiển thị; áp nhầm tải và học phí cho chương trình ba kỳ chính | Xác nhận loại kỳ từ quy chế và lịch của chương trình; không dùng điều kiện “thứ tự = 3” để áp trần 8 tín chỉ của HM |
| Dùng một ngày kết thúc để đóng mọi công việc | Gộp giảng dạy, thi, rút lớp và xử lý kết quả; từ chối sai quyền phúc khảo hoặc mở sai hạn hoàn phí | Lưu cửa sổ riêng và kiểm tra theo nghiệp vụ. Lùi ngày học không tự gia hạn rút lớp hay học phí |
| Bỏ kiểm tra lịch khi hai lớp khác kỳ | So mã kỳ thay vì buổi thực tế; sinh viên có hai buổi hoặc hai ca thi cùng giờ | So ngày, giờ và phạm vi các buổi/ca thực tế, kể cả học bù đã duyệt; kiểm tra lại sau đổi lịch và khi nhận chỗ |
| Đổi kỳ của bản ghi cũ để biểu diễn học lại | Không phân biệt lần đăng ký và lần thi; mất dấu kết quả không đạt, có thể cộng trùng tín chỉ | Giữ lần đăng ký kỳ 1; tạo lần đăng ký học lại kỳ 2 và liên kết đúng lần thi, sau đó chọn kết quả theo từng mục đích của chính sách |
| Tính người ở danh sách chờ là đã có suất | Gộp chờ, mời và xác nhận; vượt sĩ số hoặc cấp quyền học khi chưa đủ điều kiện | Tách ba trạng thái; xác nhận + giữ tạm còn hạn không vượt sĩ số, lời mời hết hạn giải phóng chỗ theo quy tắc |
| Tạo lớp giả cho tín chỉ công nhận | Muốn mọi kết quả đều có lớp tại trường; báo cáo sai lịch sử học và có nguy cơ tích lũy hai lần | Lưu quyết định công nhận và ánh xạ yêu cầu `CT-CNTT-K2027-v1`; nếu có kỳ ghi nhận phục vụ báo cáo, phân biệt với kỳ đã học tại HM |
| Áp chương trình hoặc chính sách mới nhất cho mọi khóa | Không lưu phạm vi và điều khoản chuyển tiếp; quyết định đăng ký quá khứ thay đổi không có căn cứ | Chọn theo cơ sở, khóa, thời điểm và chuyển tiếp; lưu phiên bản đã dùng tại từng quyết định, không chỉ lưu đường dẫn tới bản mới nhất |
| Có một cờ đóng kỳ chặn cả điều chỉnh có thẩm quyền | Nhầm hết hoạt động thông thường với hết quyền xử lý; phúc khảo hợp lệ không ghi nhận được hoặc bị sửa ngoài lịch sử | Phân biệt khóa đăng ký, khóa lịch, khóa nhập điểm và khóa tập xét; mở đúng quyền điều chỉnh, lưu quyết định và đánh giá tác động sau điều chỉnh |

## Bài thực hành

Bốn bài dưới đây **độc lập**, không cộng dồn dữ kiện. Dùng phạm vi HM, `CT-CNTT-K2027-v1`, `HM-DH-QC2027.1` và lịch mục 4, trừ giả định bổ sung được nêu ngay trong từng bài.

### Bài 1 — Phân loại hoạt động và giữ kỳ nguồn

**Đầu vào:** Lớp `CS102-HE-02` được mở trong `HM-2027-2028-HE`; sinh viên Dung có một lần đăng ký tại lớp và lần thi cuối kỳ ngày 25/08/2028. Điểm chính thức công bố ngày 03/09/2028. Đợt tiếp nhận yêu cầu phúc khảo của kết quả này mở ngày 05/09/2028; đây là một cửa sổ xử lý, không phải kỳ mới theo quy chế HM.

**Đầu ra:** Lập bảng bốn hàng cho lớp, lần đăng ký, lần thi và đợt tiếp nhận phúc khảo: loại đối tượng, quan hệ với kỳ nguồn, có phải tạo kỳ mới không. Ghi năm học của kết quả công bố 03/09 và giải thích vì sao ngày công bố không đổi nguồn.

### Bài 2 — Kiểm tra biên cửa sổ và kết quả tiên quyết

**Đầu vào:** Ba sinh viên khóa 2027 xin `CS102`, mọi điều kiện về tải, lịch và chỗ đều đạt; không có ngoại lệ đăng ký muộn hoặc đăng ký có điều kiện. Thời điểm dưới đây là lúc tiếp nhận hợp lệ theo đồng hồ HM.

| Sinh viên | Thời điểm tiếp nhận năm 2028 | Căn cứ tiên quyết tại lúc tiếp nhận |
|---|---|---|
| Hà | 16:59:59 ngày 24/06 | `CS101` đã đạt chính thức ngày 18/06 |
| Lâm | 17:00:00 ngày 24/06 | `CS101` đã đạt chính thức ngày 18/06 |
| Mai | 10:00:00 ngày 20/06 | Chỉ có điểm tạm; điểm đạt chính thức sẽ công bố ngày 21/06 |

**Đầu ra:** Lập bảng từng người với ba cột: đạt cửa sổ, đạt tiên quyết tại thời điểm kiểm tra, quyết định xác nhận hoặc từ chối và lý do. Nêu cách xử lý nếu Mai muốn đăng ký sau ngày 21/06 mà không sửa ngược yêu cầu cũ.

### Bài 3 — Tổng hợp kỳ thành phần không đếm trùng

**Đầu vào:** Trong một biến thể tổ chức được HM phê duyệt riêng cho bài này, kỳ chính K2 có hai kỳ thành phần A và B; trần **22 tín chỉ trên toàn kỳ cha**, không phải 22 ở từng kỳ con. Sinh viên Nam có 15 tín chỉ hiệu lực gắn trực tiếp với kỳ cha và 5 tín chỉ hiệu lực ở A, là các lần đăng ký phân biệt. Một lần đăng ký 3 tín chỉ ở A đã rút, 4 tín chỉ ở B đang chờ và chưa có lời mời. Báo cáo kỳ cha đã tổng hợp 20 tín chỉ hiệu lực từ 15 + 5. Nam đề nghị xác nhận thêm một lớp 4 tín chỉ ở B, không có trùng học phần hoặc lịch.

**Đầu ra:** Tính tải trước và sau đề nghị, quyết định có được xác nhận không. Chỉ rõ vì sao không cộng thêm bản tổng 20, không tính lần đã rút/chờ và vì sao 4 tín chỉ mới phải được kiểm tra ở kỳ cha.

### Bài 4 — Thiết kế bảng tác động khi kết quả vượt năm học

**Đầu vào:** Xử lý độc lập ba sự kiện sau cho khóa 2027. Lịch `HM-CAL-2027-2028-v2` đã được phê duyệt, chỉ điều chỉnh lịch thi hè theo phụ lục và lùi hạn công bố điểm hè tới 09/09/2028, không gia hạn cửa sổ đăng ký, rút lớp hoặc học phí. Kết quả hè đang xét thực tế được công bố ngày 09/09/2028; chưa có dữ kiện về ngày ghi nhận. Ngày 04/09, một phúc khảo có thẩm quyền sửa kết quả `CS101` của lần đăng ký K1 từ không đạt thành đạt; quyết định có hiệu lực ngày 04/09. Một quyết định công nhận `CS102` từ cơ sở khác có hiệu lực 02/09, được ghi nhận 03/09; không có lần đăng ký `CS102` tại HM. Đợt xét tốt nghiệp đã chốt dữ liệu 31/08 và không cho bổ sung sau chốt.

**Đầu ra:** Lập bảng tác động cho kết quả hè, phúc khảo K1 và công nhận tín chỉ, gồm: nguồn kết quả, ngày hiệu lực/công bố, ngày ghi nhận nếu có, được đưa vào tập xét 31/08 không, lịch sử/căn cứ phải giữ. Liệt kê mốc nào không được tự thay đổi vì lịch v2. Với ngày ghi nhận không được cung cấp, ghi “chưa có dữ kiện”, không tự điền bằng ngày hiệu lực.

## Câu hỏi tự kiểm tra

1. Vì sao “kỳ 1 của trường” không xác định được sinh viên đang ở học kỳ thứ mấy trong tiến độ chương trình?
2. Kỳ thứ ba của một năm có nhất thiết áp dụng quy tắc kỳ hè HM không? Cần tra căn cứ nào trước khi phân loại?
3. Lịch học vụ, lịch học và lịch thi trả lời ba câu hỏi khác nhau nào? Vì sao kiểm tra lịch học không đủ để kết luận không trùng ca thi?
4. Nếu có lịch học vụ mới nhưng chương trình và chính sách chưa thay, hệ thống có được tự đổi tiên quyết không? Vì sao?
5. Vì sao tiếp nhận yêu cầu đúng hạn và đủ tiên quyết vẫn chưa bảo đảm có suất học?
6. Một kỳ ghi nhận tín chỉ công nhận có biến thành kỳ sinh viên đã học tại cơ sở không? Cần giữ quan hệ nào để không đếm trùng tín chỉ?

## Đáp án gợi ý

<details>
<summary>Đáp án 4 bài thực hành</summary>

### Bài 1

| Hồ sơ hoặc hoạt động | Phân loại và liên kết | Tạo kỳ mới? |
|---|---|---|
| `CS102-HE-02` | Lớp tổ chức học phần, thuộc `HM-2027-2028-HE` | Không; dùng kỳ đã mở |
| Lần đăng ký của Dung | Hồ sơ tham gia lớp, truy ra kỳ hè qua lớp | Không; không chuyển kỳ theo ngày xử lý |
| Lần thi 25/08 | Sự kiện đánh giá của lần đăng ký đó, giữ nguồn kỳ hè | Không; lần thi không phải kỳ |
| Đợt nhận phúc khảo 05/09 | Cửa sổ xử lý kết quả liên quan lần thi/lần đăng ký nguồn | Không; cửa sổ nằm sau năm học không làm phát sinh kỳ mới |

Kết quả công bố 03/09 vẫn thuộc năm học 2027–2028, vì kỳ nguồn được xác định bởi tổ chức lớp và hồ sơ học tập, không phải bằng phép lấy năm từ ngày nhập hoặc công bố điểm.

### Bài 2

| Sinh viên | Đạt cửa sổ? | Đạt tiên quyết? | Quyết định và lý do |
|---|---|---|---|
| Hà | Có | Có | Xác nhận vì tiếp nhận trước 17:00, đã có kết quả chính thức và mọi điều kiện còn lại đều đạt |
| Lâm | Không | Có | Từ chối ở yêu cầu này vì đầu mút 17:00 bị loại khỏi khoảng; kết quả đạt không miễn điều kiện thời hạn |
| Mai | Có | Không | Từ chối vì điểm tạm chưa đủ ở lúc kiểm tra; không dùng kết quả công bố ngày hôm sau để hợp thức hóa ngược |

Mai có thể gửi yêu cầu mới từ khi đã có điểm chính thức và trong cửa sổ còn mở; phải kiểm tra lại tải, lịch, chỗ và số thứ tự tiếp nhận. Giữ nguyên dấu vết từ chối của yêu cầu cũ, vì hai yêu cầu có thời điểm và căn cứ khác nhau.

### Bài 3

Tải hiện tại là **15 + 5 = 20 tín chỉ**; nếu xác nhận lớp 4 tín chỉ sẽ thành **24**, vượt trần 22 nên không được xác nhận theo dữ kiện. Nam phải điều chỉnh lựa chọn trong cửa sổ được phép rồi kiểm tra lại; không tự cấp vượt trần.

Không cộng bản tổng 20 lần nữa vì đó là kết quả tổng hợp của cùng các lần đăng ký 15 + 5, không phải tải mới. Lần đã rút và danh sách chờ không tính vào tải hiệu lực của HM. Khi 4 tín chỉ được đề nghị xác nhận, chúng trở thành tải hiệu lực và phải xét ở kỳ cha; việc B còn ít tín chỉ không tạo một trần độc lập.

### Bài 4

| Sự kiện | Nguồn phải giữ | Thời gian biết được | Dùng trong tập xét 31/08? | Lịch sử/căn cứ |
|---|---|---|---|---|
| Kết quả hè công bố 09/09 | Lần đăng ký/lớp của `HM-2027-2028-HE`, năm học 2027–2028 | Công bố 09/09; ngày ghi nhận chưa có dữ kiện | Không; chưa công bố tại mốc chốt và không có quyền bổ sung | Lịch v1 và v2, quyết định thay đổi, hồ sơ nguồn, thời điểm công bố; chưa được suy ngày ghi nhận |
| Phúc khảo `CS101` | Lần đăng ký K1, không chuyển sang kỳ xử lý tháng 9 | Hiệu lực 04/09; ngày ghi nhận chưa có dữ kiện | Không đưa kết quả đạt mới vào ảnh chụp 31/08 | Kết quả trước/sau, quyết định phúc khảo, người có thẩm quyền, hiệu lực và ngày ghi nhận khi có; đánh giá tác động riêng, không viết lại quyết định cũ |
| Công nhận `CS102` | Quyết định từ nguồn bên ngoài, ánh xạ yêu cầu `CT-CNTT-K2027-v1`; không có lớp HM giả | Hiệu lực 02/09, ghi nhận 03/09 | Không; cả hai mốc sau chốt và không được bổ sung | Quyết định, nguồn học bên ngoài, yêu cầu được công nhận, hai mốc thời gian; tránh cộng trùng cùng yêu cầu |

Chỉ các phần được quyết định v2 cho phép mới đổi: lịch thi và hạn công bố điểm hè. Không tự gia hạn đăng ký, thêm/đổi lớp, rút học phần, hạn học phí hoặc ngày chốt xét tốt nghiệp. Phải đánh giá lại xung đột ca thi sau khi lùi lịch, vì giữ nguyên mã kỳ không có nghĩa lịch mới vẫn khả thi.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Kỳ 1 là vị trí trong lịch của trường, còn học kỳ tiến độ phụ thuộc lịch sử của sinh viên và chương trình theo khóa. Bảo lưu hoặc học lại có thể làm hai vị trí khác nhau; phải tra cả hai thay vì suy từ tên kỳ.
2. Không. Cần tra cấu trúc chương trình, loại kỳ trong lịch đã duyệt và quy chế của cơ sở cho đúng đối tượng; ba kỳ chính không phải hai kỳ chính cộng một kỳ phụ, nên không tự áp trần 8 tín chỉ của HM.
3. Lịch học vụ cho biết khung và mốc quản lý; lịch học cho biết buổi học thực tế; lịch thi cho biết ca đánh giá. Ca thi có thể trùng dù buổi học không trùng, vì hai tập sự kiện khác nhau phải được kiểm tra riêng.
4. Không. Tiên quyết thuộc chương trình và quy tắc kiểm tra thuộc chính sách, còn lịch quy định thời điểm tổ chức. Đổi ngày thi không phải quyết định sửa tiên quyết; cần giữ riêng ba phiên bản và phạm vi hiệu lực.
5. Còn phải đạt tải, không trùng lịch và được cấp chỗ theo sĩ số, thứ tự ưu tiên. Nhiều người có thể cùng hợp lệ nhưng chỉ còn một suất; tiếp nhận đúng hạn không phải bằng chứng chỗ đã được xác nhận.
6. Không. Kỳ ghi nhận chỉ phục vụ quy tắc báo cáo khi có; nguồn vẫn là quyết định công nhận. Giữ ánh xạ tới yêu cầu chương trình và các kết quả/lần đăng ký liên quan để một yêu cầu không được tích lũy hai lần khi có thêm học lại hoặc học phần tương đương.

</details>

## Checklist nghiệm thu

- [ ] Mỗi năm học và kỳ có định danh, loại, phạm vi cơ sở/chương trình và phiên bản lịch được duyệt; không suy loại kỳ chỉ từ thứ tự.
- [ ] Lớp gắn đúng kỳ hoặc kỳ thành phần, truy ra được kỳ cha; báo cáo không cộng bản tổng và dữ liệu con hai lần.
- [ ] Phân biệt được học phần, lớp học phần, lần đăng ký và lần thi; học lại giữ nguyên hồ sơ lần trước.
- [ ] Mỗi quyết định đăng ký lưu chương trình theo khóa, chính sách áp dụng và lịch/cửa sổ đã dùng, bao gồm chuyển tiếp nếu có.
- [ ] Kiểm thử trước, đúng và sau đầu mút thời hạn bằng múi giờ đã công bố; mốc tiếp nhận và mốc xác nhận không bị nhập làm một.
- [ ] Tiên quyết chỉ được xác nhận từ kết quả chính thức hoặc quyết định công nhận hợp lệ tại thời điểm kiểm tra; không dùng điểm tạm thay thế.
- [ ] Kiểm thử trùng buổi thực tế và ca thi, kể cả khác kỳ hoặc sau đổi lịch; lời mời nhận chỗ được kiểm tra lại.
- [ ] Tranh suất cuối chỉ tạo một xác nhận; tổng xác nhận và giữ tạm còn hiệu lực không vượt sĩ số, lời mời hết hạn có đường xử lý.
- [ ] Tải tín chỉ tính đúng trạng thái và phạm vi kỳ cha/kỳ con; danh sách chờ không được xem là đăng ký có hiệu lực của HM.
- [ ] Phúc khảo giữ kết quả trước/sau, hiệu lực, ngày ghi nhận và kỳ nguồn; công nhận tín chỉ không tạo lớp giả hoặc tích lũy trùng.
- [ ] Lịch mới ghi rõ phần thay đổi và phạm vi tác động; không tự kéo theo hạn rút lớp, học phí hoặc đóng mọi quyền xử lý bằng một cờ.
- [ ] Đợt xét có ngày chốt, tập kết quả và căn cứ riêng; kết quả công bố sau chốt không bị đưa vào khi chưa có quyền bổ sung.

## Kết luận

Cấu trúc năm học là nền để phối hợp kế hoạch đào tạo, lớp học phần, đăng ký, lịch học, thi, điểm, học phí và xét tốt nghiệp. Mô hình tốt giữ được ba câu trả lời: **hoạt động thuộc kỳ nào, diễn ra vào mốc nào và chịu căn cứ nào**.

Khi phân tích một ca biên, hãy truy từ sinh viên và chương trình theo khóa đến lớp, lần đăng ký, lần thi, lịch và chính sách áp dụng. Tên gọi “kỳ chính”, “kỳ hè” hay “đã kết thúc năm học” không đủ để tự quyết định quyền đăng ký, công nhận tín chỉ hoặc điều kiện tốt nghiệp.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra văn bản gốc, phần lập kế hoạch giảng dạy và học tập, đăng ký học tập, xử lý kết quả và trách nhiệm ban hành quy chế của cơ sở; khi áp dụng phải kiểm tra văn bản sửa đổi và quy chế cụ thể còn hiệu lực. Cổng chính thức để tra cứu theo số văn bản: https://moet.gov.vn/.
2. **European Commission — ECTS Users' Guide (2015).** Tra phần tín chỉ, khối lượng học tập trong năm học và công nhận kết quả để phân biệt khung năm học với thời điểm có kết quả; không dùng hướng dẫn ECTS thay quy chế HM hoặc quy định của cơ sở tại Việt Nam. Cổng chính thức: https://education.ec.europa.eu/.
3. **1EdTech Consortium — OneRoster 1.2 Specification, mô hình AcademicSession.** Tra cấu trúc phiên học vụ, loại phiên, khoảng bắt đầu/kết thúc và quan hệ cha–con khi đối chiếu mô hình trao đổi dữ liệu lịch; đây là chuẩn trao đổi, không phải nguồn quyết định tiên quyết, học phí hay quyền đăng ký đại học. Cổng đặc tả chính thức: https://www.1edtech.org/.

