# Gán phiên bản chương trình cho từng khóa tuyển sinh

> **Trọng tâm bài học:** Xác định phiên bản chương trình áp dụng cho từng phạm vi khóa tuyển sinh và từng lộ trình sinh viên, từ nhập học đến quyết định học vụ. **Nguyên tắc cốt lõi:** Chỉ dùng căn cứ đã được phê duyệt, đúng phạm vi và mốc hiệu lực; không lấy chương trình mới nhất thay cho lịch sử gán, cũng không coi đạt yêu cầu chương trình là tự có suất lớp.

## Mục tiêu học tập

- Phân biệt khóa tuyển sinh, phiên bản chương trình, kỳ học và lộ trình của một sinh viên.
- Xác định đúng phạm vi áp dụng thay vì dùng một quan hệ đơn giản “năm tuyển sinh → chương trình”.
- Mô tả quy trình phê duyệt, gán, khóa hiệu lực và chuyển đổi phiên bản.
- Truy vết được vì sao một yêu cầu học tập hoặc quyết định học vụ áp dụng cho một sinh viên tại một thời điểm.
- Kiểm chứng việc gán bằng các tình huống đăng ký, học lại, phúc khảo và công nhận tín chỉ.

## 1. Bài toán nghiệp vụ: cùng một ngành nhưng không nhất thiết cùng chương trình

Trong quản lý đào tạo, câu hỏi “sinh viên này học ngành gì?” chưa đủ để quyết định sinh viên được đăng ký học phần nào hoặc đã đủ điều kiện tốt nghiệp hay chưa. Cần biết thêm sinh viên đang theo **phiên bản chương trình nào**, phiên bản đó được áp dụng thông qua khóa tuyển sinh và lộ trình đào tạo nào, cùng những quyết định ngoại lệ hợp lệ.

Một cơ sở đào tạo có thể thay đổi chương trình qua các khóa: bổ sung học phần bắt buộc, đổi số tín chỉ, thay nhóm tự chọn, thay quan hệ tiên quyết hoặc thay cấu trúc thực tập. Nếu hệ thống luôn lấy chương trình mới nhất của ngành, sinh viên khóa cũ có thể bị yêu cầu học thêm ngoài chương trình đã được gán, hoặc được xác nhận hoàn thành nhầm khi chưa đạt yêu cầu của khóa mình.

**Gán phiên bản chương trình cho khóa tuyển sinh** là thiết lập một căn cứ học vụ có kiểm soát, không phải chỉ thêm nhãn năm vào hồ sơ. Căn cứ này phải đi theo sinh viên từ nhập học, lập kế hoạch học tập, đăng ký học phần đến công nhận kết quả và xét tốt nghiệp.

> Các mã, số tín chỉ và quy tắc trong ví dụ dưới đây đều là dữ liệu giả định tại **Cơ sở đào tạo Minh Sơn, mã MS**. Chúng không đại diện cho quy định chung của các trường. Khi triển khai thực tế, phải thay bằng văn bản đã được phê duyệt của đúng cơ sở, đơn vị đào tạo và phiên bản chính sách tương ứng.

## 2. Các khái niệm phải tách biệt

| Khái niệm | Ý nghĩa nghiệp vụ | Không được nhầm với |
|---|---|---|
| Khóa tuyển sinh | Nhóm người học được tuyển vào một phạm vi đào tạo, chẳng hạn K2027 | Kỳ học đang diễn ra hoặc năm dự kiến tốt nghiệp |
| Chương trình đào tạo | Cấu trúc yêu cầu để hoàn thành một ngành/lộ trình, gồm khối kiến thức, học phần và các điều kiện liên quan | Danh sách lớp đang mở |
| Phiên bản chương trình | Một tập yêu cầu đã được phê duyệt, nhận diện riêng và có phạm vi áp dụng | Bản nháp mới nhất hoặc bản sửa đè lên phiên bản cũ |
| Gán chương trình cho khóa | Quyết định phiên bản nào áp dụng cho một phạm vi khóa tuyển sinh | Quyết định mở mọi học phần trong chương trình ở mọi kỳ |
| Lộ trình đào tạo của sinh viên | Một quá trình theo học cụ thể của sinh viên, có ngành, hình thức, cơ sở và lịch sử chương trình áp dụng | Toàn bộ con người đó; một người có thể có nhiều lộ trình |
| Học phần | Đơn vị nội dung học tập có mã và thuộc tính học thuật | Một lớp có giảng viên, lịch và sĩ số cụ thể |
| Lớp học phần | Đợt tổ chức giảng dạy của một học phần trong kỳ, có lịch, chỉ tiêu và người phụ trách | Chính học phần hoặc một khóa tuyển sinh |
| Kỳ học | Khoảng tổ chức hoạt động đào tạo, ví dụ HK1-2028 | Khóa tuyển sinh K2027 |
| Lần đăng ký | Một giao dịch sinh viên đăng ký vào lớp học phần, có trạng thái và lịch sử riêng | Lần thi hoặc kết quả tích lũy cuối cùng |
| Lần thi | Một lần đánh giá theo quy định thi của cơ sở đào tạo, gắn với đối tượng dự thi thích hợp | Lần đăng ký mới hay tự động một lần học lại |

Ví dụ, Lan thuộc khóa K2027, theo chương trình CNTT-V3, đang học kỳ HK1-2028 và đăng ký lớp CT201-01. Việc Lan thi lần hai trong cùng đợt học không tự biến Lan thành sinh viên khóa mới, không tự đổi chương trình sang V4 và cũng không nhất thiết tạo lần đăng ký học phần thứ hai. Những hệ quả đó phải được xác định bằng chính sách học vụ và chính sách thi áp dụng tại MS.

### 2.1. Ba phiên bản có thể cùng tham gia một quyết định

Không nên gom mọi quy định vào một trường `curriculumVersion`:

1. **Phiên bản chương trình** xác định phải hoàn thành những yêu cầu nào, học phần thuộc khối nào, quan hệ tiên quyết nào đi kèm chương trình.
2. **Phiên bản chính sách học vụ** xác định cách xét đăng ký, học lại, rút học phần, tính kết quả hoặc chuyển tiếp. Có chính sách áp dụng theo khóa, có chính sách áp dụng theo kỳ hoặc theo sự kiện có điều khoản chuyển tiếp.
3. **Phiên bản quy tắc tổ chức cụ thể** có thể điều chỉnh xếp lịch, phân bổ suất, danh sách chờ hoặc phúc khảo trong một kỳ/đợt thi.

Căn cứ thực tế phải chỉ rõ cả ba khi chúng có liên quan. Không mặc định sinh viên khóa cũ luôn sử dụng mọi chính sách cũ; cũng không mặc định một chính sách mới được áp hồi tố cho mọi khóa. Văn bản của MS phải quy định phạm vi và cách chuyển tiếp, hệ thống chỉ thực hiện đúng căn cứ đó.

## 3. Khóa gán phải chứa đủ phạm vi

Một dòng “K2027 dùng V3” thường còn mơ hồ. K2027 có thể đồng thời gồm nhiều ngành, trình độ, hình thức đào tạo hoặc cơ sở. Ngay trong cùng ngành, chương trình chuẩn và chương trình liên kết có thể có yêu cầu khác nhau.

Một phạm vi gán có thể gồm:

