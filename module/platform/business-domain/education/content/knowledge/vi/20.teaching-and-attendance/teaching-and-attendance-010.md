# Nghiệm thu sinh viên đổi lớp giữa hai buổi điểm danh

> **Trọng tâm bài học:** Chứng minh một lần đổi lớp giữ nhất quán lịch sử tham gia, quyền điểm danh, suất học và kết quả chuyên cần của cùng lần đăng ký. **Nguyên tắc cốt lõi:** Xét tư cách thành viên theo thời điểm buổi học và tính theo nghĩa vụ đã đối chiếu, không dùng danh sách hiện tại để viết lại quá khứ.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, buổi học và lần thi trong hồ sơ đổi lớp.
- Xác định danh sách được điểm danh trước/sau mốc hiệu lực và quyền nhập muộn đối với buổi lịch sử.
- Tính chuyên cần theo nghĩa vụ không trùng, có phân biệt kết quả đã xác nhận và nghĩa vụ đang chờ.
- Kiểm chứng chuyển lớp theo chương trình của khóa, cơ sở, phiên bản chính sách, tiên quyết, lịch và sức chứa.
- Lập kết luận nghiệm thu có bằng chứng cho ca chuẩn, tranh suất cuối và dữ liệu ngoại tuyến mà không tự sửa hồ sơ thi.

## 1. Kết quả cần chứng minh

Một sinh viên đổi từ lớp học phần A sang lớp học phần B sau buổi điểm danh thứ nhất nhưng trước buổi thứ hai. Màn hình chuyển lớp báo thành công chưa đủ để nghiệm thu. Cần chứng minh hệ thống đã phân chia đúng trách nhiệm chuyên cần trước và sau mốc chuyển, không làm mất dấu lần đăng ký, không tạo hai suất học đồng thời và không làm sai kết quả xét điều kiện dự thi.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, bài này nối ba nghiệp vụ: đăng ký lớp học phần, tổ chức giảng dạy và ghi nhận chuyên cần. Không xây dựng lại kỹ thuật kiểm thử hay kiến thức BA nền tảng. Đối tượng nghiệm thu là kết quả học vụ có thể đối chiếu được qua hồ sơ sinh viên, danh sách lớp, sổ điểm danh, chỉ số chuyên cần và nhật ký xử lý.

Một kết quả đạt phải trả lời được:

- Sinh viên thuộc lớp nào tại thời điểm mỗi buổi học?
- Ai được phép điểm danh sinh viên ở buổi đó?
- Dữ liệu điểm danh đã có được giữ, sửa, thay thế hay loại khỏi phép tính theo căn cứ nào?
- Hai buổi ở hai lớp có thực sự là cùng một nghĩa vụ học tập không?
- Chỉ số chuyên cần và quyền dự thi thay đổi thế nào?
- Nếu dữ liệu đến muộn hoặc quyết định chuyển lớp bị điều chỉnh, có truy ra được lịch sử không?

**Nguyên tắc trung tâm:** đổi lớp tác động lên quan hệ tham gia lớp theo thời gian; không tự động viết lại lịch sử sinh viên đã học ở đâu.

## 2. Phân biệt đúng các đối tượng

| Đối tượng | Ý nghĩa trong bài | Điều không được đánh đồng |
|---|---|---|
| Học phần | Đơn vị kiến thức của chương trình, ví dụ ED201 | Không phải một danh sách sinh viên hay một lịch học cụ thể |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần trong kỳ, có giảng viên, lịch và sức chứa | Hai lớp cùng học phần có thể khác tiến độ, hình thức và cấu trúc buổi |
| Kỳ học | Khoảng tổ chức học vụ chứa các lớp đang xét | Đổi lớp trong kỳ không đồng nghĩa chuyển kết quả sang kỳ khác |
| Lần đăng ký học phần | Hồ sơ một lần sinh viên đăng ký học phần trong kỳ, gắn loại học mới/học lại và kết quả xử lý | Chuyển A sang B trong ví dụ không tạo lần học lại mới |
| Khoảng tham gia lớp | Giai đoạn hiệu lực của sinh viên trong từng lớp học phần | Một sinh viên có lịch sử ở A và B nhưng không được có hai khoảng hiệu lực chồng nhau cho cùng lần đăng ký trong chính sách ví dụ |
| Buổi học | Một hoạt động giảng dạy có thời điểm, thời lượng, nội dung hoặc nghĩa vụ học tập | Không thể ghép hai buổi chỉ vì cùng mang nhãn “buổi 2” |
| Bản ghi điểm danh | Quan sát về trạng thái tham dự của sinh viên tại một buổi | Không phải bằng chứng duy nhất về quyền thuộc lớp |
| Lần thi | Một lần tham gia đánh giá thi, có điều kiện và kết quả riêng | Đổi lớp hoặc sửa điểm danh không tự tạo, xóa hay đánh số lại lần thi |

Danh sách hiện tại của lớp B không phải là danh sách đúng cho mọi buổi quá khứ của B. Ngược lại, việc sinh viên không còn trong danh sách hiện tại của A không phải lý do xóa điểm danh đã phát sinh hợp lệ ở A.

Một lần đăng ký cần truy được cả hai khoảng tham gia lớp. Hệ thống có thể hiện thực chúng bằng quan hệ con, sự kiện hay hồ sơ chuyển lớp; cách lưu không quan trọng bằng việc bảo toàn các phân biệt nghiệp vụ trên.

## 3. Bộ chính sách và dữ liệu dùng để nghiệm thu

### 3.1. Khung áp dụng, không phải quy định chung

Toàn bộ số liệu và quy tắc dưới đây thuộc **cơ sở đào tạo giả định Học viện Minh An**, chương trình **CNTT khóa K2026, phiên bản CT-CNTT-2026.1**, kỳ **2026-HK1**. Bộ chính sách học vụ áp dụng là **HVMA-HV-2026.1**, có hiệu lực từ đầu kỳ và không có sửa đổi hồi tố trong ca chuẩn.

Đây là dữ liệu học tập, không đại diện cho quy chế của bất kỳ trường thật nào. Khi dùng để nghiệm thu tại một cơ sở thật, phải thay bằng quyết định, phiên bản chính sách, thẩm quyền và thời điểm hiệu lực đã được phê duyệt.

Chính sách HVMA-HV-2026.1 quy định cho phạm vi ví dụ:

