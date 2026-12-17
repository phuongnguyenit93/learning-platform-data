# Trạng thái đang học và thời điểm có hiệu lực

> **Trọng tâm:** “Đang học” cần trả lời được câu hỏi: **người học đang thuộc quan hệ đào tạo nào, tại cơ sở nào, vào thời điểm nào, theo căn cứ nào?** **Nguyên tắc cốt lõi:** xác định đúng hồ sơ, phiên bản chính sách và khoảng hiệu lực, đồng thời giữ riêng thời điểm hệ thống biết thông tin. Một nhãn hiện tại không đủ để cấp quyền đăng ký học phần, xử lý bảo lưu, trở lại học hay giải thích giao dịch quá khứ.

Bài này tập trung vào trạng thái học tập cấp hồ sơ đào tạo trong miền nghiệp vụ giáo dục. Các mã trạng thái, cơ sở và chính sách trong ví dụ đều giả định; không phải quy định chung áp dụng cho mọi trường.

## Mục tiêu học tập

- Phân biệt trạng thái hồ sơ đào tạo với trạng thái lần đăng ký, lần thi và hạn chế quyền đăng ký.
- Xác định trạng thái tại một ngày nghiệp vụ bằng khoảng hiệu lực và căn cứ thuộc đúng cơ sở, khóa, chương trình.
- Đối chiếu kết luận theo hồ sơ hiện nay với thông tin mà hệ thống đã biết khi xử lý một giao dịch cũ.
- Thiết kế bảng quyết định và tiêu chí nghiệm thu cho quyết định tương lai, nhập muộn hoặc sửa đổi.
- Kiểm chứng tác động đến danh sách chờ, suất lớp và kết quả cũ mà không tự suy diễn quy định học vụ.

## 1. Đơn vị mang trạng thái “đang học”

Một người có thể đồng thời theo hai chương trình, hoặc từng thôi học rồi nhập học lại theo một hồ sơ mới. Vì vậy, không nên gắn duy nhất một nhãn “đang học” vào con người rồi dùng nhãn đó cho mọi nghiệp vụ.

Đơn vị phù hợp để xác định trạng thái thường là **hồ sơ theo học một chương trình tại một cơ sở đào tạo**. Phạm vi cụ thể do cơ sở quy định, có thể còn cần khóa tuyển sinh, trình độ, hình thức đào tạo và đợt nhập học.

Ví dụ:

- Người học NH-031 có hồ sơ HS-101: chương trình Công nghệ thông tin, khóa 2025, cơ sở CS-A.
- Cũng người đó có hồ sơ HS-202: chương trình Ngôn ngữ Anh, khóa 2026, cơ sở CS-B.
- HS-101 đang tạm nghỉ, HS-202 đang học. Không thể kết luận “người này đang học” rồi cho HS-101 đăng ký học phần.

Nếu cơ sở sử dụng một mã sinh viên xuyên suốt nhiều chương trình, mã đó vẫn không thay thế được định danh từng quan hệ đào tạo. Khi chuyển chương trình, cần xác định đây là thay đổi trên hồ sơ cũ hay kết thúc hồ sơ cũ và mở hồ sơ mới theo chính sách của cơ sở.

### Những đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa nghiệp vụ | Quan hệ với trạng thái đang học |
|---|---|---|
| Hồ sơ theo học chương trình | Quan hệ của người học với chương trình, khóa và cơ sở | Là phạm vi xác định trạng thái trong bài này |
| Học phần | Đơn vị kiến thức trong chương trình, có mã, số tín chỉ, điều kiện học | Không mang trạng thái đang học của sinh viên |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, gắn với kỳ, lịch và sức chứa | Việc lớp đang mở không chứng minh sinh viên đủ điều kiện tham gia |
| Kỳ học | Khoảng thời gian tổ chức đào tạo | Có kỳ đang diễn ra không đồng nghĩa mọi hồ sơ đều đang học |
| Lần đăng ký | Một lần người học đăng ký một lớp học phần, có trạng thái và lịch sử riêng | Có thể bị hủy/rút; không phải toàn bộ quan hệ đào tạo |
| Lần thi | Một lần tham dự hoặc được bố trí đánh giá theo quy định | Không tự thay đổi trạng thái học tập cấp hồ sơ |

Một hồ sơ đang học có thể chưa đăng ký lớp nào trong kỳ. Một lần đăng ký đã xác nhận cũng có thể vẫn tồn tại trong dữ liệu sau khi hồ sơ chuyển sang tạm nghỉ. Việc giữ, hủy hay chuyển kết quả của lần đăng ký đó phải theo quyết định và chính sách liên quan, không suy ra chỉ từ nhãn hiện tại.

## 2. “Đang học” là một kết luận nghiệp vụ có căn cứ

Không nên xác định đang học chỉ bằng các dấu hiệu như:

- Đã trúng tuyển hoặc đã có mã sinh viên.
- Đã đóng tiền hoặc còn dư tiền trong tài khoản.
- Có điểm ở kỳ trước.
- Có một lần đăng ký học phần.
- Chưa xuất hiện quyết định thôi học trong màn hình hiện tại.

Các dấu hiệu trên có thể là dữ kiện đầu vào, nhưng không thay thế căn cứ xác lập quan hệ đào tạo.

Một cơ sở có thể quy định trạng thái đang học bắt đầu từ ngày quyết định tiếp nhận có hiệu lực, sau khi hoàn thành các điều kiện nhập học. Cơ sở khác có thể cần thêm bước xác nhận riêng. Khi phân tích, phải ghi rõ **quy định của cơ sở nào, phiên bản nào và áp dụng cho đối tượng nào**, thay vì chọn một cách rồi coi là thông lệ bắt buộc.

Định nghĩa sử dụng trong mô hình ví dụ:

> Tại một thời điểm xét, hồ sơ là đang học nếu có khoảng trạng thái đang học đã được xác lập hợp lệ bao phủ thời điểm đó, chưa bị thay thế hoặc kết thúc bởi quyết định có hiệu lực tương ứng.

Định nghĩa này chưa trả lời “được đăng ký không?”. Quyền thực hiện từng nghiệp vụ còn phụ thuộc điều kiện riêng.

## 3. Gắn trạng thái với cơ sở và phiên bản chính sách

Một kết luận cần đủ phạm vi để người xử lý sau này biết vì sao hồ sơ được coi là đang học.

| Nhóm dữ liệu | Nội dung cần làm rõ |
|---|---|
| Phạm vi hồ sơ | Người học, hồ sơ đào tạo, cơ sở, chương trình, khóa, hình thức đào tạo |
| Căn cứ áp dụng | Mã và phiên bản chính sách học vụ, thời gian áp dụng, phạm vi đối tượng |
| Căn cứ cá biệt | Quyết định tiếp nhận, cho trở lại học, tạm nghỉ, thôi học hoặc quyết định sửa đổi |
| Hiệu lực | Thời điểm bắt đầu, kết thúc, độ chính xác ngày hay giờ, múi giờ nếu cần |
| Lịch sử ghi nhận | Khi nào cơ sở ban hành quyết định, khi nào hệ thống tiếp nhận và lưu |
| Liên kết sửa đổi | Quyết định nào bị thay thế, hủy hoặc điều chỉnh; lý do và người có thẩm quyền |