```text
Cơ sở đào tạo: MS
Đơn vị/cơ sở học: Cơ sở A
Chương trình/ngành: CNTT
Trình độ: Đại học
Hình thức: Chính quy
Nhánh đào tạo: Chuẩn
Khóa tuyển sinh: K2027
Phiên bản được gán: MS-CNTT-V3
Quyết định gán: MS-QD-CT-2027-06
Hiệu lực nghiệp vụ: từ đợt nhập học K2027
```

Không nhất thiết cơ sở nào cũng cần toàn bộ các chiều trên. Phải dùng những chiều thực sự làm thay đổi chương trình hoặc thẩm quyền quản lý. Nếu bỏ một chiều khiến hai tập sinh viên có yêu cầu khác nhau bị gộp lại, khóa gán chưa đủ.

### 3.1. Các quan hệ không phải một-một

- Một phiên bản chương trình có thể dùng cho nhiều khóa nếu MS phê duyệt như vậy.
- Một khóa tuyển sinh có nhiều phạm vi ngành, nhánh hoặc hình thức nên có thể liên quan nhiều phiên bản khác nhau.
- Trong một phạm vi gán và khoảng hiệu lực xác định, không để hai phiên bản cùng có quyền áp dụng mặc định mà không có quy tắc phân giải.
- Một sinh viên có thể có hai lộ trình, ví dụ học song ngành. Mỗi lộ trình phải xác định chương trình riêng, không lấy một giá trị chung trên hồ sơ cá nhân để ghi đè cả hai.
- Lớp học phần có thể phục vụ sinh viên nhiều khóa. Không suy ngược rằng mọi người trong lớp đều cùng chương trình.

### 3.2. Gán mặc định cho khóa và gán thực tế cho sinh viên

Gán ở cấp khóa là **căn cứ mặc định** để xác lập chương trình cho lộ trình khi sinh viên nhập học. Sau đó, hệ thống cần giữ được căn cứ thực tế của từng lộ trình, vì có thể phát sinh chuyển ngành, quay lại học, chuyển cơ sở hoặc chuyển tiếp chương trình.

Hai cách vận hành thường gặp là lưu một liên kết đến quyết định gán của khóa, hoặc ghi nhận riêng lịch sử gán của từng lộ trình. Dù chọn cách nào, phải đạt hai kết quả:

- Tra cứu được phiên bản áp dụng hiện tại và tại các mốc quá khứ.
- Việc sửa một quy tắc gán mặc định không âm thầm làm thay đổi chương trình của những sinh viên đã được xác lập trước đó.

## 4. Dữ liệu và bằng chứng cần quản lý

| Đối tượng | Thông tin tối thiểu cần giữ | Câu hỏi mà dữ liệu phải trả lời được |
|---|---|---|
| Phiên bản chương trình | Mã phiên bản, cơ sở sở hữu, phạm vi ngành/lộ trình, trạng thái phê duyệt, yêu cầu học tập, văn bản phê duyệt | V3 gồm những yêu cầu đã được phê duyệt nào? |
| Quyết định gán cho khóa | Phạm vi khóa, phiên bản đích, mốc hiệu lực, trạng thái, người/phân cấp phê duyệt, căn cứ | Vì sao K2027 chính quy tại cơ sở A dùng V3? |
| Gán cho lộ trình sinh viên | Sinh viên và lộ trình, chương trình áp dụng, căn cứ gán, thời gian bắt đầu/kết thúc, lý do chuyển nếu có | Lan theo V3 hay V4 khi đăng ký kỳ này? |
| Liên kết chính sách | Chính sách, phiên bản, phạm vi áp dụng, hiệu lực và điều khoản chuyển tiếp | Dùng quy tắc học lại nào cho giao dịch này? |
| Ánh xạ thay thế/công nhận | Yêu cầu nguồn, yêu cầu đích, phạm vi phiên bản, tín chỉ được tính, giới hạn và căn cứ phê duyệt | Kết quả cũ được đáp ứng yêu cầu nào trong chương trình mới? |
| Dấu vết quyết định | Thời điểm xử lý, dữ kiện đầu vào cần thiết, phiên bản chương trình/chính sách, kết quả, lý do | Vì sao hệ thống chấp nhận hoặc từ chối tại thời điểm đó? |

Các tài liệu gốc và quyết định phải có thể truy xuất theo quyền của cán bộ học vụ. Không chỉ lưu một chuỗi mô tả tự do như “áp dụng chương trình cũ” vì chuỗi này không xác định được bộ yêu cầu cụ thể.

### 4.1. Hiệu lực nghiệp vụ khác thời điểm ghi nhận

Giả sử MS nhập quyết định vào hệ thống ngày 10/09 nhưng quyết định có hiệu lực từ đợt nhập học ngày 01/09. Có hai mốc khác nhau:

- **Hiệu lực nghiệp vụ:** từ khi nào quyết định được áp dụng theo văn bản.
- **Thời điểm ghi nhận:** khi nào hệ thống thực sự biết và lưu quyết định.

Giữ cả hai giúp phân biệt “dữ liệu đáng ra phải áp dụng” với “dữ liệu hệ thống đã sử dụng lúc xử lý”. Nếu phải sửa sai, cần lưu lịch sử chỉnh sửa và các giao dịch bị ảnh hưởng. Không được chỉ sửa mốc hiệu lực rồi coi mọi quyết định quá khứ đã tự động đúng theo.

### 4.2. Không sửa đè phiên bản đã làm căn cứ học vụ

Một chương trình đang được dùng để xét đăng ký hoặc tốt nghiệp phải có nội dung được kiểm soát. Sửa lỗi trình bày không làm đổi yêu cầu có thể được quản lý bằng lịch sử hiệu chỉnh. Thay học phần bắt buộc, điều kiện tiên quyết, tín chỉ hay cách hoàn thành khối kiến thức là thay đổi có ý nghĩa học vụ và cần quy trình phê duyệt tương ứng.

Cách quản lý an toàn là tạo phiên bản mới hoặc bản sửa đổi có mã riêng, nêu phạm vi áp dụng và quy tắc chuyển tiếp. Việc “V4 đã ban hành” không đồng nghĩa mọi lộ trình theo V3 đều được chuyển sang V4.

## 5. Quy trình gán phiên bản cho khóa tuyển sinh

### Bước 1. Xác định tập người học thuộc phạm vi quyết định

Đơn vị đào tạo xác nhận ngành, hình thức, nhánh, cơ sở và khóa tuyển sinh liên quan. Phải làm rõ sinh viên tuyển bổ sung, nhập học muộn hoặc được bảo lưu kết quả tuyển sinh sẽ thuộc khóa nào theo chính sách của MS. Không suy từ năm phát sinh tài khoản hay ngày cán bộ nhập hồ sơ.

**Đầu ra:** phạm vi có thể xác định được từng hồ sơ thuộc hoặc không thuộc, kèm các trường hợp cần xử lý ngoại lệ.

### Bước 2. Xác nhận phiên bản chương trình đủ điều kiện sử dụng

Kiểm tra phiên bản đúng cơ sở và ngành/lộ trình, đã được phê duyệt, đầy đủ cấu trúc yêu cầu và có hiệu lực phù hợp. Bản nháp có thể dùng để lập kế hoạch nội bộ nhưng không được trở thành căn cứ chính thức chỉ vì có mã phiên bản mới nhất.

**Đầu ra:** mã phiên bản và văn bản phê duyệt, không chỉ tên chương trình.

### Bước 3. Kiểm tra tính nhất quán trước khi phê duyệt gán