1. Cho phép đổi giữa các lớp của cùng học phần, cùng kỳ, cùng phương thức đào tạo và cùng cấu trúc nghĩa vụ học tập.
2. Phải kiểm tra điều kiện theo chương trình áp dụng cho khóa của sinh viên, chứ không lấy chương trình mới nhất của trường. Điều kiện tiên quyết đã được xác nhận trước đó vẫn cần đối chiếu khi thực hiện chuyển; chứng cứ công nhận tín chỉ hợp lệ cũng có thể là căn cứ nếu chương trình cho phép.
3. Chuyển lớp chỉ có hiệu lực khi lớp đích còn chỗ, không trùng lịch học bắt buộc khác và quyết định đã được người có thẩm quyền duyệt.
4. Ca chuẩn không cho mốc hiệu lực nằm giữa một buổi học. Khoảng tham gia dùng dạng **[từ thời điểm, đến trước thời điểm)**.
5. Một quyết định chuyển giữ nguyên lần đăng ký học phần, không tự phát sinh học lại hay lần thi mới.
6. Buổi học trước mốc chuyển thuộc lớp nguồn; buổi bắt đầu từ mốc chuyển thuộc lớp đích. Nếu lớp đích đã học một nghĩa vụ mà sinh viên đã hoàn thành ở lớp nguồn, chỉ tính một lần sau khi có đối chiếu tương đương.
7. Người phụ trách học vụ được phê duyệt bảng đối chiếu nghĩa vụ giữa hai lớp. Giảng viên không tự cộng hai buổi cùng nội dung thành hai lần hoàn thành.
8. Bản ghi vắng đã có ở lớp nguồn không được xóa để làm đẹp tỷ lệ. Việc học bù chỉ thay đổi cách tính nếu có quyết định học bù được phê duyệt và có liên kết tới nghĩa vụ gốc.
9. Dữ liệu đến muộn được xét theo thời điểm buổi học và khoảng tham gia hợp lệ; không xét chỉ theo lớp hiện tại lúc đồng bộ.
10. Sửa dữ liệu đã khóa cần hồ sơ điều chỉnh, lý do, người duyệt và phiên bản kết quả mới. Không ghi đè âm thầm số liệu đã công bố.

Cần chốt cả giờ địa phương của cơ sở và độ chính xác của mốc thời gian. Bộ dữ liệu dưới đây dùng giờ Việt Nam, UTC+07:00. Không dùng ngày không kèm giờ để xử lý ca biên.

### 3.2. Dữ liệu gốc

| Dữ kiện | Giá trị |
|---|---|
| Sinh viên | SV02601, thuộc khóa K2026 |
| Học phần | ED201, Phân tích dữ liệu giáo dục |
| Điều kiện tiên quyết | ED101 đã đạt, được đối chiếu theo CT-CNTT-2026.1 |
| Lần đăng ký | DK-02601-ED201-01, loại học mới, trạng thái đang học |
| Lớp nguồn | ED201-A |
| Lớp đích | ED201-B, sức chứa 40, hiện có 39 sinh viên |
| Nghĩa vụ của học phần | 10 đơn vị chuyên cần, mỗi đơn vị tương ứng một buổi bắt buộc trong ca chuẩn |
| Hạn đổi lớp | Chưa kết thúc tại thời điểm xử lý |
| Xung đột lịch | Không có với các đăng ký đang hiệu lực của SV02601 |
| Quyết định chuyển | CL-02601-01, duyệt lúc 10:00 ngày 14/09/2026 |
| Mốc hiệu lực | 00:00 ngày 15/09/2026 |

Lớp A và B có cùng 10 nghĩa vụ học tập, được mã hóa NV01 đến NV10. Bảng đối chiếu đã được duyệt: A-NV01 tương đương B-NV01, và tương tự đến NV10. Nhãn NV không được suy đoán từ thứ tự hiển thị; đây là kết quả đối chiếu trong bộ dữ liệu.

Bốn buổi cần quan sát trực tiếp:

| Buổi | Lớp | Thời gian | Nghĩa vụ | Điểm danh của SV02601 trước xử lý chuyển |
|---|---|---|---|---|
| A01 | A | 08:00–10:00, 07/09/2026 | NV01 | Có mặt, đã xác nhận |
| B01 | B | 08:00–10:00, 08/09/2026 | NV01 | Không có, vì chưa thuộc lớp B |
| A02 | A | 08:00–10:00, 21/09/2026 | NV02 | Chưa diễn ra |
| B02 | B | 08:00–10:00, 22/09/2026 | NV02 | Chưa diễn ra |

Sau mốc chuyển, tám nghĩa vụ NV03 đến NV10 tiếp tục ở B và không bị đổi nội dung. Tại cuối ca chuẩn, sinh viên có mặt đủ ở B02 và tám buổi còn lại. Không có buổi hủy, học bù, miễn chuyên cần hay quyết định công nhận bổ sung.

### 3.3. Công thức và cách hiển thị đã chốt

Trong riêng chính sách ví dụ:

- Một nghĩa vụ hợp lệ chỉ đóng góp tối đa một đơn vị hoàn thành.
- Có mặt đóng góp 1; vắng đóng góp 0; chưa nhập hoặc đang tranh chấp chưa được tự coi là có mặt hay vắng.
- Mẫu số là số nghĩa vụ bắt buộc đã đến hạn trong phạm vi lần đăng ký. Không phải tổng số dòng điểm danh ở cả hai lớp.
- Nếu có nghĩa vụ đến hạn chưa xác nhận, hiển thị tỷ lệ tạm tính kèm số nghĩa vụ đang chờ; chưa kết luận đủ điều kiện dự thi chỉ từ tỷ lệ đó.
- Cuối học phần, khi cả 10 nghĩa vụ đã xác nhận, yêu cầu chuyên cần là hoàn thành ít nhất 8/10. Đủ chuyên cần chỉ là một điều kiện dự thi, không thay cho các điều kiện khác.
- Không có quy tắc cộng ưu tiên cho người đổi lớp, không nhân đôi mẫu số và không tự miễn một buổi chỉ vì khó ghép lịch.

Ngay sau chuyển, khi mới NV01 đến hạn, kết quả của SV02601 là **1/1, đã xác nhận**. Cuối ca chuẩn là **10/10**: một đơn vị từ A01 và chín đơn vị từ B02 đến B10.

Cần phân biệt tỷ lệ tiến độ này với tỷ lệ trên toàn bộ kế hoạch. “1/1 nghĩa vụ đã đến hạn” không có nghĩa là đã hoàn thành toàn bộ học phần.

## 4. Diễn tiến chuẩn và các bất biến phải giữ

### 4.1. Trạng thái trước, trong và sau chuyển

Trước khi quyết định có hiệu lực:

- DK-02601-ED201-01 gắn khoảng tham gia A; B chưa có khoảng tham gia của sinh viên.
- A01 có bản ghi có mặt hợp lệ.
- B01 không có bản ghi của sinh viên và không được sinh dòng vắng từ việc đọc danh sách B hiện tại.
- Lớp B còn một chỗ, chưa bị giữ bởi một giao dịch khác theo cơ chế giữ chỗ của cơ sở.

Khi chuyển có hiệu lực:

- Khoảng ở A kết thúc tại 00:00 ngày 15/09; khoảng ở B bắt đầu đúng mốc đó.
- Cả thay đổi danh sách và thay đổi suất học đều gắn cùng quyết định CL-02601-01.
- Chỉ số chuyên cần vẫn giữ NV01 từ A01. Không sao chép A01 thành một dòng “có mặt ở B01”.
- Sổ lớp A vẫn thể hiện A01 là dữ liệu lịch sử hợp lệ; sổ B có thể hiển thị kết quả được kế thừa ở cấp nghĩa vụ với nguồn A01, không giả thành quan sát của giảng viên B.