Cần tách hai căn cứ thường bị nhập làm một:

1. **Phiên bản chương trình áp dụng cho khóa**: xác định học phần, tín chỉ, điều kiện tiên quyết, yêu cầu tích lũy và các thay thế học phần.
2. **Phiên bản chính sách học vụ**: xác định cách công nhận trạng thái, tạm nghỉ, trở lại học, quyền đăng ký và các xử lý liên quan.

Chúng có thể thay đổi ở các thời điểm khác nhau. Chương trình của khóa 2025 không mặc nhiên chuyển thành chương trình khóa 2026 khi chính sách học vụ được cập nhật.

Khi chính sách mới có hiệu lực, cần biết chính sách có áp dụng cho khóa cũ không, có điều khoản chuyển tiếp không và xử lý quyết định đã ban hành thế nào. Không lấy phiên bản mới nhất để diễn giải lại toàn bộ lịch sử. Nếu hai chính sách cùng có vẻ áp dụng mà không có quy tắc ưu tiên rõ ràng, cần chuyển cơ sở có thẩm quyền xác định, không tự chọn phiên bản cho thuận tiện.

## 4. Các mốc thời gian mang ý nghĩa khác nhau

Một yêu cầu trở lại học có thể được nộp hôm nay, được duyệt tuần sau và có hiệu lực từ đầu kỳ sau. Ba ngày đó không thể dùng thay nhau.

| Mốc | Câu hỏi mà mốc trả lời |
|---|---|
| Ngày nộp yêu cầu | Người học bắt đầu đề nghị khi nào? |
| Ngày quyết định được ban hành/phê duyệt | Cơ sở đã chấp thuận khi nào? |
| Thời điểm có hiệu lực | Từ khi nào trạng thái có giá trị nghiệp vụ? |
| Thời điểm kết thúc hiệu lực | Đến ranh giới nào trạng thái không còn áp dụng? |
| Thời điểm ghi nhận vào hệ thống | Hệ thống biết và lưu thông tin này từ khi nào? |

Trạng thái của yêu cầu cũng độc lập với trạng thái học tập. “Đã tiếp nhận đơn trở lại học” không đồng nghĩa “đang học”. “Quyết định đã duyệt” nhưng có hiệu lực trong tương lai vẫn chưa làm người học trở lại trạng thái đang học hôm nay.

### Dùng khoảng hiệu lực rõ ràng

Có thể biểu diễn khoảng theo quy ước:

```text
[effective_from, effective_to)
```

Đầu khoảng được tính, cuối khoảng không được tính. Ví dụ, đang học từ ngày 05/09/2026 và tạm nghỉ từ ngày 01/11/2026:

```text
Đang học: [2026-09-05, 2026-11-01)
Tạm nghỉ: từ 2026-11-01, chưa có điểm kết thúc được xác lập
```

Theo quy ước này, ngày 31/10 còn thuộc khoảng đang học; ngày 01/11 đã thuộc khoảng tạm nghỉ. Không cần tạo mốc “23:59:59” để ghép hai trạng thái.

Tuy nhiên, phải đối chiếu đúng cách viết của quyết định. “Đang học đến hết ngày 01/11” khác “tạm nghỉ từ ngày 01/11”. Nếu văn bản chỉ có ngày, cần xác định quy ước ngày có hiệu lực tại cơ sở; không tự bịa giờ phút. Nếu nghiệp vụ có ranh giới theo giờ, phải lưu giờ và múi giờ thống nhất với lịch kỳ học, lịch đăng ký và lịch thi.

Khoảng chưa có ngày kết thúc cũng không có nghĩa “đang học vĩnh viễn”. Nó chỉ có nghĩa chưa xác lập một ranh giới kết thúc trong dữ liệu đang có.

## 5. Phân biệt có hiệu lực và đã biết trong hệ thống

Hai câu hỏi sau có thể cho kết quả khác nhau:

- **Theo hồ sơ đã được cập nhật đầy đủ hiện nay, trạng thái vào ngày X là gì?**
- **Tại thời điểm Y, hệ thống đã biết gì về trạng thái vào ngày X?**

Sự khác biệt xuất hiện khi quyết định được nhập muộn, điều chỉnh hồi tố hoặc bị hủy. Đây là vấn đề thực tế của quản lý học vụ, không chỉ là cách lưu dữ liệu.

Ví dụ, quyết định tạm nghỉ có hiệu lực ngày 01/11 nhưng ngày 04/11 mới được nhập:

- Sau ngày 04/11, lịch sử nghiệp vụ phản ánh tạm nghỉ từ ngày 01/11.
- Một tác vụ chạy ngày 02/11 có thể đã nhìn thấy dữ liệu cũ là đang học.
- Không nên xóa lịch sử rồi khẳng định tác vụ ngày 02/11 đã biết quyết định đó.
- Cũng không thể giữ trạng thái sai chỉ vì hệ thống từng dùng nó; cần sửa kết luận nghiệp vụ và đánh giá tác động.

Do đó, cần giữ được cả **thời gian hiệu lực** và **thời gian ghi nhận**, ít nhất ở mức đủ để truy nguyên các quyết định có ảnh hưởng.

Một mô tả truy vấn dễ kiểm chứng là:

```text
Trạng thái của hồ sơ HS-101
tại ngày nghiệp vụ 2026-11-02,
theo thông tin đã được ghi nhận đến thời điểm kiểm tra.
```

Nếu cần giải thích một giao dịch cũ, thay “thời điểm kiểm tra” bằng mốc hệ thống đã thực hiện giao dịch đó. Không dùng kết quả tra cứu hiện tại làm bằng chứng duy nhất về dữ liệu mà giao dịch cũ đã sử dụng.

### Sơ đồ xác định trạng thái theo hai mốc thời gian

```mermaid
flowchart TD
    A["Chọn hồ sơ, cơ sở và ngày nghiệp vụ X"] --> B["Chốt mốc thông tin đã biết Y"]
    B --> C["Chọn chính sách và quyết định đúng phạm vi"]
    C --> D{"Căn cứ hợp lệ, không xung đột?"}
    D -- "Không" --> E["Chưa kết luận; chuyển học vụ xác minh"]
    D -- "Có" --> F["Dựng khoảng hiệu lực theo căn cứ tại Y"]
    F --> G{"X thuộc khoảng đang học?"}
    G -- "Có" --> H["Kết luận đang học tại X theo thông tin Y"]
    G -- "Không" --> I["Trả trạng thái khác hoặc chưa xác định"]
    H --> J["Xét riêng quyền đăng ký, dự thi hoặc phúc khảo"]
    I --> J
```