- Có quyết định gán đang hiệu lực chồng lên cùng phạm vi không?
- Học phần, nhóm tự chọn, quy tắc tiên quyết và yêu cầu hoàn thành có xác định rõ không?
- Các học phần đã đổi mã hoặc ngừng mở có phương án thay thế theo đúng phiên bản không?
- Chính sách học vụ tham chiếu có tương thích với khóa, kỳ và lộ trình không?
- Có sinh viên đã được gán hoặc đã phát sinh lần đăng ký cần được bảo vệ khi thay đổi không?

Không đồng nhất “chương trình hợp lệ” với “đã có kế hoạch mở lớp đầy đủ”. Thiếu kế hoạch mở một học phần là rủi ro triển khai cần báo, không phải lý do tự bỏ học phần khỏi chương trình.

### Bước 4. Phê duyệt và công bố căn cứ gán

Cấp có thẩm quyền theo phân quyền của MS phê duyệt phạm vi, phiên bản, thời điểm hiệu lực và điều khoản chuyển tiếp nếu có. Phòng đào tạo công bố cho đơn vị vận hành và người học thông tin phù hợp, đặc biệt khi yêu cầu khác khóa trước.

Một trạng thái minh họa của quyết định gán:

```mermaid
flowchart LR
    N["Nháp"] --> C["Chờ phê duyệt"]
    C --> P["Đã phê duyệt"]
    P --> E["Có hiệu lực"]
    E --> K["Kết thúc hiệu lực"]
    C --> R["Trả lại chỉnh sửa"]
    R --> N
```

“Kết thúc hiệu lực” nghĩa là không dùng quyết định đó để gán mới ngoài phạm vi được cho phép; không có nghĩa xóa căn cứ của các lộ trình đã được gán. Hủy một quyết định đã áp dụng cũng cần quyết định xử lý hậu quả, không chỉ chuyển trạng thái.

### Bước 5. Xác lập chương trình cho các lộ trình đủ điều kiện

Khi hoàn tất nhập học, đối chiếu hồ sơ với phạm vi gán. Với tập sinh viên đã tồn tại, có thể xử lý hàng loạt nhưng phải có danh sách kết quả, số thành công, số bị loại và lý do.

Nếu chưa tìm được duy nhất một quyết định gán hợp lệ, đưa hồ sơ vào danh sách cần giải quyết. Không tự chọn chương trình mới nhất, không sao chép từ bạn cùng lớp và không để hồ sơ tiếp tục đăng ký dựa trên giá trị rỗng.

Gán lặp lại cùng một căn cứ cho cùng lộ trình không được tạo hai lịch sử hiệu lực trùng nhau. Nếu quá trình xử lý hàng loạt bị gián đoạn, chạy tiếp phải phân biệt hồ sơ đã thành công với hồ sơ chưa được xử lý.

### Bước 6. Đối soát trước các mốc vận hành

Trước đợt đăng ký hoặc xét tốt nghiệp, phòng đào tạo kiểm tra các lộ trình chưa có chương trình, có gán chồng lấn, dùng bản chưa phê duyệt hoặc có ngoại lệ chưa được duyệt. Đây là kiểm soát dữ liệu học vụ, không phải cơ hội thay hàng loạt chương trình của khóa cũ theo phiên bản hiện hành.

## 6. Bất biến nghiệp vụ cần bảo vệ

1. **Không có chương trình ngầm định theo “mới nhất”.** Mỗi lộ trình được xử lý học vụ phải phân giải được căn cứ áp dụng hợp lệ.
2. **Không chồng lấn không kiểm soát.** Một lộ trình tại một thời điểm không có hai chương trình chính cùng phạm vi; học song ngành phải tách lộ trình.
3. **Không mất lịch sử.** Chuyển sang phiên bản mới không xóa chương trình trước, các lần đăng ký, lần thi hoặc quyết định công nhận cũ.
4. **Không đổi kết quả gốc để khớp chương trình đích.** Việc dùng kết quả cũ để đáp ứng yêu cầu mới được thể hiện bằng quyết định công nhận/ánh xạ.
5. **Không đánh đồng tương đương với đồng nhất.** Hai học phần được chấp nhận thay thế trong V3 chưa chắc được thay thế trong V4 hoặc theo chiều ngược lại.
6. **Không cộng tín chỉ hai lần trái quy định.** Một kết quả được dùng ở nhiều nơi chỉ khi chính sách của MS cho phép; tổng tín chỉ hoàn thành phải tuân theo quy tắc phân bổ của chương trình.
7. **Không ghi đè quyết định quá khứ bằng dữ liệu hiện tại.** Có thể tính lại hoặc điều chỉnh khi có căn cứ, nhưng phải giữ dấu vết trước và sau.
8. **Không biến chương trình thành quyền ưu tiên ngoài phạm vi.** Học phần bắt buộc không tự tạo suất lớp, tự miễn trùng lịch hoặc tự đứng đầu danh sách chờ.

## 7. Sản phẩm mẫu: hai khóa cùng học một ngành

### 7.1. Các căn cứ giả định tại MS

MS có ngành CNTT chính quy tại cơ sở A, nhánh chuẩn. Các phiên bản đã được phê duyệt như sau:

| Nội dung | MS-CNTT-V3, gán K2027 | MS-CNTT-V4, gán K2028 |
|---|---|---|
| Tín chỉ hoàn thành chương trình | 120 | 124 |
| Yêu cầu với học phần CT201 | Có trong khối bắt buộc | Có trong khối bắt buộc |
| Tiên quyết để đăng ký CT201 | Đạt CT101 | Đạt CT101 và CT105 |
| Học phần CT105 | Tự chọn trong một nhóm của V3 | Bắt buộc của V4 |
| Tự chọn chuyên ngành | Đủ 12 tín chỉ trong nhóm V3 | Đủ 12 tín chỉ trong nhóm V4 |

Các tổng tín chỉ là yêu cầu toàn chương trình; bảng chỉ trích các khác biệt cần dùng trong bài, không phải toàn bộ danh mục. Các nhóm tự chọn không được coi là giống nhau chỉ vì đều yêu cầu 12 tín chỉ.

Chính sách giả định **MS-HV-2028.1** áp dụng cho đăng ký HK1-2028 của cả hai khóa, theo phạm vi đã phê duyệt:

- Tiên quyết phải được xác nhận đạt trước khi chốt đăng ký; điểm đang chờ phúc khảo chưa được coi là đạt.
- Không chấp nhận trùng lịch giảng dạy. Danh sách chờ không chiếm suất chính thức nhưng khi chuyển vào lớp phải kiểm tra lại điều kiện.
- Suất lớp cấp theo thứ tự giao dịch được xác nhận hợp lệ trong phạm vi phân bổ của lớp; không tự ưu tiên khóa mới hơn.
- Kết quả công nhận tín chỉ chỉ được dùng cho tiên quyết sau khi quyết định công nhận có hiệu lực và có chỉ định đáp ứng học phần tương ứng.

Học lại và phúc khảo trong ví dụ tham chiếu lần lượt **MS-HL-2028.1** và **MS-PK-2028.1**. Chính sách chuyển tiếp V3 sang V4, nếu được sử dụng, phải có quyết định riêng **MS-CT-2028.1**. Những mã này không phải quy định thực tế ngoài bài.

### 7.2. Kiểm chứng điều kiện tiên quyết theo chương trình đã gán

Lan thuộc K2027, lộ trình đang được gán V3. Minh thuộc K2028, được gán V4. Cả hai đã đạt CT101 nhưng chưa đạt CT105 và cùng muốn học CT201 trong HK1-2028.