Sau chuyển:

- Sinh viên không thuộc danh sách cần điểm danh của A02.
- Sinh viên thuộc danh sách cần điểm danh của B02.
- A02 không được tạo vắng cho sinh viên chỉ vì tên còn trong bộ nhớ tạm của giảng viên A.
- B02 được tính cho DK-02601-ED201-01 khi có bản ghi được xác nhận.

Việc phê duyệt ngày 14/09 và mốc hiệu lực ngày 15/09 là hai thông tin khác nhau. Nếu danh sách có hiển thị người sắp chuyển, phải gắn nhãn chờ hiệu lực; không làm thay đổi quyền điểm danh trước mốc.

### Luồng quyết định cần quan sát

```mermaid
flowchart TD
    A["Nhận yêu cầu đổi lớp của cùng lần đăng ký"] --> B["Đối chiếu cơ sở, khóa, kỳ và phiên bản chính sách"]
    B --> C{"Đủ tiên quyết, đúng phạm vi và không trùng lịch?"}
    C -->|Không| D["Từ chối có lý do; giữ A và điểm danh cũ"]
    C -->|Có| E{"Cấp được suất B và đủ căn cứ phê duyệt?"}
    E -->|Không| F["Giữ A; ghi chờ hoặc từ chối theo chính sách"]
    E -->|Có| G["Ghi quyết định chờ hiệu lực; bảo đảm suất theo cơ chế đã duyệt"]
    G --> H["Đến mốc: chốt A và mở B cùng một kết quả chuyển"]
    H --> I["Lấy danh sách theo thời điểm từng buổi; giữ nguồn A01"]
    I --> J["Đối chiếu nghĩa vụ và tiếp nhận điểm danh hợp lệ"]
    J --> K["Tính chuyên cần có phiên bản; lập bằng chứng nghiệm thu"]
```

Luồng này thể hiện kết quả nghiệp vụ phải quan sát, không quy định kiến trúc lưu trữ. Nếu có giữ chỗ từ lúc duyệt, hồ sơ phải chỉ rõ hạn giữ và cách thu hồi; một quyết định chờ hiệu lực không đồng nghĩa sinh viên đã được điểm danh ở B.

### 4.2. Các bất biến nghiệm thu

| Bất biến | Bằng chứng cần đối chiếu |
|---|---|
| Giữ đúng một lần đăng ký | Mã DK trước và sau không đổi, không xuất hiện lần học lại phát sinh từ chuyển lớp |
| Không chồng khoảng tham gia | A kết thúc đúng lúc B bắt đầu; không có khoảng trống ngoài quyết định được duyệt |
| Không mất lịch sử | A01, thời điểm xác nhận và giảng viên xác nhận vẫn truy được |
| Không dựng lịch sử giả | Không có dòng có mặt ở B01 do sao chép, không có dòng vắng B01 do danh sách hiện tại |
| Không cộng trùng nghĩa vụ | NV01 chỉ góp một đơn vị vào tử số và một đơn vị vào mẫu số |
| Suất học nhất quán | B từ 39 lên 40 sau chuyển thành công; A giải phóng đúng một suất; không vượt sức chứa |
| Chuyển thất bại không gây dở dang | Nếu kiểm tra điều kiện thất bại, sinh viên vẫn ở A và điểm danh không đổi |
| Kết quả có căn cứ | Chỉ số chuyên cần ghi được phiên bản chính sách và nguồn từng nghĩa vụ |
| Không tự thay hồ sơ thi | Không tạo lần thi mới hay xóa quyền dự thi đã có mà không qua quy trình tương ứng |

“Nghiệm thu đạt” không chỉ là dữ liệu từng màn hình trông hợp lý. Những bất biến này phải đúng khi các màn hình được đọc cùng một mốc dữ liệu và cùng phạm vi tính.

## 5. Ma trận kiểm chứng ca đổi lớp

Các ca dưới đây dùng dữ liệu nền ở mục 3, trừ phần được nêu là biến thể. **Mỗi biến thể độc lập**, phải đưa dữ liệu về trạng thái ban đầu trước khi chạy; không cộng dồn việc vắng, chuyển lại hay tranh suất từ ca trước.

### 5.1. Ca chuẩn và ranh giới thời gian

| Mã | Thao tác hoặc biến thể | Kết quả chấp nhận |
|---|---|---|
| NT01 | Chuyển A sang B theo CL-02601-01, sau đó xác nhận có mặt ở B02 | A01 còn nguyên; B01 không sinh vắng; A02 không có nghĩa vụ điểm danh; B02 hợp lệ; sau B02 là 2/2 nghĩa vụ đã đến hạn |
| NT02 | Xem danh sách của buổi A01 và B01 sau ngày chuyển | A01 vẫn có sinh viên theo lịch sử; B01 không coi sinh viên là thành viên của buổi |
| NT03 | Duyệt chuyển trước mốc hiệu lực rồi mở danh sách trước và sau mốc | Trước mốc vẫn thuộc A; từ mốc thuộc B; nhãn chờ không làm chuyển sớm |
| NT04 | Đề nghị mốc hiệu lực đúng 09:00 trong buổi học 08:00–10:00 | Từ chối theo HVMA-HV-2026.1; không tự chia đôi buổi và không cập nhật một phần |
| NT05 | Gửi lại cùng yêu cầu chuyển đã thành công | Trả về cùng kết quả hoặc nhận diện đã xử lý; không trừ thêm suất, không tạo khoảng tham gia hoặc bản ghi kế thừa mới |

Phải kiểm tra danh sách dùng cho **buổi cụ thể**, không chỉ danh sách lớp hôm nay. Nếu danh sách xem lại A01 bị lấy theo quan hệ hiện tại, NT02 sẽ phát hiện mất dấu sinh viên dù điểm danh thô vẫn còn trong hệ thống.

### 5.2. Bảo toàn sự thật điểm danh

| Mã | Thao tác hoặc biến thể | Kết quả chấp nhận |
|---|---|---|
| NT06 | A01 là vắng thay vì có mặt; chuyển lớp rồi học đủ chín nghĩa vụ ở B | Vắng A01 vẫn có căn cứ; cuối kỳ 9/10, không phải 10/10; không bị xóa do rời A |
| NT07 | A01 chưa được nhập; B02 đã có mặt | Hiển thị NV01 chờ xác nhận và NV02 đã hoàn thành; không tự coi NV01 là vắng, không công bố tỷ lệ đầy đủ 2/2 |
| NT08 | Giảng viên A nhập A01 muộn, sau mốc chuyển, có xác thực hợp lệ | Tiếp nhận theo quyền đối với buổi A01 và khoảng tham gia khi buổi diễn ra; nguồn vẫn là A01 |
| NT09 | Thiết bị ngoại tuyến của A gửi dòng vắng cho A02 sau chuyển | Không đưa vào phép tính như một vắng hợp lệ; phản hồi rõ sinh viên không thuộc đối tượng của buổi, giữ dấu lần gửi để xử lý chứ không báo thành công giả |
| NT10 | Giảng viên B cố nhập có mặt cho B01 vì thấy tên trong lớp hiện tại | Không tạo điểm danh thông thường cho người chưa thuộc lớp tại B01; nếu có nhu cầu học bù phải dùng quy trình riêng, không sửa lịch sử thành viên |
| NT11 | Gửi lại bản ghi B02 cùng định danh nghiệp vụ | Chỉ một kết quả có hiệu lực; nếu nội dung khác nhau, xử lý thành xung đột/chỉnh sửa có kiểm soát, không cộng hai đơn vị |