Mốc X là ngày cần xét trạng thái; mốc Y là giới hạn thông tin dùng để trả lời. Khi xử lý hiện tại, Y là lúc kiểm tra; khi giải thích giao dịch cũ, Y là lúc giao dịch diễn ra. Nhánh chưa xác định không được mặc định thành đang học; nhánh không đang học cũng không có nghĩa cấm mọi nghiệp vụ, vì quyền xử lý kết quả cũ có căn cứ riêng.

## 6. Các ranh giới vào và ra khỏi trạng thái đang học

### 6.1. Tiếp nhận sau nhập học

Cần xác định điều kiện để hồ sơ chính thức bắt đầu quan hệ đào tạo. Trúng tuyển, hoàn tất thủ tục nhập học và bắt đầu đang học có thể là những mốc khác nhau.

Nếu chưa đủ căn cứ, nên thể hiện đúng trạng thái chờ xử lý hoặc chưa xác định theo mô hình của cơ sở. Không tự gán đang học chỉ vì hệ thống cần một giá trị mặc định.

### 6.2. Trở lại học sau tạm nghỉ

Cần phân biệt:

- Ngày dự kiến trở lại trong quyết định tạm nghỉ.
- Ngày người học nộp đơn trở lại.
- Ngày cơ sở chấp thuận.
- Ngày việc trở lại học có hiệu lực.

Chỉ tự chuyển trạng thái vào ngày dự kiến nếu chính sách và quyết định thực sự cho phép cơ chế đó. Nếu phải có quyết định cho trở lại học, việc hết thời hạn tạm nghỉ chưa đủ.

Việc trở lại cũng có thể yêu cầu xác định lại chương trình áp dụng, học phần thay thế hoặc thời gian đào tạo còn lại. Không tự gán mọi người trở lại vào chương trình của khóa mới nhất.

### 6.3. Tạm nghỉ, đình chỉ, thôi học và tốt nghiệp

Các tên trạng thái và cách chuyển phụ thuộc cơ sở. Cần phân biệt thay đổi quan hệ đào tạo với hạn chế một nghiệp vụ:

- Tạm khóa quyền đăng ký do một điều kiện chưa đạt có thể không kết thúc trạng thái đang học.
- Tạm nghỉ theo quyết định có thể làm gián đoạn khoảng đang học.
- Thôi học hoặc tốt nghiệp có thể kết thúc quan hệ đào tạo theo mốc hiệu lực được quy định.
- Hoàn thành học phần cuối cùng, đủ tín chỉ hoặc có kết quả xét dự kiến chưa chắc là ngày chuyển sang đã tốt nghiệp.

Đối với chuyển cơ sở hoặc chuyển chương trình, phải xác định cơ sở nào xác lập và kết thúc từng quan hệ đào tạo. Không dùng một mốc chuyển chung cho cả hai nơi nếu căn cứ của mỗi nơi khác nhau.

## 7. Trạng thái đang học là đầu vào, không phải quyền tuyệt đối

Có thể hình dung điều kiện cho phép một hành động như sau:

```text
Được thực hiện hành động
= trạng thái học tập phù hợp tại mốc xét của hành động
  + các điều kiện nghiệp vụ riêng được chính sách yêu cầu.
```

Đây là cách tách nhóm điều kiện, không phải một công thức chung áp dụng cho mọi cơ sở. Một số hành động có thể được phép cho hồ sơ không còn đang học, chẳng hạn xử lý kết quả cũ theo chính sách riêng.

| Nghiệp vụ | Cần kiểm tra ngoài nhãn đang học |
|---|---|
| Đăng ký lớp học phần | Chương trình áp dụng cho khóa, điều kiện tiên quyết, cửa sổ đăng ký, trùng lịch, hạn mức và điều kiện tài chính nếu có |
| Tranh suất cuối | Tính hợp lệ của hồ sơ tại mốc chốt, sức chứa và cơ chế xác nhận suất; nhãn đang học không tự giữ chỗ |
| Chuyển từ danh sách chờ | Kiểm tra lại điều kiện tại lúc được cấp suất; trạng thái có thể đã đổi sau khi vào hàng chờ |
| Học lại | Kết quả lần học trước, quy tắc được học lại/cải thiện và chương trình áp dụng; mỗi lần đăng ký vẫn có lịch sử riêng |
| Dự thi | Điều kiện của lần thi và lần đăng ký liên quan, mốc khóa danh sách, quyết định ngoại lệ nếu có |
| Phúc khảo | Điều kiện, thời hạn và lần thi cần phúc khảo; không mặc định từ chối chỉ vì hiện tại không còn đang học |
| Công nhận tín chỉ | Căn cứ kết quả, chương trình của khóa, học phần được công nhận và phiên bản chính sách; không tự phát sinh vì hồ sơ đang học |

Cơ sở phải quy định **mốc xét** cho mỗi hành động. Chẳng hạn, xét trạng thái lúc gửi yêu cầu đăng ký, lúc xác nhận suất hay cả hai là các phương án khác nhau. Không được ngầm lấy ngày đầu kỳ làm mốc cho tất cả.

Nếu người học đang học khi vào danh sách chờ nhưng đã tạm nghỉ trước khi có suất, hệ thống cần áp dụng chính sách kiểm tra lại đã xác định. Nếu quyết định tạm nghỉ đến sau khi đã xác nhận suất, phải xử lý tác động của quyết định, không lặng lẽ xóa lần đăng ký.

## 8. Sản phẩm mẫu: tình huống xuyên suốt về quyết định được nhập muộn

### Dữ kiện giả định

Cơ sở CS-A áp dụng chính sách học vụ **HV-CS-A/2026.1**, có hiệu lực từ 01/08/2026 cho hệ đại học chính quy, khóa từ 2025. Hồ sơ HS-101 thuộc chương trình CNTT, khóa 2025, sử dụng chương trình **CT-CNTT-K2025/v1**. Trong phạm vi tình huống:

1. Đang học bắt đầu từ ngày tiếp nhận có hiệu lực.
2. Tạm nghỉ bắt đầu từ ngày ghi trong quyết định hợp lệ.
3. Khoảng trạng thái tính theo ngày của cơ sở, theo quy ước đầu bao gồm, cuối không bao gồm.
4. Khi xác nhận một suất từ danh sách chờ, hồ sơ phải đang học và đạt các điều kiện đăng ký khác.
5. Khi quyết định được nhập muộn làm thay đổi điều kiện của giao dịch đã xử lý, hồ sơ chuyển sang xử lý tác động bởi bộ phận học vụ. Không tự động xóa giao dịch cũ.