- Lan đáp ứng phần tiên quyết của CT201 trong V3.
- Minh chưa đáp ứng phần tiên quyết của CT201 trong V4.
- Lan chưa chắc được đăng ký thành công: còn phải xét lịch, suất, cửa sổ đăng ký và các điều kiện khác của MS-HV-2028.1.

Nếu hệ thống lấy V4 cho cả hai vì CT201 đang được mở trong năm 2028, Lan bị từ chối sai. Nếu lấy điều kiện nhẹ hơn của V3 cho mọi người cùng lớp, Minh được chấp nhận sai.

Lớp CT201-01 cần mô tả rõ học phần được tổ chức và phạm vi chương trình mà lớp có thể đáp ứng. Điều kiện học thuật có thể được phân giải theo chương trình của từng người học; lịch, địa điểm và chỉ tiêu là dữ kiện của lớp học phần. Nếu nội dung giảng dạy đã thay đổi đến mức lớp không còn đáp ứng V3, MS phải có ánh xạ hoặc phương án tổ chức được phê duyệt, không chỉ giữ nguyên mã CT201 rồi coi tương đương.

### 7.3. Trùng lịch, tranh suất cuối và danh sách chờ

CT201-01 còn một suất. Lan và Huy đều theo V3, đã đạt tiên quyết và gửi yêu cầu gần nhau. Theo MS-HV-2028.1:

1. Mỗi yêu cầu phải xác định được chương trình và kiểm tra các điều kiện của người học.
2. Chỉ một yêu cầu được xác nhận chiếm suất cuối; không để cả hai cùng thành công dựa trên một số dư sĩ số cũ.
3. Người còn lại có thể vào danh sách chờ theo quy định của lớp, không được ghi nhận như đã đăng ký chính thức.

Giả sử Lan vào danh sách chờ, sau đó đăng ký một lớp khác có lịch trùng CT201-01. Khi có suất, hệ thống phải kiểm tra lại lịch và các căn cứ còn hiệu lực trước khi chuyển Lan vào lớp. Đã đạt tiên quyết theo V3 ở lúc vào danh sách chờ không phải cam kết vô điều kiện về việc được nhận lớp sau đó.

Nếu Lan đã được phê duyệt chuyển chương trình trong thời gian chờ, lần xét chuyển vào lớp phải sử dụng căn cứ áp dụng đúng theo quyết định chuyển tiếp. Không được giữ một kết quả kiểm tra cũ mà bỏ qua thay đổi có ý nghĩa học vụ.

### 7.4. Học lại không đồng nghĩa đổi chương trình

Huy thuộc K2027/V3, không đạt CT201 trong HK1-2028 và muốn học lại ở HK2-2028. Theo MS-HL-2028.1, ví dụ này giả định Huy phải đăng ký một lớp học lại hợp lệ:

- Lần đăng ký mới liên kết với học phần cần học lại và lịch sử lần học trước, nhưng không ghi đè lần đăng ký cũ.
- V3 vẫn là căn cứ yêu cầu của lộ trình nếu chưa có quyết định chuyển chương trình.
- Cách chọn điểm để tính tích lũy do MS-HL-2028.1 quy định; không tự chọn điểm cao nhất hoặc mới nhất theo suy đoán.
- Nếu CT201 cũ không còn mở, phải có học phần thay thế được chấp thuận cho yêu cầu CT201 của V3.

Nếu chính sách chỉ yêu cầu thi lại trong một đợt thi và không học lại, cần quản lý lần thi theo chính sách thi tương ứng. Không tạo lần đăng ký học phần mới chỉ để lưu điểm thi lại.

### 7.5. Phúc khảo thay đổi kết quả, không tự thay chương trình

Minh theo V4 có kết quả CT105 chưa đạt và đã nộp yêu cầu phúc khảo. Theo MS-PK-2028.1 kết hợp MS-HV-2028.1 trong ví dụ:

- Khi yêu cầu còn chờ giải quyết, chưa được dùng CT105 để vượt điều kiện tiên quyết.
- Sau quyết định phúc khảo làm kết quả chính thức chuyển thành đạt, phải cập nhật kết quả có lịch sử và xem xét lại các yêu cầu đang chờ liên quan.
- Nếu thời hạn đăng ký đã kết thúc hoặc lớp đã hết suất, kết quả phúc khảo không tự tạo quyền đăng ký hồi tố. Cần xử lý theo điều khoản ngoại lệ của MS nếu có.

Lưu cả phiên bản kết quả và thời điểm quyết định giúp giải thích vì sao một yêu cầu trước đó bị từ chối hợp lệ dù kết quả hiện tại đã đạt.

### 7.6. Công nhận tín chỉ phải chỉ đích yêu cầu được đáp ứng

Hoa chuyển đến MS và được gán vào lộ trình K2028/V4. Một học phần đã học ở nơi khác chỉ có thể thay yêu cầu CT105 khi quyết định công nhận hợp lệ xác định rõ:

- Kết quả nguồn và căn cứ đánh giá tương đương.
- Yêu cầu đích CT105 trong V4, số tín chỉ được công nhận và giới hạn sử dụng.
- Ngày hiệu lực, người có thẩm quyền và khả năng dùng cho tiên quyết theo chính sách MS.

Không chỉ ghi “công nhận 3 tín chỉ” rồi cho qua mọi điều kiện thiếu. Công nhận tín chỉ tổng quát có thể chưa đủ để đáp ứng CT105, và công nhận CT105 trong V3 chưa tự động chứng minh đáp ứng CT105 trong V4.

### 7.7. Bộ kết quả đầu-cuối có thể nghiệm thu

Ca này độc lập với tình huống tranh suất ở mục 7.3. Sử dụng lại Lan và Minh ở mục 7.2, bổ sung: cả hai thuộc MS/cơ sở A/CNTT/đại học/chính quy/nhánh chuẩn; CT201-01 đáp ứng CT201 của cả V3 và V4, còn hai suất, đang trong cửa sổ đăng ký HK1-2028 và cả hai không trùng lịch. Không có ngoại lệ cá nhân. Khi nhập học từng khóa, MS đã ban hành hai quyết định gán sau, đúng thẩm quyền và có hiệu lực cho đợt nhập học tương ứng:

| Quyết định gán giả định | Phạm vi khóa ngoài các chiều chung trên | Phiên bản đích | Lộ trình đã xác lập |
|---|---|---|---|
| MS-QD-CT-2027-06 | K2027 | MS-CNTT-V3 | LP-LAN |
| MS-QD-CT-2028-06 | K2028 | MS-CNTT-V4 | LP-MINH |

**Luồng xử lý:** xác nhận hồ sơ nhập học và phạm vi → kiểm tra chương trình đã phê duyệt → tìm duy nhất quyết định gán phù hợp → ghi nhận căn cứ cho lộ trình → đối soát trước đợt đăng ký → kiểm tra CT201 theo từng lộ trình và MS-HV-2028.1 → lưu quyết định. Việc đăng ký năm 2028 chỉ tra lại căn cứ đã xác lập, không gán lại mọi sinh viên theo K2028.

**Sản phẩm đầu ra: bảng gán và sổ quyết định đăng ký**