Điểm cần thẩm định ở NT08 là **quyền đối với lịch sử buổi học**, không phải quyền tự sửa mọi dữ liệu của sinh viên đã rời lớp. Giảng viên A có thể được xác nhận A01 theo chính sách nhưng không được sửa điểm danh ở B02.

Ở NT09, “không tính” khác “xóa mọi dấu vết”. Cần đủ thông tin để giải thích với giảng viên vì sao thiết bị gửi một dòng mà sổ học vụ không chấp nhận.

### 5.3. Điều kiện chuyển và thay đổi tiến độ

| Mã | Thao tác hoặc biến thể | Kết quả chấp nhận |
|---|---|---|
| NT12 | Một sinh viên khác tranh chỗ thứ 40 của B cùng lúc | Chỉ một hồ sơ được xác nhận vào B; hồ sơ còn lại nhận kết quả hết chỗ hoặc vào danh sách chờ theo quy định đã chốt; không vượt 40 |
| NT13 | B hết chỗ, cơ sở có danh sách chờ nhưng chưa cấp suất cho SV02601 | SV02601 vẫn ở A, chưa ghi ngày kết thúc ở A và không được điểm danh ở B như thành viên chính thức |
| NT14 | Lịch B xung đột với lớp bắt buộc khác của sinh viên | Từ chối chuyển với buổi xung đột cụ thể; DK, suất học và A01 không đổi |
| NT15 | Chọn nhầm học phần khác hoặc lớp khác kỳ | Không xử lý như đổi lớp của cùng lần đăng ký; yêu cầu nghiệp vụ đăng ký/hủy thích hợp |
| NT16 | B tiến nhanh hơn: B02 đã diễn ra trước mốc chuyển, trong khi A02 chưa diễn ra | Không bỏ NV02 khỏi mẫu số để tăng tỷ lệ; lập phương án học bù hoặc từ chối chuyển theo quyết định có thẩm quyền |
| NT17 | Chương trình mới của K2027 bỏ điều kiện ED101, nhưng sinh viên thuộc K2026 chưa đáp ứng điều kiện theo CT-CNTT-2026.1 | Không dùng chương trình K2027 để hợp thức hóa chuyển; trả rõ căn cứ K2026 hoặc xét ngoại lệ đúng thẩm quyền |
| NT18 | Có kết quả công nhận tín chỉ ED101 đang ở trạng thái dự thảo | Không coi như tín chỉ đã được công nhận; chuyển chỉ được chấp nhận khi đủ căn cứ theo chính sách hoặc có ngoại lệ được duyệt |

NT12 phải quan sát cả kết quả hai hồ sơ, danh sách lớp và số chỗ. Chỉ thấy một thông báo “hết chỗ” không chứng minh hồ sơ kia đã vào lớp đúng cách. Nếu có giữ chỗ tạm, phải chốt thời hạn giữ, thời điểm chuyển thành suất chính thức và cách thu hồi; không coi một chỗ đã giữ là chỗ trống cho hồ sơ thứ hai.

NT16 không có một kết quả tự động chung cho mọi trường. Với HVMA-HV-2026.1, chuyển chỉ hoàn tất sau khi có phương án xử lý nghĩa vụ còn thiếu được duyệt; nếu chưa có, giữ nguyên A. Nghiệm thu phải kiểm tra việc ngăn chuyển sai và đường xử lý ngoại lệ, không tự chọn “miễn buổi” để làm cho ca qua.

## 6. Đối chiếu hai buổi: theo nghĩa vụ, không theo số thứ tự

### 6.1. Hai lớp cùng tiến độ

Trong ca chuẩn, A01 và B01 cùng đại diện cho NV01. Sinh viên đã hoàn thành ở A nên không phải bị ghi vắng ở B01, cũng không được tính thêm một lần hoàn thành B01.

Bản báo cáo có thể trình bày:

| Nghĩa vụ | Nguồn được dùng | Kết quả | Căn cứ |
|---|---|---|---|
| NV01 | A01 | Hoàn thành | Tham gia A tại thời điểm buổi học; đối chiếu tương đương đã duyệt |
| NV02 | B02 | Hoàn thành | Tham gia B sau mốc chuyển |
| NV03–NV10 | B03–B10 | Theo kết quả thực tế | Các nghĩa vụ còn lại ở B |

Cột nguồn không nên được thay bằng “B01: có mặt” vì cách hiển thị đó gán một sự kiện chưa xảy ra. Nếu màn hình cần gộp, phải thể hiện rõ “được kế thừa từ A01”, không ngụy tạo người xác nhận hoặc thời điểm có mặt ở B.

### 6.2. Lớp đích chậm hoặc nhanh hơn

Nếu B chưa dạy NV01 lúc sinh viên vào lớp, có hai vấn đề khác nhau:

- Sinh viên có phải dự lại NV01 ở B để đáp ứng cách tổ chức dạy học không?
- Nếu có dự, việc đó có tạo thêm tín dụng chuyên cần không?

Trong chính sách ví dụ, nghĩa vụ NV01 chỉ tính tối đa một đơn vị. Bản ghi tham dự bổ sung, nếu được phép ghi nhận, vẫn phải phân biệt với kết quả hoàn thành được dùng trong tổng kết. Không tự cộng 11/10.

Nếu B đã dạy NV02 trước khi sinh viên chuyển trong khi A chưa dạy, NV02 là nghĩa vụ bị hụt do chênh tiến độ, không phải một dòng vắng bình thường ở buổi mà sinh viên chưa thuộc B. Kết quả đúng có thể là chờ phương án học bù. Khi học bù được duyệt, phải biết:

1. Học bù nghĩa vụ nào và tại buổi nào.
2. Ai xác nhận tương đương.
3. Kết quả cũ nào bị thay thế trong phép tính, nếu có.
4. Việc thay thế có giới hạn thời gian, lần thực hiện hay điều kiện nào.
5. Khi hủy kết quả học bù, kết quả hiệu lực trở về trạng thái nào.

Không sử dụng “lấy buổi có mặt tốt nhất trong hai lớp” như một quy tắc ngầm. Cách làm đó có thể xóa vắng thật và làm sai điều kiện dự thi.

### 6.3. Lớp khác cấu trúc

Một lớp có 10 buổi dài, lớp kia có 15 buổi ngắn không thể ghép bằng số thứ tự. Chưa có bảng đối chiếu nghĩa vụ, trọng số hoặc thời lượng được duyệt thì chưa đủ dữ liệu nghiệm thu phép tính chuyên cần.