| Sự kiện | Ngày ban hành | Ngày có hiệu lực | Ngày ghi nhận |
|---|---|---|---|
| QD-101: tiếp nhận HS-101 | 02/09/2026 | 05/09/2026 | 03/09/2026 |
| QD-207: cho tạm nghỉ | 20/10/2026 | 01/11/2026 | 04/11/2026 |

Kỳ HK1-2026 tổ chức lớp học phần **LHP-CSDL-03** của học phần **Cơ sở dữ liệu**. Hồ sơ HS-101 có yêu cầu trong danh sách chờ từ 25/10. Ngày 02/11, có suất trống; hệ thống dựa vào dữ liệu đang có và xác nhận lần đăng ký **DK-901**. Giả định các điều kiện tiên quyết, lịch và sức chứa đều đạt.

### Kết luận theo từng câu hỏi

| Câu hỏi | Kết luận |
|---|---|
| Ngày 04/09 hồ sơ đã đang học chưa? | Chưa, dù quyết định đã được ghi nhận; hiệu lực bắt đầu 05/09 |
| Theo hồ sơ sau ngày 04/11, ngày 31/10 là trạng thái gì? | Đang học |
| Theo hồ sơ sau ngày 04/11, ngày 01/11 là trạng thái gì? | Tạm nghỉ |
| Hệ thống ngày 02/11 đã biết QD-207 chưa? | Chưa, theo dữ kiện ghi nhận của tình huống |
| DK-901 có hợp lệ nếu xét lại theo hiệu lực QD-207? | Không đạt điều kiện đang học tại lúc xác nhận suất; phải xử lý tác động theo chính sách giả định |
| Có xóa DK-901 để lịch sử trông nhất quán không? | Không. Giữ dấu vết giao dịch và căn cứ, ghi nhận cách xử lý được phê duyệt |

Điểm cần phân tích không chỉ là đổi một nhãn. DK-901 có thể đã chiếm một suất mà người chờ tiếp theo cần được xem xét; có thể đã phát sinh học phí hoặc danh sách lớp. Bộ phận học vụ cần xác định hành động phù hợp và phối hợp các bộ phận liên quan. Không tự suy ra rằng phải thu hồi suất, hoàn tiền hoặc cấp suất cho người khác nếu chính sách chưa quy định.

Nếu NH-031 còn một hồ sơ khác tại CS-B đang học, hồ sơ đó không làm thay đổi kết luận đối với HS-101 tại CS-A.

### Sản phẩm đầu ra hoàn chỉnh

Bộ quy tắc bàn giao cho học vụ và kiểm thử gồm kết luận lịch sử, bảng xử lý và tiêu chí nghiệm thu dưới đây. Điểm kết thúc của ca là **phát hiện đầy đủ tác động và chuyển xử lý có căn cứ**, chưa phải tự quyết định hủy đăng ký hay hoàn phí khi chính sách chưa cho phép.

**Kết luận lịch sử sau khi tiếp nhận QD-207:** HS-101 tại CS-A đang học trong khoảng `[2026-09-05, 2026-11-01)`; tạm nghỉ từ 01/11/2026 theo quyết định chưa có điểm kết thúc được xác lập. CT-CNTT-K2025/v1 vẫn là chương trình của hồ sơ. Nhật ký DK-901 lưu kết luận đang học theo thông tin đã biết ngày 02/11 và liên kết đến kết luận đánh giá lại sau ngày 04/11; hai kết luận trả lời hai câu hỏi khác nhau.

| Mã quy tắc | Đầu vào và mốc xét | Kết quả phải có |
|---|---|---|
| QT-01 | Đã ghi nhận QD-101 ngày 03/09, hỏi trạng thái ngày 04/09 | Chưa đang học theo QD-101; không dùng ngày ghi nhận làm ngày bắt đầu |
| QT-02 | QD-101 hợp lệ, xét ngày 05/09 | Đang học từ đầu ngày 05/09 theo quy ước ngày của CS-A |
| QT-03 | Xác nhận DK-901 ngày 02/11, nguồn chưa biết QD-207; các điều kiện khác đạt | Giao dịch ban đầu được xác nhận theo dữ liệu đang có; lưu mốc kiểm tra, hồ sơ, lớp, chương trình và căn cứ đã dùng |
| QT-04 | Ngày 04/11 tiếp nhận QD-207 có hiệu lực từ 01/11 | Cập nhật khoảng hiệu lực, đánh dấu DK-901 không đạt điều kiện trạng thái khi đánh giá lại; tạo hồ sơ xử lý tác động liên kết QD-207 và DK-901 |
| QT-05 | Có người chờ tiếp theo, có thể có phí hoặc danh sách lớp liên quan | Liệt kê đối tượng bị ảnh hưởng để học vụ quyết định; chưa tự giải phóng/cấp lại suất, hủy phí hoặc sửa điểm |
| QT-06 | Gửi lại QD-207 với cùng căn cứ và nội dung | Không tạo thêm khoảng trạng thái hoặc hồ sơ tác động trùng; nếu nội dung khác thì nhận diện xung đột/sửa đổi |

Hồ sơ tác động của DK-901 phải ghi rõ: HS-101/CS-A; LHP-CSDL-03/HK1-2026; QD-207; khoảng cần rà soát từ 01/11 đến trước lúc tiếp nhận ngày 04/11; kết luận tại lúc xác nhận và kết luận đánh giá lại; người/bộ phận học vụ chịu trách nhiệm; danh sách phí, danh sách lớp, hàng chờ cần đối chiếu; trạng thái xử lý **chờ quyết định học vụ**. Với từng giao dịch trong ngày 04/11 phải đối chiếu thời điểm ghi nhận thực tế, không mặc định mọi giao dịch ngày đó đã biết quyết định.

**Tiêu chí nghiệm thu Given–When–Then:**

1. **Given** QD-101 đã ghi nhận nhưng chưa đến 05/09, **When** tra trạng thái ngày 04/09, **Then** không kết luận đang học từ QD-101, vì hiệu lực chưa bắt đầu.
2. **Given** đã ghi nhận QD-207 ngày 04/11, **When** tra ngày 01/11 theo hồ sơ hiện nay, **Then** kết quả là tạm nghỉ, không chồng với khoảng đang học kết thúc tại ranh giới đó.
3. **Given** DK-901 được xác nhận ngày 02/11 trước khi nguồn biết QD-207, **When** giải thích giao dịch, **Then** truy ra thông tin đã dùng và đồng thời nêu đánh giá lại không đạt, không sửa nhật ký thành “đã biết QD-207”.
4. **Given** DK-901 bị ảnh hưởng và có người tiếp theo đang chờ, **When** tiếp nhận QD-207, **Then** chuyển học vụ xử lý tác động, giữ lịch sử và chưa hứa cấp suất cho người chờ nếu chưa có quyết định phù hợp.
5. **Given** QD-207 đã được tiếp nhận đầy đủ, **When** cùng quyết định được gửi lại không đổi nội dung, **Then** không nhân đôi khoảng tạm nghỉ hoặc yêu cầu xử lý, vì đây không phải một thay đổi mới.