| Hồ sơ quyết định tại lúc chốt đăng ký | LP-LAN | LP-MINH |
|---|---|---|
| Căn cứ chương trình | MS-CNTT-V3 qua MS-QD-CT-2027-06 | MS-CNTT-V4 qua MS-QD-CT-2028-06 |
| Kỳ, lớp được yêu cầu | HK1-2028, CT201-01 | HK1-2028, CT201-01 |
| Chính sách đăng ký | MS-HV-2028.1 | MS-HV-2028.1 |
| Bằng chứng học thuật | CT101 đạt; CT105 chưa đạt nhưng không là tiên quyết CT201 của V3 | CT101 đạt; CT105 chưa đạt, thiếu tiên quyết CT201 của V4 |
| Điều kiện tổ chức đã kiểm tra | Không trùng lịch, còn suất, đúng cửa sổ | Không trùng lịch, còn suất, đúng cửa sổ |
| Kết quả và lý do | Xác nhận một lần đăng ký chính thức; đạt cả học thuật và tổ chức | Từ chối yêu cầu vì thiếu CT105; không chiếm suất |
| Dấu vết cần lưu cùng kết quả | Mốc xét, mã yêu cầu, căn cứ gán, phiên bản kết quả nguồn và người/hệ thống ra quyết định | Mốc xét, mã yêu cầu, căn cứ gán, phiên bản kết quả nguồn và người/hệ thống ra quyết định |

Sau ca này chỉ Lan chiếm một suất; lớp còn một suất. Yêu cầu bị từ chối của Minh vẫn có lịch sử xử lý, nhưng không được ghi như một lần đăng ký chính thức hay một lần thi.

**Tiêu chí chấp nhận của bộ sản phẩm:**

| Mã | Given | When | Then |
|---|---|---|---|
| AC1 | Hồ sơ K2027 khớp đầy đủ phạm vi, có duy nhất quyết định V3 hợp lệ | Xác lập LP-LAN lúc nhập học | Lưu V3, căn cứ và hiệu lực; chạy lại cùng căn cứ không sinh gán trùng |
| AC2 | Hai lộ trình có dữ kiện kết quả và lớp như bảng trên | Xét đăng ký CT201 | Lan được nhận, Minh bị từ chối; mở được căn cứ khác nhau cho từng người |
| AC3 | Hồ sơ K2028 chưa có nhánh, trong khóa có hai nhánh dùng hai phiên bản | Chạy gán hàng loạt | Đưa vào danh sách cần bổ sung phạm vi, không chọn V4 chỉ vì mới hơn |
| AC4 | Có hai quyết định đang hiệu lực cùng phủ một phạm vi | Đối soát trước đăng ký | Ghi nhận xung đột, chưa dùng kết quả phân giải mơ hồ để ra quyết định; chuyển cán bộ có thẩm quyền xử lý |

**Ba lựa chọn thiết kế và lý do:** (1) Lưu căn cứ trên từng lộ trình để việc sửa gán mặc định không đổi lịch sử của người đã nhập học. (2) Tách phiên bản chương trình khỏi MS-HV-2028.1 để cùng một chính sách kỳ học vẫn kiểm tra đúng tiên quyết của hai khóa. (3) Tách kết quả học thuật khỏi nhận suất lớp để Minh không chiếm chỗ khi chưa đủ điều kiện và kết quả của Lan vẫn phải qua kiểm tra vận hành. AC3 và AC4 là nhánh ngoại lệ: yêu cầu xử lý dữ liệu/quyết định trước khi tiếp tục, không tự hợp thức hóa bằng chương trình mới nhất.

## 8. Thay đổi gán và các trường hợp ngoại lệ

### 8.1. Chuyển phiên bản không chỉ là thay một mã

Trước khi chuyển một lộ trình từ V3 sang V4, cần đánh giá ít nhất:

| Hạng mục | Việc cần làm rõ |
|---|---|
| Căn cứ và đối tượng | Quyết định nào cho phép chuyển, bắt buộc hay theo nguyện vọng, có yêu cầu chấp thuận của sinh viên không? |
| Mốc hiệu lực | Chuyển từ kỳ nào; giao dịch đang xử lý được giữ hay đánh giá lại? |
| Kết quả đã có | Kết quả nào đáp ứng yêu cầu V4, kết quả nào chỉ lưu lịch sử nhưng không tính vào hoàn thành? |
| Yêu cầu bổ sung | Học phần, nhóm tín chỉ hoặc chuẩn hoàn thành nào còn thiếu? |
| Lần đăng ký hiện hữu | Lớp đang học có tiếp tục đáp ứng chương trình đích không? |
| Ngoại lệ đã được duyệt | Miễn học, công nhận tín chỉ hoặc kéo dài thời gian có còn giá trị theo quyết định chuyển tiếp không? |
| Thông tin người học | Người học được biết rõ phần đã công nhận và phần phải hoàn thành thêm chưa? |

Trình tự phù hợp là lập phương án chuyển, đánh giá tác động trên từng lộ trình, phê duyệt, ghi nhận gán mới và đối soát các giao dịch liên quan. Không áp dụng thay đổi hàng loạt chỉ vì đã tạo xong V4.

### 8.2. Những tình huống dễ gán sai

| Tình huống | Cách xác định cần có | Suy luận phải tránh |
|---|---|---|
| Nhập học muộn hoặc tuyển bổ sung | Quyết định nhập học xác định khóa và nhánh chương trình | Lấy năm tạo tài khoản làm khóa |
| Bảo lưu rồi quay lại | Chính sách quay lại học và quyết định tiếp tục/chuyển tiếp chương trình | Tự chuyển sang chương trình của lớp đang học chung |
| Chuyển ngành | Lộ trình đích và quyết định công nhận kết quả từ lộ trình nguồn | Đổi ngành nhưng giữ nguyên chương trình cũ |
| Chuyển cơ sở hoặc hình thức | Xác nhận phạm vi chương trình đích, thẩm quyền và ánh xạ kết quả | Cho rằng cùng ngành thì yêu cầu hoàn toàn giống nhau |
| Học song ngành | Hai lộ trình và quy tắc chia sẻ tín chỉ được phê duyệt | Gán một chương trình chung cho cả hồ sơ cá nhân |
| Học kéo dài qua nhiều khóa mới | Chương trình hiện hữu và phương án hoàn tất/thay thế hợp lệ | Đến năm mới thì tự cập nhật chương trình |
| Gán nhầm khi nhập học | Quyết định sửa sai, lịch sử trước/sau, danh sách giao dịch bị ảnh hưởng | Sửa âm thầm rồi coi kết quả xử lý cũ chưa từng tồn tại |

Gán sai do dữ liệu và chuyển chương trình theo quyết định là hai nghiệp vụ khác nhau. Sửa sai có thể cần xác định căn cứ đúng từ thời điểm trước; chuyển chương trình tạo căn cứ mới theo mốc được phê duyệt. Cả hai đều cần truy vết nhưng không nên dùng cùng một lý do “cập nhật hồ sơ”.

## 9. Cách xác định căn cứ cho một quyết định học vụ

Với yêu cầu đăng ký hoặc kiểm tra hoàn thành của một sinh viên, có thể dùng chuỗi câu hỏi sau:

```mermaid
flowchart TD
    A["Xác định người học và lộ trình"] --> B["Tìm quyết định gán tại mốc xét"]
    B --> C{"Duy nhất căn cứ hợp lệ?"}
    C -->|Không| X["Chờ giải quyết thiếu hoặc xung đột căn cứ"]
    C -->|Có| D["Lấy phiên bản chương trình và yêu cầu đích"]
    D --> E["Chọn chính sách MS đúng kỳ, đối tượng và hiệu lực"]
    E --> F["Đối chiếu kết quả, công nhận và ngoại lệ có hiệu lực"]
    F --> G["Xét học thuật và điều kiện tổ chức theo loại quyết định"]
    G --> H["Lưu kết quả, lý do, mốc xét và toàn bộ căn cứ"]
```