Cơ sở có thể tính theo tiết, giờ hoặc trọng số thay vì số buổi. Khi đó cần thay đồng thời đơn vị tính, mẫu số, quy tắc vắng một phần và ngưỡng áp dụng; không giữ công thức 8/10 rồi chỉ thay nhãn “buổi” thành “giờ”.

## 7. Sửa sai, chuyển lại và dữ liệu đã công bố

### 7.1. Hủy quyết định trước khi có hiệu lực

Nếu CL-02601-01 bị hủy trước ngày 15/09:

- Hủy lịch chuyển chờ hiệu lực theo thẩm quyền.
- SV02601 tiếp tục thuộc A; chưa tạo khoảng hiệu lực B.
- Thu hồi chỗ đã giữ tại B nếu cơ chế giữ chỗ có áp dụng.
- Không tác động A01 và không sinh chuyên cần kế thừa tại B.

Đây không phải một lần chuyển A sang B rồi B sang A. Nếu hệ thống lưu một sự kiện hủy, lịch sử phải phản ánh quyết định chưa từng có hiệu lực.

### 7.2. Chuyển lại sau khi đã học ở B

Giả sử sinh viên đã học B02 rồi được duyệt trở về A từ một mốc mới. Phải có khoảng tham gia thứ ba, không kéo dài khoảng A ban đầu xuyên qua giai đoạn đã ở B.

Lịch sử đúng là **A → B → A**, cùng một lần đăng ký nếu chính sách vẫn coi đây là đổi lớp. A01 vẫn từ A, B02 vẫn từ B. Khi các nghĩa vụ lặp lại ở A, tiếp tục dùng đối chiếu để tránh tính hai lần.

Đây là biến thể riêng, không cộng vào kết quả 10/10 của ca chuẩn khi chưa có lịch đầy đủ và mốc chuyển mới.

### 7.3. Điều chỉnh mốc hiệu lực hồi tố

Nếu quyết định mới yêu cầu chuyển có hiệu lực trước B01, phải mở hồ sơ điều chỉnh được duyệt, không chỉ sửa ngày trong màn hình sinh viên. Cần đánh giá lại:

- Quyền tham gia của sinh viên ở A01 và B01 theo mốc mới.
- Dữ liệu điểm danh nào cần xác minh thêm, thay vì tự biến “không có dữ liệu” thành “có mặt”.
- Nghĩa vụ nào đổi nguồn tính.
- Danh sách, chỉ số chuyên cần và quyết định dự thi nào đã được công bố theo phiên bản cũ.
- Có xung đột lịch hoặc vi phạm sức chứa lịch sử nào do điều chỉnh này hay không.

Có quyền sửa mốc không đồng nghĩa có bằng chứng về việc tham dự. Đây là hai lớp phê duyệt khác nhau.

### 7.4. Khi đã khóa chuyên cần hoặc đã có lần thi

Nếu phát hiện A01 bị nhập sai sau khi công bố điều kiện dự thi:

1. Tiếp nhận yêu cầu điều chỉnh điểm danh, xác minh chứng cứ và đúng người phê duyệt.
2. Tạo phiên bản kết quả chuyên cần mới, giữ được trước/sau và lý do.
3. Tính lại điều kiện chuyên cần theo phiên bản chính sách áp dụng.
4. Chuyển thay đổi sang bộ phận quản lý thi theo quy trình của cơ sở.
5. Không tự xóa lần thi, điểm thi hoặc kết quả đã công bố.

Yêu cầu sửa điểm danh không phải là hồ sơ phúc khảo điểm thi. Nếu sinh viên đồng thời khiếu nại điểm thi, phải theo hồ sơ phúc khảo tương ứng và liên kết các căn cứ khi cần. Bài này chỉ nghiệm thu rằng chuyển lớp và sửa chuyên cần không gây biến đổi âm thầm lên lần thi hay điểm số.

## 8. Bộ bằng chứng nghiệm thu

Một bộ bằng chứng đủ để người phụ trách học vụ tự đối chiếu nên có các thành phần sau:

| Thành phần | Nội dung tối thiểu |
|---|---|
| Căn cứ học vụ | Cơ sở, kỳ, khóa, phiên bản chương trình, phiên bản chính sách, quy tắc chuyên cần |
| Hồ sơ lần đăng ký | Mã DK, học phần, loại đăng ký học mới/học lại, trạng thái trước và sau |
| Quyết định chuyển | Lớp nguồn/đích, thời điểm đề nghị, phê duyệt, hiệu lực, người có thẩm quyền, lý do |
| Lịch sử tham gia | Các khoảng A/B, trạng thái chờ hiệu lực hoặc đã hủy nếu có |
| Lịch và đối chiếu | Buổi, thời gian, nghĩa vụ, bảng tương đương được duyệt |
| Dữ liệu điểm danh | Trạng thái, người xác nhận, thời điểm ghi nhận, nguồn trực tuyến/ngoại tuyến, lịch sử sửa |
| Kết quả tính | Tử số, mẫu số, nghĩa vụ chờ, nguồn cho từng đơn vị, thời điểm tính và phiên bản |
| Suất và danh sách | Sĩ số trước/sau, kết quả tranh suất, danh sách theo buổi và danh sách hiện tại |
| Tác động tiếp nối | Trạng thái điều kiện dự thi, hồ sơ chuyển xử lý nếu kết quả đã công bố |
| Kết luận | Ca đạt/không đạt, sai lệch cụ thể, người xác nhận và phạm vi chưa được kiểm chứng |

Trong báo cáo tổng hợp, dùng mã sinh viên hoặc dữ liệu đã che thông tin không cần thiết. Giảng viên A chỉ cần các buổi mình phụ trách; không vì kiểm tra chuyển lớp mà mở toàn bộ hồ sơ tài chính, sức khỏe hoặc điểm của sinh viên.

Nếu một màn hình hoặc báo cáo cập nhật chậm, phải ghi rõ mốc dữ liệu và trạng thái đang đồng bộ. Không nghiệm thu khi ba màn hình dùng ba phiên bản dữ liệu khác nhau nhưng đều được trình bày như kết quả cuối cùng.

### Dấu hiệu không được chấp nhận

- Thay mã lớp A bằng B trên mọi bản ghi điểm danh cũ.
- Xóa sinh viên khỏi lịch sử A01 vì đã rời lớp.
- Tự tạo vắng B01 dựa trên danh sách B sau chuyển.
- Cho hai sinh viên cùng lấy suất cuối hoặc để sinh viên không còn lớp nào khi chuyển thất bại.
- Tỷ lệ trở thành 2/3 sau B02 vì cộng cả B01 vào mẫu số.
- Tỷ lệ vượt 100% vì cả A01 và B01 được tính là hai lần hoàn thành NV01.
- Nhập muộn A01 bị từ chối chỉ vì sinh viên hiện không ở A, dù quyền với buổi lịch sử vẫn hợp lệ.
- Dòng ngoại tuyến A02 làm phát sinh vắng sau khi quan hệ với A đã kết thúc.
- Quyền dự thi thay đổi mà không chỉ ra được phiên bản kết quả chuyên cần và người xử lý.
- Dùng chương trình hoặc chính sách “mới nhất” thay cho phiên bản áp dụng mà không có căn cứ chuyển tiếp.