**Ba lựa chọn thiết kế cần giải thích:**

- **Giữ hai trục thời gian:** giúp phân biệt sửa kết luận hiệu lực với giải thích hành động quá khứ. Nếu chỉ giữ nhãn mới nhất, không thể biết DK-901 đã dựa vào căn cứ nào.
- **Đánh giá trên đúng hồ sơ và chương trình của khóa:** HS-202 ở CS-B không cấp quyền cho HS-101; chính sách hay chương trình khóa mới không tự thay CT-CNTT-K2025/v1.
- **Tách phát hiện tác động khỏi quyết định khắc phục:** trạng thái học tập không phải trạng thái đăng ký, học phí hay điểm. Phát hiện DK-901 bị ảnh hưởng không đủ căn cứ tự xóa nó hoặc tự chuyển suất.

**Nhánh biên độc lập:** nếu QD-207 đã được nguồn ghi nhận trước khi xác nhận suất ngày 02/11, điều kiện đang học không đạt, nên không xác nhận DK-901 theo quy tắc của ca. Nếu QD-207 chỉ đến sau khi đã xác nhận như dữ kiện gốc, phải đi qua hồ sơ tác động; không xử lý hai nhánh như cùng một lịch sử.

## 9. Dữ liệu và bất biến cần bảo vệ

Một bản ghi trạng thái tối thiểu có thể được mô tả như sau:

```text
Hồ sơ đào tạo: HS-101
Cơ sở: CS-A
Chương trình/khóa: CNTT / 2025
Trạng thái: DANG_HOC
Hiệu lực từ: 2026-09-05
Hiệu lực đến: 2026-11-01 (không bao gồm)
Căn cứ bắt đầu: QD-101
Căn cứ kết thúc: QD-207
Chính sách áp dụng: HV-CS-A/2026.1
Chương trình áp dụng: CT-CNTT-K2025/v1
Lịch sử ghi nhận và sửa đổi: được giữ riêng, có thời điểm và căn cứ
```

Đây là mô hình nghiệp vụ minh họa, không bắt buộc phải lưu tất cả trong một bảng. Ví dụ, căn cứ kết thúc có thể được bổ sung qua một phiên bản mới của bản ghi mà vẫn giữ lịch sử trước đó.

Các bất biến đáng kiểm chứng:

1. **Đúng phạm vi:** không lấy trạng thái của hồ sơ khác, cơ sở khác hoặc chương trình khác để cấp quyền.
2. **Không chồng khoảng trái phép:** trong cùng một chiều trạng thái của một hồ sơ, tại một mốc không đồng thời vừa đang học vừa tạm nghỉ, trừ khi mô hình của cơ sở định nghĩa rõ một ý nghĩa khác.
3. **Không ép thành một chiều:** hạn chế tài chính, quyền đăng ký và trạng thái quan hệ đào tạo có thể là các chiều độc lập; không dồn tất cả thành một danh sách loại trừ lẫn nhau.
4. **Khoảng hợp lệ:** điểm kết thúc phải sau điểm bắt đầu; ranh giới liên tiếp dùng cùng độ chính xác và quy ước.
5. **Không suy diễn khoảng trống:** nếu thiếu căn cứ giữa hai khoảng, không tự kéo dài đang học để lấp chỗ trống.
6. **Có nguồn thay đổi:** mỗi chuyển trạng thái có quyết định, sự kiện hoặc căn cứ mà cơ sở cho phép.
7. **Xử lý lặp không nhân đôi:** nhập lại cùng quyết định không tạo thêm một khoảng đang học hay phát sinh lại thông báo và nghĩa vụ.
8. **Sửa có lịch sử:** quyết định sửa đổi, hủy hoặc thay thế không được làm mất căn cứ mà các giao dịch trước đã sử dụng.
9. **Xung đột được nhận diện:** hai quyết định có hiệu lực giao nhau cần quy tắc thẩm quyền và thay thế rõ ràng; thời điểm nhập sau không tự đồng nghĩa quyết định đúng hơn.

Không nhất thiết mọi cơ sở dùng cùng bộ tên trạng thái. Điều cần ổn định là ý nghĩa, phạm vi và quy tắc hiệu lực của từng trạng thái.

## 10. Điều chỉnh quyết định và đồng bộ sang nghiệp vụ khác

Có ba trường hợp khác nhau:

- **Quyết định tương lai:** đã ghi nhận nhưng chưa đến ngày có hiệu lực. Màn hình cần phân biệt trạng thái đang có hiệu lực và thay đổi sắp tới.
- **Ghi nhận muộn:** quyết định có hiệu lực trước khi được nhập. Cần cập nhật lịch sử hiệu lực và tìm các giao dịch trong khoảng bị ảnh hưởng.
- **Sửa hoặc hủy quyết định:** cần liên kết rõ quyết định thay thế, phạm vi điều chỉnh và cách giải thích lại lịch sử theo căn cứ được cơ sở xác nhận.

Khi QD-207 được sửa ngày hiệu lực từ 01/11 thành 08/11, không chỉ sửa chuỗi ngày trong hồ sơ. Phải biết quyết định sửa có hiệu lực thế nào, giao dịch nào cần đánh giá lại và kết quả xử lý trước đó có phải đảo hay điều chỉnh không.

Đối với hệ thống có nhiều phân hệ, cần thống nhất:

- Hồ sơ học vụ nào là nguồn xác lập trạng thái.
- Thông tin gửi sang đăng ký, lịch thi, học phí và báo cáo bao gồm hồ sơ nào, khoảng hiệu lực nào và căn cứ nào.
- Phân hệ nhận đã xử lý đến phiên bản hoặc lần sửa nào.
- Hành động đang diễn ra có cần kiểm tra lại trước khi chốt hay không.
- Cách xử lý khi dữ liệu chưa đồng bộ hoặc có hai quyết định cạnh tranh.

Một màn hình còn hiển thị “đang học” không chứng minh nguồn học vụ vẫn đang xác nhận điều đó. Với hành động có cạnh tranh suất hoặc phát sinh nghĩa vụ, cần quy định điểm kiểm tra đủ tin cậy, không chỉ đọc nhãn từ bộ nhớ tạm.

Thay đổi trạng thái cũng không mặc nhiên làm mất điểm, tín chỉ đã công nhận hoặc lịch sử thi. Tác động đến từng kết quả phải có căn cứ riêng trong chính sách áp dụng.

## 11. Những ca cần đối chiếu trước khi sử dụng