Chuỗi này không có nghĩa mọi quyết định dùng một mốc thời gian duy nhất. Ví dụ, điều kiện đăng ký có thể xét tại lúc chốt yêu cầu, trong khi xét tốt nghiệp dùng ngày khóa sổ hồ sơ theo quyết định của MS. Phải nêu rõ mốc đánh giá và cách xử lý quyết định được ghi nhận muộn; không tự suy từ ngày hiện tại.

### 9.1. Từ đăng ký đến xét tốt nghiệp

Cùng chương trình V3 nhưng hai quyết định có phạm vi khác nhau:

- Đăng ký CT201 kiểm tra yêu cầu tương ứng và điều kiện vận hành tại thời điểm đăng ký.
- Xét tốt nghiệp kiểm tra toàn bộ cấu trúc V3, việc phân bổ tín chỉ vào các khối, các kết quả công nhận và các điều kiện hoàn thành khác của đúng chính sách MS.

Đủ tổng 120 tín chỉ chưa chứng minh hoàn thành V3 nếu thiếu một học phần bắt buộc hoặc nhóm tự chọn chưa đủ. Ngược lại, không được yêu cầu sinh viên V3 đạt 124 tín chỉ chỉ vì V4 đang là chương trình hiện hành của ngành.

Khi một kết quả được thay đổi sau khóa sổ, như phúc khảo hoặc hủy công nhận tín chỉ, cần tạo vụ việc rà soát theo thẩm quyền. Không âm thầm viết lại kết luận xét tốt nghiệp đã phê duyệt.

## 10. Tình huống kiểm chứng khi nghiệm thu nghiệp vụ

| Ca kiểm chứng | Dữ kiện chính | Kết quả cần quan sát |
|---|---|---|
| Hai khóa, cùng lớp | Lan V3 và Minh V4 đều đạt CT101, chưa đạt CT105 | Kết quả kiểm tra tiên quyết khác nhau và giải thích đúng phiên bản |
| Phạm vi thiếu nhánh | Có hai chương trình cho K2028 nhưng hồ sơ chưa xác định nhánh | Chặn gán tự động, không chọn bản mới hơn |
| Chồng lấn quyết định | Hai quyết định cùng hiệu lực cho cùng phạm vi | Phát hiện xung đột trước khi áp dụng |
| Bản nháp | Phiên bản mới chưa được phê duyệt | Không dùng làm căn cứ chính thức |
| Chạy lại gán hàng loạt | Một số hồ sơ đã gán thành công trước khi bị gián đoạn | Không tạo gán trùng hoặc thay căn cứ đã xác lập |
| Tranh suất cuối | Hai sinh viên đều hợp lệ, lớp còn một suất | Chỉ một đăng ký chính thức thành công, không vượt chỉ tiêu |
| Chuyển từ chờ | Sinh viên đã có lịch xung đột hoặc đã đổi chương trình | Kiểm tra lại trước khi nhận lớp, lưu lý do nếu không chuyển được |
| Học lại sau thay đổi chương trình ngành | Sinh viên V3 đăng ký lại khi ngành đã có V4 | Không tự đổi gán; dùng phương án lớp/thay thế đúng V3 |
| Phúc khảo đang chờ | Học phần tiên quyết chưa đạt, chưa có quyết định mới | Không coi yêu cầu phúc khảo là kết quả đạt |
| Công nhận sai phạm vi | Quyết định chỉ công nhận tín chỉ chung, không chỉ định CT105 | Không tự miễn tiên quyết CT105 |
| Sửa gán quá khứ | Phát hiện gán nhầm sau khi đã đăng ký | Giữ lịch sử và lập danh sách quyết định cần rà soát |
| Xét hoàn thành | Đủ tổng tín chỉ nhưng thiếu khối bắt buộc theo bản được gán | Không kết luận hoàn thành chỉ dựa trên tổng tín chỉ |

Nghiệm thu không chỉ xem trạng thái cuối. Cần mở được căn cứ gán, phiên bản chương trình, phiên bản chính sách và dữ kiện kết quả đã dùng trong từng quyết định. Thông báo cho sinh viên nên nêu yêu cầu còn thiếu một cách dễ hiểu, thay vì chỉ báo “không hợp lệ”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng V4 cho mọi sinh viên CNTT vì là bản mới nhất | Bỏ qua căn cứ gán, khiến Lan theo V3 bị yêu cầu CT105 sai | Sai: lấy bản hiện hành theo ngành → Đúng: phân giải lộ trình, phạm vi và quyết định gán có hiệu lực tại mốc xét |
| Gán khóa từ năm tạo tài khoản hoặc lấy chương trình của bạn cùng lớp | Nhầm dữ kiện vận hành với hồ sơ nhập học; tuyển bổ sung hoặc lớp nhiều khóa bị gộp sai | Đối chiếu quyết định nhập học và các chiều ngành, hình thức, nhánh, cơ sở; thiếu phạm vi thì yêu cầu bổ sung thay vì tự đoán |
| Chuyển V3 sang V4 bằng sửa một ô, rồi tính thiếu `124 - 90` | Không đánh giá ánh xạ và làm mất lịch sử; 6 tín chỉ không dùng trong V4 vẫn bị tính vào tổng | Lập phương án chuyển có phê duyệt, giữ gán cũ và bảng phân bổ; trong ca chuyển của bài phải tính `124 - 84 = 40` |
| Coi “khóa cũ dùng toàn bộ quy chế cũ” hoặc lấy mọi chính sách mới áp hồi tố | Gộp phiên bản chương trình với chính sách học vụ, làm sai cách xét học lại/phúc khảo | Lưu riêng chương trình và phiên bản chính sách; kiểm tra phạm vi, kỳ/đợt, hiệu lực và điều khoản chuyển tiếp trước mỗi loại quyết định |
| Công nhận “3 tín chỉ” rồi tự cho qua CT105 của V4 | Thiếu yêu cầu đích và quyền dùng cho tiên quyết, dẫn đến chấp nhận đăng ký không có căn cứ | Chỉ dùng khi quyết định có hiệu lực chỉ định đáp ứng CT105 trong V4 và cho phép dùng cho tiên quyết; nếu thiếu phải xin làm rõ, không tự mở rộng |
| Đạt tiên quyết hoặc đã ở danh sách chờ thì mặc nhiên có suất | Nhầm điều kiện học thuật với quyền nhận lớp, gây vượt chỉ tiêu hoặc nhận người đang trùng lịch | Xét lại chương trình/chính sách, kết quả, lịch và suất khi chốt nhận lớp; chỉ tạo đăng ký chính thức khi toàn bộ điều kiện đạt |

## Bài thực hành

Các bài độc lập, không cộng số suất hoặc tín chỉ giữa các bài. Mỗi bài dùng dữ kiện riêng dưới đây và các định nghĩa của bài học.

### Bài 1. Phân giải phạm vi gán và chạy lại