## Sản phẩm mẫu: Biên bản nghiệm thu ca chuẩn

Mẫu dưới đây dùng trọn bộ dữ liệu ở mục 3, không thêm ngoại lệ vào ca chuẩn. Đầu vào là SV02601, DK-02601-ED201-01, CT-CNTT-2026.1, HVMA-HV-2026.1, quyết định CL-02601-01 và bảng đối chiếu NV01–NV10 đã duyệt. B còn 1/40 suất, ED101 đã đạt và lịch không xung đột. Người nghiệm thu đối chiếu cả sổ A, sổ B, hồ sơ đăng ký và kết quả tính tại cùng mốc dữ liệu.

### Sản phẩm đầu ra đầu-cuối

**Biên bản mẫu BB-CL-02601-01** có phạm vi đổi lớp và chuyên cần, không xác nhận toàn bộ điều kiện dự thi. Các dòng cuối kỳ chỉ được ký khi đã có đủ bản ghi của các buổi tương ứng.

| Mốc kiểm chứng | Kết quả phải ghi vào biên bản | Bằng chứng đối chiếu |
|---|---|---|
| Trước duyệt 14/09/2026 | DK đang học tại A; A01 có mặt; không có điểm danh SV02601 tại B01; B 39/40 | Hồ sơ DK, danh sách lịch sử A01/B01, sổ A01 và sổ suất B |
| Duyệt 10:00 ngày 14/09 | CL-02601-01 được duyệt, chờ hiệu lực 00:00 ngày 15/09; sinh viên chưa thuộc B | Quyết định có người duyệt, mốc hiệu lực, trạng thái chờ và căn cứ bảo đảm suất |
| Đến 00:00 ngày 15/09 | Khoảng A có cận kết thúc tại mốc nhưng không bao gồm mốc; khoảng B bắt đầu từ mốc; DK không đổi; B 40/40, A giải phóng 1 suất | Hai khoảng tham gia theo quy ước nửa kín; kết quả chuyển và sổ suất cùng quyết định |
| Ngay sau hiệu lực | NV01 hoàn thành từ A01; 1/1 nghĩa vụ đến hạn đã xác nhận; không tạo dòng có mặt/vắng B01 | Kết quả tính gắn nguồn A01, bảng đối chiếu và phiên bản chính sách |
| Sau B02 ngày 22/09 | SV02601 không thuộc đối tượng A02; thuộc đối tượng B02 và có mặt; NV02 hoàn thành từ B02; 2/2 | Danh sách theo buổi A02/B02, sổ B02, danh mục nguồn NV01/NV02 |
| Cuối học phần, đủ 10 kết quả | NV01 từ A01 và NV02–NV10 từ B02–B10: 10/10; đạt riêng ngưỡng chuyên cần 8/10 | Mười nghĩa vụ, nguồn từng nghĩa vụ, không trùng và không còn chờ xác nhận |
| Chốt phạm vi | Đạt ca chuẩn nếu tất cả dòng trên khớp; hồ sơ lần thi và điểm không tự thay đổi; các ca NT04–NT18 có kết luận riêng | Biên bản ghi người xác nhận, mốc dữ liệu, sai lệch và phạm vi chưa kiểm chứng |

Kết luận mẫu: **Đạt phạm vi ca chuẩn đổi lớp và bảo toàn chuyên cần** khi chứng cứ trên đầy đủ. Không ghi “được dự thi” chỉ dựa vào 10/10; không suy kết quả ca chuẩn thành bằng chứng đã kiểm chứng đồng thời tranh suất, hồi tố hoặc học bù.

### Ba quyết định thiết kế nghiệp vụ

1. **Giữ mã DK, tách khoảng tham gia:** Một lần học không bị biến thành học lại chỉ vì đổi nơi tổ chức lớp. Nhờ đó, khi lần lượt mở A01 và B02, có thể giải thích đúng tư cách tham gia mà không cần tạo hai hồ sơ kết quả.
2. **Kết chuyển nghĩa vụ, không sao chép quan sát:** NV01 dùng nguồn A01 nên giữ được người xác nhận và thời điểm tham dự thật. Việc hiển thị kế thừa ở B không tạo bằng chứng giả rằng sinh viên đã có mặt ở B01.
3. **Chốt suất cùng kết quả chuyển có hiệu lực:** Một hồ sơ không được vừa mất A vừa chưa có B khi yêu cầu thất bại. Quyết định chờ hiệu lực phải gắn căn cứ bảo đảm suất; nếu cơ chế giữ chỗ không còn hợp lệ, cần xử lý lại điều kiện thay vì cho chuyển vượt 40.

### Nhánh ngoại lệ của mẫu

Biến thể độc lập: trước lúc cấp suất cho CL-02601-01, một hồ sơ khác đã nhận suất cuối, B đủ 40. Giả định danh sách chờ được phép nhưng chưa cấp suất cho SV02601. Kết quả biên bản là **chưa hoàn tất chuyển, giữ A**, không tạo khoảng B, không giải phóng suất A và không tạo vắng/có mặt B01. A01 vẫn có hiệu lực. Nếu sau đó cấp được suất, phải kiểm tra lại lịch, hạn chuyển, căn cứ học vụ và mốc hiệu lực được duyệt; không dùng ngày hiệu lực cũ một cách tự động. Nhánh này không cộng vào kết quả 10/10 của ca chuẩn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy danh sách B hiện tại để tạo vắng tại B01 | Không xét lịch sử tham gia; sinh viên bị ghi vắng ở lớp chưa thuộc, sai cả căn cứ chuyên cần | Sai: thuộc B hôm nay nên vắng B01. Đúng: tra khoảng tham gia tại B01, không tạo điểm danh thông thường cho SV02601 |
| Đổi mã lớp trên A01 thành B01 khi chuyển | Nhầm kết chuyển nghĩa vụ với chuyển bản ghi; mất nguồn thật và có thể giả chữ ký giảng viên B | Giữ A01 và người xác nhận; liên kết NV01 với nguồn A01 trong kết quả tổng hợp của DK |
| Dùng tổng số dòng hai lớp làm mẫu số hoặc cộng cả A01/B01 | Không có đối chiếu nghĩa vụ; kết quả có thể thành 2/3 hoặc vượt 100% | Lập tập nghĩa vụ NV01–NV10 đã duyệt, mỗi nghĩa vụ tính tối đa một đơn vị; sau B02 ca chuẩn phải là 2/2 |
| Đóng A ngay khi đưa hồ sơ vào danh sách chờ B | Nhầm chờ suất với cấp suất; sinh viên mất lớp và không có nơi được điểm danh | Giữ A đến khi đủ căn cứ chuyển; chỉ chốt khoảng A/B và suất theo quyết định có hiệu lực, như nhánh NT13 |
| Từ chối A01 nhập muộn chỉ vì hiện ở B, nhưng lại nhận vắng A02 từ bộ nhớ ngoại tuyến | Xét lớp hiện tại hoặc thời điểm gửi thay cho buổi học; vừa bỏ chứng cứ hợp lệ vừa nhận dữ liệu sai đối tượng | Kiểm tra riêng quyền với A01 và khoảng tham gia tại từng buổi; nhận A01 hợp lệ, không tính dòng A02 và giữ lý do phản hồi |
| Lấy chính sách mới nhất để miễn ED101 hoặc tạo lần học lại mới khi đổi lớp | Không gắn căn cứ với khóa và loại nghiệp vụ; hợp thức hóa sai tiên quyết hoặc tách sai lịch sử học | Đối chiếu CT-CNTT-2026.1, HVMA-HV-2026.1 và chứng cứ công nhận đã duyệt; giữ mã DK, không tự tạo lần học lại |
| Sau sửa chuyên cần, tự xóa lần thi hoặc coi yêu cầu đó là phúc khảo điểm thi | Trộn thẩm quyền giữa điểm danh, điều kiện dự thi và điểm thi; mất kết quả đã công bố | Lưu phiên bản điều chỉnh, chuyển hồ sơ tới bộ phận thi; hồ sơ phúc khảo điểm thi phải tách riêng, không sửa điểm/lần thi trong nghiệp vụ đổi lớp |