| Ca | Điều phải thấy rõ trong kết quả |
|---|---|
| Quyết định đã nhập, ngày hiệu lực còn ở tương lai | Hiện tại chưa chuyển; có thể hiển thị trạng thái dự kiến riêng |
| Tra cứu đúng ngày bắt đầu đang học | Áp dụng ranh giới đầu khoảng đã thống nhất |
| Tra cứu đúng ngày bắt đầu tạm nghỉ | Không còn đang học theo quy ước của tình huống |
| Không đăng ký học phần trong kỳ | Không tự đổi sang thôi học hoặc tạm nghỉ nếu thiếu căn cứ |
| Có một lần đăng ký cũ còn tồn tại | Không dùng nó để phủ nhận quyết định tạm nghỉ có hiệu lực |
| Đơn trở lại học đang chờ duyệt | Không coi là đã trở lại học |
| Hai hồ sơ của cùng một người có trạng thái khác nhau | Truy vấn và cấp quyền theo đúng hồ sơ |
| Quyết định nhập muộn | Phân biệt kết luận hiệu lực hiện nay với dữ liệu đã biết khi giao dịch diễn ra |
| Gửi lại cùng quyết định | Không nhân đôi khoảng trạng thái hoặc xử lý tác động |
| Chính sách mới chỉ áp dụng khóa mới | Không thay căn cứ cho hồ sơ khóa cũ một cách tự động |
| Hồ sơ đã tốt nghiệp xin phúc khảo kết quả cũ | Xét theo chính sách phúc khảo và lần thi, không từ chối chỉ vì nhãn hiện tại |
| Ngày hiệu lực mâu thuẫn giữa hai quyết định | Không dùng thứ tự nhập liệu làm quy tắc pháp định; cần xử lý theo thẩm quyền của cơ sở |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gắn một nhãn đang học cho NH-031 rồi dùng ở cả CS-A và CS-B | Đánh đồng con người với quan hệ đào tạo; hồ sơ tạm nghỉ vẫn được cấp quyền | Sai: dùng trạng thái NH-031. Đúng: xét HS-101 tại CS-A, đúng chương trình/khóa và mốc xét |
| Dùng ngày phê duyệt hoặc nhập liệu làm ngày chuyển trạng thái | Bỏ qua hiệu lực tương lai hoặc hồi tố; danh sách đăng ký bị sai | Sai: đang học từ 03/09. Đúng: QD-101 xác lập từ 05/09; giữ riêng ngày ghi nhận 03/09 |
| Lưu đang học “đến hết 01/11” đồng thời tạm nghỉ “từ 01/11” | Ranh giới không thống nhất, tạo hai trạng thái cùng ngày | Đối chiếu quyết định và quy ước cơ sở; ca mẫu dùng đang học đến trước 01/11, tạm nghỉ từ 01/11, không tự cắt ngày khi căn cứ còn mâu thuẫn |
| Không đăng ký học phần kỳ này thì tự chuyển sang thôi học | Suy quan hệ đào tạo từ lần đăng ký; làm mất quyền học vụ không có quyết định | Giữ trạng thái theo căn cứ hợp lệ; chỉ mở quy trình xem xét theo chính sách nếu có, không tự kết thúc hồ sơ |
| Lấy nhãn đã kiểm tra lúc vào hàng chờ để xác nhận suất sau đó | Không xét lại tại mốc chốt; cấp suất khi hồ sơ đã tạm nghỉ | Kiểm tra trạng thái và điều kiện chương trình tại lúc xác nhận; trong ca mẫu, QD-207 đã biết trước lúc chốt thì không xác nhận |
| Xóa DK-901 hoặc sửa nhật ký cũ sau khi nhập QD-207 | Làm mất chứng cứ, bỏ sót phí và ảnh hưởng tới người chờ tiếp theo | Giữ lần đăng ký, ghi đánh giá lại và hồ sơ tác động; chỉ đổi kết quả giao dịch khi có quyết định xử lý đúng thẩm quyền |
| Dùng chính sách hoặc chương trình mới nhất cho mọi khóa | Bỏ qua phạm vi và điều khoản chuyển tiếp, diễn giải sai lịch sử | Lưu HV-CS-A/2026.1 và CT-CNTT-K2025/v1 đã áp dụng; thay đổi chỉ khi có căn cứ bao phủ hồ sơ và thời điểm xét |
| Từ chối phúc khảo hoặc xóa tín chỉ chỉ vì hiện tại đã tốt nghiệp/tạm nghỉ | Đánh đồng quan hệ đào tạo với quyền xử lý kết quả cũ | Xác định lần thi, hạn phúc khảo, căn cứ công nhận và chính sách riêng; không lấy nhãn hiện tại làm kết luận duy nhất |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ kiện. Mọi cơ sở, chính sách và mã dưới đây đều giả định; chỉ áp dụng quy tắc được nêu trong từng bài.

### Bài 1. Đúng hồ sơ, đúng phạm vi

NH-080 có HS-301 tại CS-P, chương trình Kế toán khóa 2025, CT-KT-K2025/v1; và HS-302 tại CS-Q, chương trình Tiếng Anh khóa 2026, CT-TA-K2026/v1. Theo HV-P/2026.1, HS-301 đang học từ 01/09/2026, tạm nghỉ từ 01/12/2026. Theo HV-Q/2026.2, HS-302 đang học từ 15/09/2026, chưa xác lập điểm kết thúc. Tất cả quyết định đã ghi nhận đầy đủ; dùng khoảng đầu bao gồm, cuối không bao gồm.

**Đầu ra:** lập bốn dòng kết quả cho hai hồ sơ tại ngày 30/11 và 01/12/2026, mỗi dòng có hồ sơ, cơ sở, trạng thái và căn cứ; nêu có thể dùng HS-302 để cấp quyền cho HS-301 hay không.

### Bài 2. Chuẩn hóa ranh giới và quyết định tương lai

CS-R áp dụng HV-R/2027.1: trạng thái theo ngày, đầu bao gồm/cuối không bao gồm; trở lại học chỉ từ ngày hiệu lực của quyết định được duyệt. HS-401 được xác lập đang học từ 01/01/2027; QD-R1 ghi “đang học đến hết ngày 12/01/2027, tạm nghỉ từ ngày 13/01/2027”. QD-R2 được duyệt 20/01, ghi nhận 21/01, cho trở lại học từ 01/02/2027. Không có quyết định khác.

**Đầu ra:** biểu diễn ba khoảng trạng thái; trả kết quả cho ngày 12/01, 13/01, 31/01 và 01/02 theo hồ sơ ngày 02/02; giải thích vì sao không chuyển từ 20/01 hay 21/01.

### Bài 3. Nhập muộn trong lúc tranh suất cuối