Tại MS, hai quyết định đã phê duyệt và có hiệu lực cho K2028, ngành CNTT/đại học/chính quy/cơ sở A: QD-CHUAN gán nhánh chuẩn vào V4, QD-LK gán nhánh liên kết vào V-LK1. Không có quyết định khác trong bộ dữ liệu của bài tập. Mai thuộc nhánh chuẩn; Nam thuộc nhánh liên kết; Trúc chưa xác định nhánh. Cả ba chưa có gán cho lộ trình. Đợt xử lý đầu đã gán thành công Mai và Nam rồi gián đoạn trước khi xử lý Trúc.

**Đầu ra:** Lập bảng ba hồ sơ gồm chương trình/căn cứ hoặc lý do chưa gán; mô tả kết quả khi chạy lại cả ba hồ sơ, bảo đảm không tạo lịch sử trùng và không lấy năm làm khóa gán duy nhất.

### Bài 2. Tiên quyết và suất cuối

Sử dụng các căn cứ giả định của MS ở mục 7. Tại thời điểm chốt đăng ký HK1-2028:

- An thuộc K2027, cơ sở A, CNTT chính quy nhánh chuẩn; lộ trình hiện tại được gán V3. An đạt CT101, chưa đạt CT105, không có lịch trùng CT201-01.
- Bình thuộc K2028 cùng phạm vi; được gán V4. Bình đạt CT101. Hồ sơ CT105 đang chờ phúc khảo, kết quả chính thức hiện tại là chưa đạt.
- Chi thuộc K2028, được gán V4, đã đạt CT101. Quyết định công nhận có hiệu lực trước lúc chốt đăng ký xác nhận kết quả ngoài MS đáp ứng CT105 của V4 và được dùng cho tiên quyết.
- CT201-01 còn một suất. An và Chi đều không có trở ngại khác; giao dịch hợp lệ của An được xác nhận trước Chi theo MS-HV-2028.1.

**Đầu ra:** Bảng đánh giá ba sinh viên, tách tiên quyết, kết quả nhận lớp và căn cứ; trả lời thêm:

1. Ai đạt điều kiện tiên quyết CT201 ở thời điểm chốt? Ai được suất chính thức?
2. Vì sao không thể dùng kết quả tiên quyết đạt để kết luận Chi đã đăng ký thành công?
3. Nếu Bình được phúc khảo thành đạt sau khi lớp đã đầy, cần phân biệt những quyết định nào?

### Bài 3. Đánh giá phương án chuyển chương trình

Phòng đào tạo chuẩn bị phương án chuyển một lộ trình từ V3 sang V4 theo dự thảo quyết định MS-CT-2028.1. Sinh viên đó có 90 tín chỉ đã được tính hợp lệ trong V3. Phương án ánh xạ dự kiến cho phép 84 tín chỉ đáp ứng các khối tương ứng của V4; 6 tín chỉ còn lại chỉ giữ lịch sử và không tính vào V4. Trong 40 tín chỉ còn phải hoàn thành theo V4, có CT105 3 tín chỉ. Chưa có quyết định chuyển chính thức.

**Đầu ra:** Phiếu đánh giá phương án có phép tính, căn cứ hiện tại và danh mục bằng chứng cần lưu; trả lời:

1. Sinh viên còn thiếu bao nhiêu tín chỉ theo phương án V4? Có được dùng tổng 90 để trừ trực tiếp cho 124 không?
2. Khi phương án mới ở trạng thái dự thảo, chương trình nào tiếp tục là căn cứ chính thức của lộ trình đang theo V3?
3. Cần lưu dữ liệu nào để giải thích việc chuyển và không mất 6 tín chỉ lịch sử?

### Bài 4. Sửa gán nhầm sau khi có quyết định đăng ký

Hà thuộc K2027/MS/cơ sở A/CNTT/đại học/chính quy/nhánh chuẩn, đáng ra áp dụng V3 theo MS-QD-CT-2027-06. Ngày 10/09/2028 lúc 09:00, hồ sơ bị gán nhầm V4 từ quyết định dành cho K2028; yêu cầu đăng ký CT201 bị từ chối vì Hà đạt CT101 nhưng chưa đạt CT105. MS phát hiện ngày 11/09 và có quyết định sửa sai MS-SAI-2028.1, ghi nhận cùng ngày, xác nhận căn cứ V3 từ đợt nhập học K2027. Khi phát hiện thì cửa sổ đăng ký đã hết và lớp đã đầy. MS-HV-2028.1 trong ca này không tự cho đăng ký hồi tố; vụ việc ngoài cửa sổ cần trình người có thẩm quyền xem xét.

**Đầu ra:** Thiết kế phiếu xử lý gồm lịch sử trước/sau, hai loại mốc thời gian, danh sách quyết định bị ảnh hưởng và hướng xử lý yêu cầu đăng ký. Chỉ rõ điều gì được xác nhận về học thuật, điều gì vẫn cần quyết định riêng; không xóa lần từ chối cũ hoặc lấy suất của người khác.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Mai dùng V4 qua QD-CHUAN; Nam dùng V-LK1 qua QD-LK. Trúc chưa thể gán vì thiếu nhánh, phải ở danh sách cần giải quyết. Chạy lại nhận diện hai gán đã thành công và không tạo gán mới trùng căn cứ/hiệu lực; Trúc vẫn chưa được tự chọn chương trình. Khóa K2028 không phân biệt được hai nhánh nên không đủ làm khóa gán duy nhất.

**Bài 2.**

1. An đạt tiên quyết theo V3. Bình chưa đạt tiên quyết theo V4 vì kết quả chính thức CT105 chưa đạt. Chi đạt tiên quyết theo V4 nhờ quyết định công nhận đúng đích đã có hiệu lực. An được xác nhận suất cuối theo thứ tự xử lý được quy định; Chi không có suất chính thức và có thể được đưa vào danh sách chờ nếu đáp ứng quy tắc tham gia.
2. Chương trình xác định yêu cầu học thuật, không tạo thêm chỉ tiêu lớp. Chi còn chịu điều kiện tổ chức lớp, lịch và phân bổ suất. Danh sách chờ và đăng ký chính thức là hai trạng thái khác nhau.
3. Cần tách quyết định phúc khảo làm thay đổi kết quả CT105, việc đánh giá lại tiên quyết, và quyết định nhận vào lớp. Đạt tiên quyết về sau không tự đảo ngược phân bổ suất hay thời hạn đã hết; ngoại lệ nếu có phải dựa vào chính sách và thẩm quyền của MS.

**Bài 3.**

1. Phương án cho V4 còn thiếu `124 - 84 = 40` tín chỉ theo cách phân bổ đã nêu. Không được tính `124 - 90 = 34`, vì 6 tín chỉ không được công nhận vào V4. CT105 nằm trong 40 tín chỉ này, không cộng thêm một lần nữa thành 43. Ngoài số lượng, vẫn phải hoàn thành đúng các yêu cầu thành phần của V4.
2. V3 tiếp tục là căn cứ chính thức khi chưa có quyết định chuyển hợp lệ có hiệu lực. Có thể dùng V4 để mô phỏng kế hoạch, nhưng phải phân biệt rõ kết quả dự kiến với kết quả học vụ chính thức.
3. Cần lịch sử gán V3, phiên bản V4 đích, quyết định và mốc chuyển, bảng ánh xạ từng kết quả/yêu cầu, 84 tín chỉ được sử dụng theo khối, 6 tín chỉ không được sử dụng trong V4, yêu cầu còn thiếu, các giao dịch bị ảnh hưởng và dấu vết phê duyệt. Không xóa điểm hay lần học nguồn của 6 tín chỉ chỉ vì chúng không còn được tính vào chương trình đích.