## Bài thực hành

### Đề bài

Dùng nguyên dữ liệu và chính sách ở mục 3, thực hiện bốn ca độc lập, tăng dần từ tính cơ bản tới nghiệm thu tổng hợp. Đưa dữ liệu về nền ban đầu trước mỗi ca:

**Bài 1 — Ca A.** A01 đã có mặt. Chuyển có hiệu lực ngày 15/09; sinh viên có mặt ở B02. Hãy xác định danh sách cần điểm danh của A02/B02, kết quả NV01/NV02 và tỷ lệ sau B02.

**Bài 2 — Ca B.** Thay duy nhất A01 thành vắng. Sau chuyển, sinh viên hoàn thành đủ B02 đến B10. Hãy tính kết quả cuối kỳ, xác định điều kiện chuyên cần và nêu điều chưa thể kết luận về quyền dự thi.

**Bài 3 — Ca C.** A01 chưa nhập khi chuyển. Sau B02, giảng viên A gửi xác nhận có mặt A01 từ thiết bị ngoại tuyến; đồng thời thiết bị đó gửi một dòng vắng A02. Hãy phân loại hai dòng, nêu kết quả trước/sau xác nhận và bằng chứng cần giữ.

**Bài 4 — Ca D.** B còn đúng một suất. Hai hồ sơ SV02601 và SV02602 cùng xin chuyển từ A sang B, cả hai đủ tiên quyết và không trùng lịch; cả hai đều đang thuộc A. Giả định SV02602 được cấp suất cuối, SV02601 vào danh sách chờ, chưa được cấp suất. Với SV02601, A01 có mặt như dữ liệu nền. Hãy lập bảng kết quả của hai hồ sơ, sĩ số B, tư cách tham gia sau xử lý, ảnh hưởng đến A01 của SV02601 và ít nhất bốn bằng chứng cần đối chiếu. Nêu cách xử lý nếu gửi lại yêu cầu thành công của SV02602; không tự giả định SV02601 đã chuyển vì có tên trong danh sách chờ.

Không giả định có miễn chuyên cần hoặc học bù. Không tạo lần đăng ký mới, lần thi mới hay sửa ngưỡng theo suy đoán.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1 — Ca A**

- A02 không có SV02601 trong danh sách phải điểm danh; B02 có.
- NV01 hoàn thành từ A01; NV02 hoàn thành từ B02.
- Sau B02: 2/2 nghĩa vụ đã đến hạn, đã xác nhận.
- B01 không phát sinh dòng vắng và không đóng góp thêm một nghĩa vụ trùng NV01.

Các kết quả này xuất phát từ quyền tham gia theo thời điểm buổi học: A02 diễn ra sau khi đã rời A, còn B02 diễn ra khi đã thuộc B. Bảng đối chiếu cho phép dùng A01 cho NV01 nên không cần tạo quan sát thay thế ở B01.

**Bài 2 — Ca B**

- NV01 chưa hoàn thành vì vắng A01; chín nghĩa vụ còn lại hoàn thành.
- Cuối kỳ: 9/10, đáp ứng ngưỡng chuyên cần 8/10 của HVMA-HV-2026.1.
- Chưa thể kết luận được dự thi nếu chưa kiểm tra các điều kiện khác. Chưa có dữ kiện để tạo hay xác nhận một lần thi.

**Bài 3 — Ca C**

- Trước khi A01 được xác nhận, NV01 là chờ, NV02 đã hoàn thành; phải hiển thị rõ một nghĩa vụ đến hạn chưa xác nhận.
- Dòng A01 được xét theo quyền của giảng viên đối với buổi lịch sử và được chấp nhận khi chứng cứ hợp lệ. Sau xác nhận: 2/2.
- Dòng vắng A02 không có hiệu lực chuyên cần vì sinh viên đã rời A trước buổi đó.
- Giữ mã buổi, mã lần đăng ký, mốc chuyển, thời điểm buổi, thời điểm gửi, người gửi, kết quả tiếp nhận và lý do từ chối dòng A02. Gửi lại không được tạo thêm kết quả.

**Bài 4 — Ca D**

| Hồ sơ | Kết quả xử lý | Tư cách tham gia tại mốc chuyển được duyệt |
|---|---|---|
| SV02602 | Cấp suất, hoàn tất chuyển theo quyết định | Kết thúc A và bắt đầu B đúng mốc, không chồng khoảng |
| SV02601 | Chờ, chưa được cấp suất | Tiếp tục A, chưa bắt đầu B và chưa giải phóng suất A |