CS-L dùng HV-L/2026.1 và CT-CNTT-K2025/v1 cho HS-501, HS-502. Quy tắc: khi chốt suất phải đang học và đạt tiên quyết theo chương trình của khóa, không trùng lịch; xác nhận suất không vượt sức chứa; quyết định nhập muộn phải được học vụ rà tác động, không tự hủy. HS-501 tạm nghỉ từ 18/10/2026 theo QD-L1, nhưng quyết định chỉ ghi nhận lúc 09:00 ngày 21/10. Ngày 19/10 lúc 10:00, HS-501 được xác nhận DK-501 vào suất cuối của LHP-CSDL-08, kỳ HK1-2026; HS-502 vẫn chờ. Tại lúc đó nguồn chỉ biết HS-501 đang học. Cả hai đã đạt tiên quyết, không trùng lịch; HS-502 vẫn đang học. Danh sách lớp và một khoản phí của DK-501 đã được lập. Không có dữ kiện về quyết định thu hồi suất hay hoàn phí.

**Đầu ra:** lập hai kết luận về trạng thái HS-501 ngày 19/10 theo thông tin lúc chốt và sau 09:00 ngày 21/10; khoanh khoảng giao dịch cần rà; liệt kê tối thiểu bốn đối tượng cần đối chiếu; kết luận có thể hứa cấp ngay suất cho HS-502 hay không.

### Bài 4. Thiết kế bảng quyết định theo loại hành động

CS-M dùng HV-M/2027.1 và CT-CNTT-K2025/v2 cho HS-601 khóa 2025, không có điều khoản chuyển sang CT-CNTT-K2027/v1. HS-601 đang học đến trước 01/09/2027 và đã tốt nghiệp từ ngày đó. Chính sách giả định quy định:

- Đăng ký học lại phải đang học tại lúc chốt; HS-601 đủ điều kiện học lại học phần Cơ sở dữ liệu, đạt tiên quyết, không trùng lịch. Ngày 29/08, HS-601 và HS-602 cùng yêu cầu suất cuối LHP-CSDL-09 của kỳ HK1-2027; HS-602 cũng đủ điều kiện. Chỉ một lần đăng ký được xác nhận vào suất cuối.
- Yêu cầu đăng ký mới ngày 01/09 vẫn phải đang học, không có ngoại lệ cho hồ sơ đã tốt nghiệp.
- Phúc khảo được tiếp nhận cả với hồ sơ đã tốt nghiệp, trong 10 ngày lịch tính từ ngày liền sau ngày công bố điểm. Lần thi TH-601 thuộc lần đăng ký DK-600 có điểm công bố 02/09; HS-601 gửi yêu cầu 05/09, đủ hồ sơ.
- Đề nghị công nhận tín chỉ có thể được thẩm định sau tốt nghiệp nhưng phải đủ chứng cứ kết quả và đối sánh học phần theo chương trình áp dụng. Ngày 05/09, HS-601 nộp chứng cứ kết quả đã xác thực, nhưng chưa có kết luận đối sánh theo CT-CNTT-K2025/v2.

**Đầu ra:** thiết kế bốn dòng quyết định: tranh suất học lại 29/08, đăng ký mới 01/09, phúc khảo 05/09, công nhận tín chỉ 05/09. Với mỗi dòng, ghi đối tượng cần xét, chính sách/chương trình, kết luận có thể chốt và điều chưa được suy ra. Không chọn người thắng suất khi dữ kiện chưa có thứ tự xác nhận.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Hồ sơ / cơ sở | Ngày xét | Kết quả và căn cứ |
|---|---|---|
| HS-301 / CS-P | 30/11/2026 | Đang học, trước ranh giới 01/12 theo HV-P/2026.1 và quyết định đã xác lập |
| HS-301 / CS-P | 01/12/2026 | Tạm nghỉ, ngày đầu khoảng nghỉ được tính |
| HS-302 / CS-Q | 30/11/2026 | Đang học, thuộc khoảng từ 15/09 theo HV-Q/2026.2 |
| HS-302 / CS-Q | 01/12/2026 | Đang học, chưa có căn cứ kết thúc khoảng này |

Không dùng HS-302 cấp quyền cho HS-301 vì hai quan hệ đào tạo có cơ sở và căn cứ độc lập, dù cùng NH-080.

**Bài 2.** Đang học `[2027-01-01, 2027-01-13)`; tạm nghỉ `[2027-01-13, 2027-02-01)`; đang học từ 01/02/2027, chưa xác lập điểm kết thúc. Kết quả lần lượt: 12/01 đang học, 13/01 tạm nghỉ, 31/01 tạm nghỉ, 01/02 đang học. “Đến hết 12/01” được chuẩn hóa thành ranh giới loại trừ 13/01; phê duyệt và ghi nhận QD-R2 chưa làm thay đổi hiệu lực trước 01/02.

**Bài 3.** Theo thông tin lúc 10:00 ngày 19/10: HS-501 được coi là đang học; sau khi nhận QD-L1: ngày 19/10 thuộc tạm nghỉ, nên DK-501 không đạt điều kiện trạng thái khi đánh giá lại. Rà giao dịch từ đầu ngày 18/10 đến trước 09:00 ngày 21/10, không chỉ DK-501. Tối thiểu đối chiếu hồ sơ HS-501, lần đăng ký DK-501, sức chứa LHP-CSDL-08, hàng chờ HS-502, danh sách lớp và khoản phí liên quan. Không hứa cấp ngay suất cho HS-502 vì chưa có quyết định xử lý DK-501, chưa xác nhận suất đã được giải phóng, và người chờ vẫn phải được xét lại tại lúc chốt.

**Bài 4.**

| Hành động | Đối tượng và căn cứ | Kết luận được phép / điều chưa được suy ra |
|---|---|---|
| Học lại 29/08 | HS-601, lần đăng ký mới vào LHP-CSDL-09/HK1-2027; HV-M/2027.1, CT-CNTT-K2025/v2 | HS-601 đạt các điều kiện đã nêu tại mốc này; cần chốt suất có kiểm tra sức chứa, chỉ một trong hai yêu cầu được xác nhận. Không suy ra HS-601 chắc thắng chỉ vì đang học |
| Đăng ký mới 01/09 | Hồ sơ HS-601 và lần đăng ký mới; HV-M/2027.1, CT-CNTT-K2025/v2 | Không đạt điều kiện đang học vì đã tốt nghiệp từ 01/09; không dùng lần học lại trước đó để cấp quyền mới |
| Phúc khảo 05/09 | TH-601 của DK-600; HV-M/2027.1 | Tiếp nhận được: 05/09 trong hạn tính từ 03/09 và hồ sơ đầy đủ; tốt nghiệp không chặn quyền này. Chưa suy ra điểm sẽ thay đổi |
| Công nhận tín chỉ 05/09 | Chứng cứ kết quả và học phần cần đối sánh; HV-M/2027.1, CT-CNTT-K2025/v2 | Đưa vào thẩm định/chờ kết luận đối sánh, chưa công nhận ngay dù chứng cứ xác thực; không dùng chương trình khóa 2027 thay thế |