**Bài 4.** Phiếu phải giữ gán nhầm V4 và quyết định từ chối ngày 10/09 dưới dạng lịch sử, liên kết bản sửa V3 với MS-SAI-2028.1 và lý do sai phạm vi khóa. Ghi riêng hiệu lực nghiệp vụ từ đợt nhập học K2027 và thời điểm ghi nhận sửa sai 11/09; không làm như hệ thống đã biết V3 lúc 09:00 ngày 10/09. Liệt kê yêu cầu CT201 cùng các quyết định khác có dùng gán nhầm để rà soát. Theo V3 và kết quả đã cho, Hà đạt tiên quyết CT201; tuy nhiên cửa sổ đã hết và lớp đã đầy nên chưa được xác nhận đăng ký. Lập vụ việc trình thẩm quyền về hậu quả của sai gán, lưu kết quả xem xét hoặc phương án lớp khác nếu được duyệt. Đây là sửa căn cứ sai, không phải tự nguyện chuyển V4 sang V3; sửa gán không tự đảo phân bổ suất.

</details>

## Câu hỏi tự kiểm tra

1. Một phiên bản chương trình có nhất thiết chỉ gán được cho một khóa tuyển sinh không? Vì sao?
2. Kết thúc hiệu lực quyết định gán có xóa căn cứ của sinh viên đã được gán không?
3. Tại sao hai sinh viên cùng học CT201-01 vẫn có thể được kiểm tra tiên quyết khác nhau?
4. Khi sinh viên theo V3 chỉ thi lại theo chính sách thi của MS, có cần đổi chương trình hoặc tạo lần đăng ký học phần mới không?
5. Phúc khảo đổi kết quả sau khóa sổ xét tốt nghiệp có cho phép âm thầm sửa kết luận đã phê duyệt không?
6. Đủ tổng 120 tín chỉ có luôn đủ để kết luận hoàn thành V3 không? Cần kiểm tra thêm điều gì?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Không. Nhiều khóa có thể dùng một phiên bản nếu quyết định của MS cho phép và phạm vi từng khóa khớp; mã năm không quyết định quan hệ một-một.
2. Không. Kết thúc hiệu lực hạn chế việc gán mới theo phạm vi quyết định; các lộ trình đã xác lập vẫn cần căn cứ lịch sử và phương án hoàn tất/chuyển tiếp được phê duyệt.
3. Lớp học phần là đơn vị tổ chức giảng dạy, còn yêu cầu học thuật phân giải theo chương trình từng lộ trình. V3 yêu cầu CT101, V4 yêu cầu thêm CT105 trong ví dụ; chỉ học chung lớp không làm hai chương trình đồng nhất.
4. Không tự đổi hoặc tạo mới. Lần thi được ghi riêng theo chính sách thi áp dụng; chỉ tạo lần đăng ký mới khi nghiệp vụ thực sự là học lại/đăng ký lớp theo căn cứ được phê duyệt, không phải để lưu điểm thi lại.
5. Không. Phải giữ kết luận và kết quả nguồn trước thay đổi, lập vụ việc rà soát theo thẩm quyền và lưu quyết định điều chỉnh nếu có; dữ liệu hiện tại không được xóa lý do của quyết định quá khứ.
6. Không. Cần kiểm tra học phần bắt buộc, từng khối/nhóm tự chọn, phân bổ tín chỉ không trùng trái quy định, hiệu lực công nhận và các điều kiện hoàn thành của đúng V3 cùng chính sách MS áp dụng; tổng số không chứng minh đủ cấu trúc.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyết định gán xác định cơ sở đào tạo, ngành/lộ trình, khóa và các chiều làm thay đổi chương trình; hồ sơ thiếu chiều được tách xử lý.
- [ ] Mỗi phiên bản được dùng chính thức có văn bản phê duyệt, nội dung yêu cầu được kiểm soát và phạm vi hiệu lực xác định.
- [ ] Tại mốc xét, từng lộ trình phân giải được duy nhất căn cứ hợp lệ; ca thiếu hoặc chồng lấn không tự chọn bản mới nhất.
- [ ] Chạy lại gán hàng loạt không tạo gán trùng; có danh sách thành công, chưa xử lý và lý do bị loại.
- [ ] Tra cứu được cả hiệu lực nghiệp vụ lẫn thời điểm ghi nhận, cùng gán trước/sau khi chuyển hoặc sửa sai.
- [ ] Kiểm thử Lan/V3 và Minh/V4 cho kết quả tiên quyết khác nhau theo đúng phiên bản; chính sách học vụ được chọn riêng theo phạm vi.
- [ ] Ca tranh suất cuối chỉ nhận một đăng ký chính thức; chuyển từ chờ kiểm tra lại lịch, kết quả, chương trình và suất.
- [ ] Học lại giữ liên kết lần đăng ký cũ; thi lại không tự tạo lần đăng ký mới hay đổi khóa/chương trình.
- [ ] Phúc khảo đang chờ và công nhận tín chỉ chung không tự miễn tiên quyết; sau quyết định mới có lịch sử và rà soát ảnh hưởng.
- [ ] Chuyển V3 sang V4 có ánh xạ từng yêu cầu, không tính trùng hoặc xóa kết quả nguồn; xét hoàn thành kiểm tra khối bắt buộc chứ không chỉ tổng tín chỉ.

## 12. Kết luận

Gán phiên bản chương trình cho khóa tuyển sinh tạo ra đường nối có thể kiểm chứng giữa quyết định đào tạo và quyền, nghĩa vụ học tập của từng lộ trình sinh viên. Chất lượng của nghiệp vụ này nằm ở phạm vi gán rõ ràng, căn cứ đã phê duyệt, lịch sử không bị ghi đè và cách xử lý thay đổi có kiểm soát.

Một phép kiểm tra ngắn nhưng hữu ích là: **với bất kỳ quyết định đăng ký, công nhận hay hoàn thành nào, có giải thích được “sinh viên nào, lộ trình nào, phiên bản chương trình nào, chính sách nào, tại mốc nào và vì sao” hay không?** Nếu chưa trả lời được, dữ liệu gán chương trình chưa đủ tin cậy để làm căn cứ học vụ.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ tra cứu khung đào tạo và công nhận kết quả, không xác nhận các mã MS giả định. Khi áp dụng tại một cơ sở thực, phải đối chiếu văn bản áp dụng, các sửa đổi và quy định nội bộ có hiệu lực cho đúng khóa; không dùng một văn bản chung thay cho quyết định gán cụ thể.

1. **Bộ Giáo dục và Đào tạo — Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra cứu căn cứ hình thành, phê duyệt và rà soát chương trình, từ đó xác định hồ sơ cần có cho phiên bản được gán. Tìm theo số văn bản tại [Cổng Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu phạm vi áp dụng theo khóa, chương trình/kế hoạch học tập, đăng ký học tập và công nhận kết quả; đối chiếu quy chế cụ thể của cơ sở trước khi đặc tả gán và chuyển tiếp. Tìm theo số văn bản tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
3. **European Commission — ECTS Users’ Guide 2015.** Tra cứu các phần Programme design, delivery and monitoring và Recognition and transfer of credits để phân biệt yêu cầu chương trình với cách sử dụng kết quả đã có khi chuyển lộ trình; đây là tài liệu tham chiếu, không tự áp thành chính sách MS. Tìm tài liệu tại [cổng European Education Area](https://education.ec.europa.eu/).