- B từ 39 lên 40, không lên 41; A chỉ giải phóng một suất khi việc chuyển của SV02602 có hiệu lực. Cần phân biệt mốc cấp/giữ suất với mốc đổi tư cách thành viên.
- A01 có mặt của SV02601 vẫn giữ nguyên nguồn và hiệu lực; chờ suất không sửa sự kiện đã tham dự. SV02601 không được dùng danh sách chờ để được điểm danh như thành viên B.
- Đối chiếu kết quả cả hai yêu cầu; sổ suất B; danh sách chờ và thứ tự/căn cứ cấp suất; khoảng tham gia A/B; mã DK và A01 của SV02601. Phải đọc ở cùng mốc dữ liệu để không nhầm cập nhật trễ với hoàn tất chuyển.
- Gửi lại yêu cầu thành công của SV02602 được nhận diện đã xử lý, không tăng B lên 41, không trừ thêm A và không sinh khoảng B thứ hai. Vì một yêu cầu chỉ có một kết quả có hiệu lực, cần quan sát cả dữ liệu chứ không chỉ thông báo trả về.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao mã lần đăng ký không đổi trong ca chuẩn dù mã lớp thay đổi, và khi nào không được coi là cùng ca đổi lớp này?
2. Vì sao phải lưu riêng thời điểm duyệt, thời điểm hiệu lực, thời điểm buổi học và thời điểm gửi điểm danh?
3. Vì sao A01 có mặt có thể hoàn thành NV01 cho lần đăng ký nhưng không cho phép tạo một dòng có mặt ở B01?
4. Điều gì sai khi coi nghĩa vụ chưa nhập là vắng, hoặc bỏ nghĩa vụ đó khỏi mẫu số để công bố tỷ lệ đã xác nhận?
5. Khi lớp B đã học trước NV02, vì sao không thể tự miễn NV02 cho sinh viên chuyển đến?
6. Kết quả 10/10 chuyên cần có tự tạo quyền dự thi, lần thi hay hồ sơ phúc khảo không? Cần phân biệt những căn cứ nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Mã DK biểu diễn cùng lần sinh viên học ED201 trong 2026-HK1; chuyển chỉ đổi khoảng tham gia tổ chức lớp. Đổi sang học phần khác/kỳ khác hoặc đăng ký học lại không nằm trong ca chuẩn, phải xác định nghiệp vụ đăng ký tương ứng thay vì ép vào quyết định đổi lớp.
2. Thời điểm duyệt xác định quyết định đã được chấp thuận; hiệu lực xác định khi đổi lớp; thời điểm buổi quyết định tư cách tham gia; thời điểm gửi phục vụ theo dõi tiếp nhận. Trộn chúng sẽ làm chuyển sớm, từ chối nhập muộn hợp lệ hoặc nhận vắng sai lớp.
3. Bảng đối chiếu được duyệt cho phép dùng kết quả A01 cho NV01, không khẳng định sinh viên đã dự B01. Nguồn thật phải còn nguyên để kiểm chứng quyền xác nhận và không dựng lịch sử mới.
4. Chưa nhập là thiếu xác nhận, không phải chứng cứ vắng. Mẫu số vẫn bao gồm nghĩa vụ bắt buộc đã đến hạn; phải ghi tỷ lệ tạm tính và số đang chờ, không giấu nghĩa vụ đó để nâng tỷ lệ hay công bố kết quả hoàn chỉnh.
5. Chênh tiến độ làm hụt một nghĩa vụ, không làm nghĩa vụ biến mất. HVMA-HV-2026.1 yêu cầu phương án xử lý thiếu được duyệt trước khi hoàn tất chuyển; nếu chưa có, giữ A, không tự tạo vắng B02 hoặc miễn buổi.
6. Không. 10/10 chỉ xác nhận ngưỡng chuyên cần của chính sách ví dụ; quyền dự thi còn các điều kiện khác, lần thi là một lần đánh giá riêng, phúc khảo xử lý điểm thi theo hồ sơ riêng. Điều chỉnh chuyên cần phải chuyển đúng thẩm quyền và không tự xóa/sửa điểm thi.

</details>

## Checklist nghiệm thu

Có thể ký đạt phạm vi ca chuẩn khi đồng thời chứng minh được:

- [ ] Đối chiếu đúng cơ sở, kỳ, chương trình của khóa và phiên bản chính sách trong quyết định và kết quả tính; tiên quyết chỉ dùng căn cứ đã xác nhận/công nhận có hiệu lực.
- [ ] Xác nhận đúng một lần đăng ký, đúng hai khoảng tham gia trong ca chuẩn, không chồng và không mất đoạn ngoài quyết định; không tự sinh lần học lại.
- [ ] Kiểm tra A01 giữ nguyên nguồn, B01 không sinh lịch sử giả, danh sách A02/B02 nhận đúng đối tượng theo mốc hiệu lực.
- [ ] Đối chiếu từng nghĩa vụ chỉ tính một lần; mẫu số theo nghĩa vụ đến hạn và kết quả tách rõ đã xác nhận với đang chờ.
- [ ] Thử chuyển lỗi, trùng lịch và tranh suất; hồ sơ thất bại/chờ vẫn ở A, không vượt sức chứa; gửi lại không tạo tác động kép.
- [ ] Kiểm tra riêng dữ liệu ngoại tuyến, nhập muộn và điều chỉnh sau khóa; có người xử lý, chứng cứ, lý do tiếp nhận/từ chối và phiên bản kết quả.
- [ ] Xác nhận hồ sơ thi, điểm và học phí không tự sửa ngoài phạm vi quyết định. Nếu có chênh lệch học phí khi đổi lớp, nghiệm thu theo chính sách thu riêng, không suy từ chuyên cần.
- [ ] Ghi vào biên bản các biến thể đã kiểm chứng và phần chưa kiểm chứng, đặc biệt lớp khác tiến độ/cấu trúc; không ký đạt thay cho bảng tương đương còn thiếu.
- [ ] Đọc sổ lớp, sổ suất và kết quả tổng hợp cùng mốc dữ liệu; kết quả cuối ca chuẩn là 10/10 có nguồn A01 và B02–B10, không chỉ một thông báo thành công.
- [ ] Giới hạn bộ bằng chứng theo người nhận và mục đích; dùng mã sinh viên, không kèm dữ liệu tài chính, sức khỏe hoặc điểm không cần cho nghiệm thu này.

## Ghi nhớ

Bài toán không kết thúc ở việc tên sinh viên chuyển sang lớp B. Nó kết thúc khi lịch sử học tập, quyền điểm danh và nghĩa vụ chuyên cần cùng kể một câu chuyện nhất quán trước và sau mốc chuyển.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**, tra tại [cổng Bộ GDĐT](https://moet.gov.vn/) hoặc [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/).
   Dùng đối chiếu khung tổ chức đào tạo, đăng ký học tập, đánh giá và công nhận kết quả; khi áp dụng thực tế cần kiểm tra văn bản đang có hiệu lực cùng quy chế của chính cơ sở, không coi ngưỡng 8/10 hay hạn chuyển giả định trong bài là quy định của Thông tư.
2. **1EdTech — OneRoster 1.2, các phần AcademicSession, Class và Enrollment**, tra tại [1EdTech](https://www.1edtech.org/).
   Dùng tham khảo phân biệt kỳ, lớp, quan hệ ghi danh và các mốc bắt đầu/kết thúc khi đối chiếu danh sách giữa hệ thống; chuẩn trao đổi này không tự quy định cách tính chuyên cần hay quyền đổi lớp của trường.
3. **European Commission — ECTS Users’ Guide 2015**, tra tại [cổng Giáo dục của Ủy ban châu Âu](https://education.ec.europa.eu/).
   Dùng tra nguyên tắc gắn tín chỉ với kết quả học tập và công nhận/chuyển kết quả, giúp phân biệt đối chiếu nghĩa vụ với sao chép điểm danh; không dùng ECTS để suy ngưỡng chuyên cần hoặc hiệu lực quyết định chuyển lớp tại Việt Nam.