Mỗi lần học lại có lần đăng ký riêng; phúc khảo gắn đúng lần thi, còn công nhận tín chỉ cần căn cứ đối sánh chứ không phải trạng thái của lớp hoặc kỳ.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng chính sách giả định tại mục 8, không bổ sung quy định bên ngoài.

1. Ngày 03/09, người học hỏi đã được coi là đang học chưa. Cần trả lời gì?
2. Ngày 05/11, người xử lý hỏi “ngày 02/11 có đang học không?”. Câu hỏi cần bổ sung ngữ cảnh thời gian nào để giải thích DK-901?
3. QD-207 vẫn có hiệu lực từ 01/11, nhưng DK-901 đã có trong danh sách lớp. Có thể coi sự tồn tại của DK-901 là bằng chứng hồ sơ vẫn đang học không?
4. Hồ sơ đủ điều kiện trở lại học từ ngày 15/02/2027, quyết định đã duyệt ngày 10/02. Có thể coi hồ sơ đang học ngày 12/02 chỉ vì quyết định đã duyệt không?
5. Tại sao việc có phiên bản chính sách mới nhất không đủ để dùng nó giải thích một lần đăng ký cũ?
6. Nếu cơ sở khóa quyền đăng ký vì điều kiện tài chính, có bắt buộc chuyển hồ sơ từ đang học sang thôi học không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa bắt đầu đang học theo QD-101; ngày có hiệu lực là 05/09, không phải ngày ghi nhận 03/09.
2. Cần phân biệt trạng thái có hiệu lực theo hồ sơ hiện nay và trạng thái mà hệ thống đã biết lúc xác nhận suất ngày 02/11. Hiện nay xác định ngày đó là tạm nghỉ; tại lúc giao dịch, hệ thống chưa ghi nhận QD-207.
3. Không. Lần đăng ký là một đối tượng riêng; cần xử lý tác động của quyết định theo chính sách, giữ lịch sử thay vì dùng lần đăng ký để sửa ngược ý nghĩa trạng thái.
4. Không, nếu căn cứ chỉ xác lập trở lại học từ 15/02. Ngày duyệt không thay thế ngày có hiệu lực.
5. Phải xác định phạm vi khóa/hệ/cơ sở, hiệu lực và điều khoản chuyển tiếp. Phiên bản mới không mặc nhiên áp dụng hồi tố; cần giữ phiên bản và căn cứ mà giao dịch đã dùng để giải thích đúng lịch sử.
6. Không. Hạn chế tài chính có thể là chiều điều kiện riêng, còn kết thúc quan hệ đào tạo cần căn cứ học vụ phù hợp. Không dùng một điều kiện bị chặn để tự tạo quyết định thôi học.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết luận xác định đúng hồ sơ, cơ sở, chương trình và khóa, không chỉ mã người học.
- [ ] Ghi rõ phiên bản chính sách, phạm vi áp dụng và chương trình của khóa; trường hợp chuyển tiếp có căn cứ.
- [ ] Tách được ngày ban hành, ngày hiệu lực và thời điểm ghi nhận; quyết định tương lai không đổi trạng thái trước hạn.
- [ ] Kiểm chứng đúng ngày đầu và ranh giới cuối khoảng, không chồng khoảng trái phép hoặc tự lấp khoảng thiếu căn cứ.
- [ ] Truy xuất được cả kết luận hiệu lực hiện nay và thông tin đã biết khi giao dịch cũ diễn ra.
- [ ] Tách hồ sơ đào tạo, học phần, lớp học phần, kỳ học, lần đăng ký và lần thi trong dữ liệu và tiêu chí xét.
- [ ] Khi cấp suất từ hàng chờ, xét lại trạng thái và các điều kiện tiên quyết/lịch theo chương trình áp dụng tại mốc chốt, không vượt sức chứa.
- [ ] Quyết định nhập muộn/sửa đổi tạo danh sách tác động có căn cứ; không tự xóa đăng ký, phí, điểm hoặc lịch sử.
- [ ] Gửi lại cùng quyết định không nhân đôi khoảng trạng thái hay yêu cầu xử lý; nội dung khác được nhận diện để xác minh.
- [ ] Học lại, phúc khảo và công nhận tín chỉ được xét theo đúng đối tượng, thời hạn và chính sách riêng, không suy quyền chỉ từ nhãn hiện tại.
- [ ] Trường hợp thiếu căn cứ, quyết định xung đột hoặc dữ liệu chưa đồng bộ có kết quả chưa xác định và người/bộ phận xử lý rõ ràng.

## Tổng kết

**Điểm chốt:** “đang học” chỉ có ý nghĩa khi đi cùng đúng hồ sơ đào tạo, cơ sở, khoảng hiệu lực và căn cứ chính sách. Lịch sử ghi nhận cho biết hệ thống đã biết gì; điều kiện của từng nghiệp vụ quyết định người học được làm gì tại mốc xét tương ứng.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu các nội dung về nghỉ học tạm thời, thôi học, chuyển chương trình và công nhận tốt nghiệp để xác định căn cứ chuyển trạng thái trong phạm vi đại học. Tra theo số văn bản tại [Cổng Bộ GDĐT](https://moet.gov.vn/) hoặc [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
2. **Bộ Lao động – Thương binh và Xã hội — Thông tư 04/2022/TT-BLĐTBXH về tổ chức đào tạo trình độ trung cấp, cao đẳng theo niên chế hoặc tích lũy mô-đun/tín chỉ.** Tra cứu quy định tạm dừng, trở lại và kết thúc học trong phạm vi giáo dục nghề nghiệp để đối chiếu sự khác nhau về đối tượng áp dụng; không đưa các điều kiện này sang ca đại học một cách tự động. Tra theo số văn bản tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
3. **1EdTech — OneRoster 1.2, Rostering Service: Enrollment và AcademicSession.** Tra cứu quan hệ người học–lớp–đơn vị và các mốc bắt đầu/kết thúc của đăng ký khi trao đổi dữ liệu; đối chiếu để không nhầm enrollment vào lớp với trạng thái quan hệ đào tạo cấp chương trình. Đây là chuẩn trao đổi dữ liệu, không phải quy định xác lập quyền học vụ. Tìm theo tên chuẩn tại [1EdTech](https://www.1edtech.org/).

Các văn bản trên là điểm tra cứu theo phiên bản nêu tên, không phải tuyên bố về hiệu lực pháp lý hiện tại. Khi áp dụng thực tế, cần đối chiếu văn bản sửa đổi/thay thế, quy chế do chính cơ sở ban hành, quyết định cá biệt và điều khoản chuyển tiếp của đúng khóa; chính sách HV-CS-A/2026.1 trong bài vẫn là giả định.
