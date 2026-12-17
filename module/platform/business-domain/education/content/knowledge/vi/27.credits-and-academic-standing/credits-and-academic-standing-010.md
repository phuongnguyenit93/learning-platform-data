# Chốt ảnh chụp kết quả tại từng đợt xét học vụ

> **Trọng tâm bài học:** Chốt một ảnh chụp có thể giải trình đầy đủ ai được xét, dữ kiện nào được dùng và quyết định nào có hiệu lực tại từng đợt xét học vụ. **Nguyên tắc cốt lõi:** Giữ bất biến nội dung đã đóng băng cùng phiên bản chương trình và chính sách áp dụng cho từng khóa; điểm điều chỉnh đến muộn phải đi qua quy trình xét thay thế, không ghi đè căn cứ cũ.

## Mục tiêu học tập

- Phân biệt biên học thuật, hạn nhận dữ liệu và thời điểm phê duyệt trong một đợt xét.
- Lập danh mục dữ kiện cần giữ để tái hiện kết quả theo cơ sở đào tạo, hồ sơ theo học, chương trình/khóa và chính sách cụ thể.
- Tính và đối soát GPA, tín chỉ tích lũy khi có học lại, nhiều lần thi và học phần Đạt/Không đạt.
- Thiết kế quy tắc đóng băng, duyệt và thay thế ảnh chụp khi có sửa điểm, phúc khảo hoặc công nhận tín chỉ đến muộn.
- Kiểm chứng hiệu lực quyết định và số lần cảnh báo khi chỉ xét lại một phần phạm vi hoặc nhận lại cùng yêu cầu.

## 1. Vì sao kết quả xét học vụ phải có một ảnh chụp riêng?

Một sinh viên có thể được xét ở trạng thái học vụ bình thường vào buổi sáng, rồi xuất hiện điểm phúc khảo được duyệt vào buổi chiều. Nếu màn hình quyết định luôn lấy điểm hiện hành và tính lại, người xem ngày hôm sau sẽ không còn tái hiện được căn cứ của quyết định buổi sáng.

**Ảnh chụp kết quả xét học vụ** là tập dữ liệu được cố định cho một phạm vi và một phiên bản của đợt xét. Nó giữ lại dữ kiện được phép sử dụng, quy tắc đã áp dụng, kết quả tính toán, lý do và thông tin phê duyệt. Đây không chỉ là bản xuất bảng điểm hay một tệp PDF quyết định.

Trong quản lý đào tạo từ tuyển sinh đến tốt nghiệp, cùng hồ sơ người học sẽ đi qua nhiều lần thay đổi: chuyển chương trình, bảo lưu, trở lại học, công nhận tín chỉ, học lại, phúc khảo và xét tốt nghiệp. Ảnh chụp giúp mỗi lần xét trả lời được:

- Ai thuộc diện xét và ai bị loại khỏi phạm vi, vì sao?
- Kết quả nào đã được chốt vào thời điểm lấy dữ liệu?
- Tín chỉ và điểm trung bình được tính theo phiên bản quy định nào của cơ sở đào tạo nào?
- Trạng thái học vụ là kết quả tự tính hay đã được người có thẩm quyền quyết định?
- Quyết định cũ có còn hiệu lực không, và nếu bị thay thế thì bởi quyết định nào?

Bài học tập trung vào nghiệp vụ **tích lũy và xếp loại** trong module BUSINESS_DOMAIN_EDUCATION. Các ngưỡng điểm, tên trạng thái và số liệu bên dưới là ví dụ giả định để phân tích nghiệp vụ, không phải quy định chung áp dụng cho mọi trường.

## 2. Chốt đúng đối tượng trước khi chốt con số

### 2.1. Đơn vị được xét không nhất thiết chỉ là sinh viên

Một người có thể theo hai chương trình, đổi chương trình hoặc học ở hai cơ sở đào tạo. Vì vậy, mã sinh viên riêng lẻ thường chưa đủ để xác định một hồ sơ xét.

Phạm vi tối thiểu cần phân biệt:

| Thành phần | Ý nghĩa trong ảnh chụp |
|---|---|
| Cơ sở đào tạo | Chủ thể ban hành chính sách, quản lý dữ liệu và ra quyết định trong phạm vi được phân quyền |
| Hồ sơ theo học | Quan hệ giữa người học và một chương trình/khóa tuyển sinh cụ thể |
| Phiên bản chương trình | Căn cứ phân loại tín chỉ, yêu cầu học phần và quan hệ tương đương |
| Kỳ học | Đơn vị tổ chức thời gian; không đồng nghĩa với một đợt xét |
| Đợt xét | Hoạt động nghiệp vụ có mục đích, phạm vi, hạn lấy dữ liệu và thẩm quyền duyệt |
| Phiên bản ảnh chụp | Một lần cố định dữ liệu và kết quả trong đợt xét đó |
| Phiên bản chính sách | Bộ quy tắc được xác định là áp dụng cho hồ sơ theo học và mục đích xét |

Một kỳ có thể có đợt xét chính thức và đợt bổ sung. Một đợt xét có thể chia nhóm theo chương trình hoặc khóa tuyển sinh. Nếu một cơ sở đào tạo dùng nhiều phiên bản chính sách cho các nhóm người học, ảnh chụp phải xác định phiên bản của từng hồ sơ, không chỉ ghi một nhãn chung ở đầu báo cáo.

### 2.2. Không gộp học phần, lớp học phần, lần đăng ký và lần thi

| Khái niệm | Ví dụ | Điều phải giữ trong ảnh chụp |
|---|---|---|
| Học phần | Toán cơ sở, có mã và số tín chỉ theo phiên bản | Nhận diện nội dung đào tạo được tích lũy |
| Lớp học phần | Lớp Toán cơ sở mở trong kỳ 2026-2 | Nơi tổ chức dạy học, không phải một loại tín chỉ mới |
| Lần đăng ký | Sinh viên đăng ký học lại Toán cơ sở trong kỳ 2026-2 | Phân biệt lần học trước và lần học lại |
| Lần thi | Thi lần 1, thi lại hoặc thi bổ sung của cùng lần đăng ký | Căn cứ hình thành kết quả cuối của lần đăng ký |
| Kết quả lần đăng ký | Điểm đã được công nhận sau các thành phần và lần thi hợp lệ | Đầu vào của quy tắc chọn kết quả học phần |
| Kết quả được chọn để tích lũy | Kết quả được chính sách lựa chọn giữa các lần đăng ký | Căn cứ tính tín chỉ đạt và GPA tích lũy |

Hai lần thi của cùng lần đăng ký không được biến thành hai lần tích lũy tín chỉ. Hai lần đăng ký cùng học phần cũng không mặc nhiên làm tăng gấp đôi tín chỉ đạt. Ngược lại, việc chọn một kết quả để tính GPA không cho phép xóa các lần đăng ký hay lần thi còn lại khỏi lịch sử.

Một lớp học phần ghép nhiều chương trình có thể dùng cùng kết quả gốc, nhưng việc kết quả đó đáp ứng yêu cầu nào và được tính ra sao phải theo hồ sơ theo học tương ứng.

## 3. Ba mốc thời gian cần tách biệt

### 3.1. Biên học thuật, hạn nhận dữ liệu và thời điểm phê duyệt

Không nên dùng một trường “ngày chốt” để đại diện cho mọi ý nghĩa.

1. **Biên học thuật:** giới hạn kỳ hoặc khoảng học tập được xét. Ví dụ: tính các kết quả thuộc kỳ 2026-2 và phần tích lũy đến hết kỳ đó.
2. **Hạn nhận dữ liệu:** thời điểm giới hạn những dữ kiện đã được hệ thống ghi nhận và được duyệt hợp lệ để sử dụng.
3. **Thời điểm đóng băng/phê duyệt:** lúc ảnh chụp được cố định hoặc người có thẩm quyền xác nhận kết quả.

Một điểm có thể thuộc kỳ đang xét nhưng chỉ được phê duyệt sau hạn nhận dữ liệu. Nó không được tự động xuất hiện trong ảnh chụp cũ chỉ vì ngày học hoặc ngày thi nằm trước biên học thuật.

Phải quy định rõ hạn là “trước thời điểm T” hay “đến và bao gồm T”, dùng múi giờ nào, và sự kiện nào chứng minh đã đủ điều kiện: nhập điểm, ký duyệt bảng điểm hay công bố kết quả. Không thể mặc định các trạng thái đó tương đương nhau.

### 3.2. Thời gian hiệu lực khác thời gian biết được thông tin

Đối với một kết quả điều chỉnh, cần trả lời hai câu hỏi độc lập:

- Điều chỉnh có hiệu lực đối với kỳ/lần đăng ký nào?
- Cơ sở đào tạo ghi nhận và phê duyệt điều chỉnh vào lúc nào?

Ví dụ, một quyết định sửa điểm được duyệt ngày 10/06 nhưng có hiệu lực đối với kết quả kỳ kết thúc ngày 31/05. Việc hiệu lực thuộc kỳ cũ không chứng minh rằng tổ xét đã biết điều chỉnh trước hạn 12:00 ngày 10/06.

Do đó, điều kiện lấy dữ liệu cần diễn đạt đủ cả hai chiều, chẳng hạn:

> Lấy các kết quả thuộc phạm vi học thuật của đợt xét, với phiên bản đã được phê duyệt và hệ thống ghi nhận trước hoặc đúng hạn nhận dữ liệu của phiên bản ảnh chụp.

Nếu hệ thống nguồn cho phép ghi lùi ngày hiệu lực nhưng không lưu lịch sử phiên bản, ảnh chụp phải giữ được nội dung nguồn đã dùng. Chỉ giữ đường dẫn tới bản ghi hiện hành sẽ không đủ để tái hiện quyết định.

### 3.3. “Chốt xong” không có nghĩa mọi dữ liệu nguồn đã kết thúc

Trước khi đóng băng cần phân loại rõ các trường hợp:

| Trường hợp | Cách xử lý cần được chính sách của cơ sở đào tạo xác định |
|---|---|
| Điểm đã duyệt đầy đủ | Đủ điều kiện đưa vào phép tính nếu thuộc phạm vi |
| Điểm tạm, chưa duyệt | Chặn xét hoặc loại khỏi phép tính kèm cờ chưa hoàn tất |
| Vắng thi, hoãn thi, chưa hoàn thành | Không tự quy thành điểm 0 nếu chưa có quy định tương ứng |
| Đăng ký đã hủy/rút học phần | Áp dụng quy tắc của loại hủy/rút và thời điểm phát sinh |
| Hồ sơ công nhận tín chỉ đang chờ duyệt | Không coi là đã được công nhận |
| Dữ liệu có tranh chấp chưa được giải quyết | Chặn hoặc giữ diện chờ theo quy trình có thẩm quyền |

Một con số GPA có thể tính được nhưng quyết định học vụ vẫn chưa đủ điều kiện ban hành. Ảnh chụp cần lưu cả mức độ đầy đủ và các ngoại lệ, không chỉ lưu số cuối cùng.

## 4. Phiên bản chính sách là một phần của kết quả

### 4.1. Không lấy “quy định mới nhất” một cách máy móc

Bộ quy tắc phải gắn với **cơ sở đào tạo, nhóm áp dụng và phiên bản chính sách**. Tùy quy định của cơ sở đào tạo, nhóm áp dụng có thể dựa vào khóa tuyển sinh, loại chương trình, bậc đào tạo, hình thức đào tạo hoặc điều khoản chuyển tiếp.

Hồ sơ xét cần lưu:

- Định danh và phiên bản chính sách, quyết định ban hành và khoảng hiệu lực.
- Căn cứ chọn chính sách cho hồ sơ theo học này.
- Phiên bản chương trình, danh mục học phần và quy tắc tương đương đã dùng.
- Quy tắc xử lý các lần học lại, cải thiện, thi lại và công nhận tín chỉ.
- Cách tính GPA kỳ, GPA tích lũy, tín chỉ đạt và các chỉ tiêu phụ thuộc.
- Độ chính xác tính toán, cách làm tròn và giá trị dùng để so ngưỡng.
- Quy tắc xác định trạng thái học vụ, ngoại lệ và thẩm quyền quyết định.
- Các quy định chuyển tiếp nếu chính sách đổi trong quá trình đào tạo.

Việc triển khai sửa lỗi tính toán không nhất thiết tạo một chính sách học vụ mới. Tuy nhiên, ảnh chụp vẫn cần nhận diện phiên bản bộ tính đã dùng để phân biệt lỗi triển khai với thay đổi quy định.

### 4.2. Các chỉ tiêu không dùng chung một tập đầu vào một cách mặc định

| Chỉ tiêu | Câu hỏi cần chốt |
|---|---|
| Tín chỉ đăng ký trong kỳ | Tính theo trạng thái đăng ký nào, có loại rút học phần không? |
| Tín chỉ đạt trong kỳ | Xác định “đạt” từ kết quả cuối của lần đăng ký nào? |
| Tín chỉ tích lũy | Kết quả nào được công nhận cho học phần/nhóm tương đương, có chống đếm trùng không? |
| GPA kỳ | Những lần đăng ký nào nằm trong mẫu số và tử số của kỳ? |
| GPA tích lũy | Cách thay thế hoặc giữ kết quả khi học lại/cải thiện là gì? |
| Số lần cảnh báo | Tính theo kỳ, theo đợt xét hay theo quyết định có hiệu lực? |
| Xếp loại/trạng thái học vụ | Phụ thuộc những ngưỡng, ngoại lệ và lịch sử nào? |

Học phần chỉ đánh giá Đạt/Không đạt có thể đóng góp tín chỉ tích lũy nhưng không tham gia GPA. Điểm không đạt có thể tham gia mẫu số GPA dù chưa tạo tín chỉ tích lũy. Tín chỉ được công nhận từ nơi khác có thể được tính tích lũy nhưng có cách xử lý điểm riêng.

Đây đều là lựa chọn nghiệp vụ phải được xác nhận theo chính sách cụ thể, không phải hằng số chung của ngành giáo dục.

### 4.3. Lưu căn cứ, không chỉ lưu tổng

Đối với mỗi chỉ tiêu, nên truy được đến các dòng đóng góp:

- Kết quả nguồn và phiên bản của kết quả.
- Học phần, lớp học phần, kỳ, lần đăng ký, và kết quả thi được dùng để hình thành điểm cuối.
- Số tín chỉ có hiệu lực cho lần đăng ký đó; không tự thay bằng số tín chỉ hiện hành của học phần.
- Điểm chữ/điểm số gốc và giá trị quy đổi được dùng.
- Cờ tính tín chỉ, cờ tính GPA và lý do bao gồm/loại.
- Lần đăng ký được chọn, lần bị thay thế và quy tắc chọn.
- Nhóm tương đương hoặc học phần thay thế nếu có.
- Hồ sơ công nhận tín chỉ và phạm vi chương trình mà việc công nhận có hiệu lực.

Với học phần thay thế, hệ thống cần chống đếm trùng theo nhóm được chính sách công nhận, không chỉ so mã học phần. Với hai chương trình song song, không được tự chia sẻ kết quả hoặc chuyển tín chỉ sang hồ sơ kia khi chưa có căn cứ công nhận phù hợp.

## 5. Một ảnh chụp cần giữ những gì?

### 5.1. Phần đầu của ảnh chụp

| Nhóm | Nội dung cần giữ |
|---|---|
| Nhận diện | Mã đợt xét, mã ảnh chụp, số phiên bản, cơ sở đào tạo, loại xét |
| Phạm vi | Kỳ, chương trình/khóa, điều kiện chọn người học và danh sách thực tế đã chọn |
| Thời gian | Biên học thuật, hạn nhận dữ liệu, múi giờ, thời điểm đóng băng |
| Quy tắc | Chính sách áp dụng, phiên bản chương trình và bộ tính |
| Nguồn | Phiên bản trích xuất, định danh các kết quả và các phê duyệt đã sử dụng |
| Kiểm soát | Số hồ sơ dự kiến, đã xử lý, bị chặn, loại khỏi phạm vi và nguyên nhân |
| Hiệu lực | Trạng thái, người đóng băng, người phê duyệt, căn cứ quyết định |
| Quan hệ phiên bản | Ảnh chụp tiền nhiệm, lý do thay thế/hủy và quyết định liên quan |

Danh sách người học thực tế cần được cố định. Một câu truy vấn kiểu “tất cả sinh viên đang học của khóa X” không đủ, vì trạng thái đang học có thể thay đổi sau khi xét.

### 5.2. Phần kết quả theo hồ sơ theo học

Mỗi dòng người học phải có:

1. Trạng thái đủ điều kiện xét và các vấn đề còn treo.
2. Tín chỉ và điểm theo từng chỉ tiêu, gồm giá trị chưa làm tròn khi cần.
3. Các đầu vào lịch sử ảnh hưởng đến quyết định, như quyết định cảnh báo trước đó.
4. Kết quả áp dụng quy tắc và mã lý do.
5. Đề xuất xử lý tự động, nếu có.
6. Quyết định được duyệt và căn cứ ngoại lệ nếu khác đề xuất.
7. Liên kết đến chi tiết đóng góp và các phiên bản nguồn đã được giữ cố định.

Cần phân biệt **kết quả tính** với **quyết định nghiệp vụ**. Ví dụ, một quy tắc đưa ra đề xuất cảnh báo nhưng hồ sơ đang được xem xét ngoại lệ theo thẩm quyền. Không được sửa GPA để biến đề xuất thành quyết định mong muốn.

Không nhất thiết sao chép toàn bộ hồ sơ cá nhân vào ảnh chụp. Chỉ giữ dữ liệu cần cho xét và giải trình; các giấy tờ nhạy cảm có thể được tham chiếu đến phiên bản được bảo quản, với quyền truy cập hẹp hơn.

### 5.3. Phần nguồn phải tái hiện được

Có thể dùng bản sao dữ liệu hoặc tham chiếu đến kho phiên bản bất biến. Điều quan trọng là về sau vẫn khôi phục được đúng nội dung đã dùng.

Một mã kiểm tra nội dung giúp phát hiện thay đổi, nhưng mã kiểm tra không thay thế dữ liệu gốc. Tương tự, giữ tệp xuất tổng hợp mà bỏ chi tiết lựa chọn điểm học lại sẽ không đủ để giải thích một GPA.

## 6. Vòng đời của một đợt xét

### 6.1. Chuẩn bị phạm vi

Bộ phận đào tạo xác định mục đích xét, kỳ, nhóm người học, chính sách, hạn nhận dữ liệu và thẩm quyền. Các tình trạng như chuyển chương trình, thôi học, bảo lưu hoặc trở lại học cần được xét theo mốc hiệu lực được quy định.

Danh sách bị loại phải có lý do. Nếu một sinh viên không xuất hiện trong kết quả, người kiểm tra phải phân biệt được “không thuộc diện xét”, “thiếu dữ liệu nên bị chặn” và “xử lý bị bỏ sót”.

### 6.2. Lập bản nháp trên một tập nguồn nhất quán

Bản nháp có thể chạy lại để phát hiện thiếu điểm, sai tín chỉ, lỗi học phần tương đương hoặc thiếu quyết định công nhận. Mỗi lần tính nháp cần có mốc dữ liệu rõ ràng.

Không lấy điểm cho một nửa sinh viên lúc 09:00 rồi lấy phần còn lại lúc 11:00 trên nguồn đang thay đổi mà vẫn tuyên bố cùng một ảnh chụp. Cần một phiên bản trích xuất nhất quán hoặc cơ chế đọc lại dữ liệu theo cùng hạn nhận và lịch sử phiên bản.

### 6.3. Đối soát trước khi đóng băng

Các kiểm tra có ý nghĩa học vụ gồm:

- Tổng số hồ sơ thuộc phạm vi bằng số đã xét cộng số bị chặn theo cách phân nhóm đã công bố.
- Không trùng hồ sơ theo học trong cùng phạm vi.
- Không thiếu phiên bản chính sách hoặc chương trình.
- Không lấy điểm chưa được duyệt như điểm chính thức.
- Không nhân đôi tín chỉ do nhiều lần thi, học lại hoặc mã học phần tương đương.
- Tử số, mẫu số GPA khớp với chi tiết đóng góp.
- Hồ sơ gần ngưỡng và hồ sơ có ngoại lệ được kiểm tra trên giá trị so ngưỡng đúng quy định.
- Lịch sử cảnh báo đến từ quyết định còn hiệu lực, không phải mọi lần chạy nháp.

Đối soát không có nghĩa tự sửa nguồn trong ảnh chụp. Lỗi điểm hoặc hồ sơ đào tạo phải được xử lý qua quy trình nguồn có thẩm quyền, rồi lập lại bản nháp từ dữ liệu hợp lệ.

### 6.4. Đóng băng, phê duyệt và thông báo

Một vòng đời tham khảo:

```mermaid
flowchart TD
    A["Xác định phạm vi, chương trình và chính sách"] --> B["Lập nháp từ nguồn có phiên bản"]
    B --> C{"Đối soát đạt?"}
    C -->|Chưa đạt| D["Xử lý nguồn theo thẩm quyền"]
    D --> B
    C -->|Đạt| E["Đóng băng phiên bản cụ thể"]
    E --> F{"Người có thẩm quyền duyệt?"}
    F -->|Từ chối| G["Ghi lý do, giữ bản bị từ chối"]
    G --> B
    F -->|Chấp thuận| H["Ghi quyết định và thông báo"]
    H --> I{"Có căn cứ xét lại?"}
    I -->|Có và được phép| J["Mở phiên bản thay thế với hạn nhận mới"]
    J --> B
    I -->|Không| K["Giữ quyết định hiện hành"]
```

Mũi tên quay về lập nháp luôn là một bản nháp mới nếu nội dung cũ đã đóng băng. Bản bị từ chối hoặc bản đang có hiệu lực vẫn được giữ nguyên để đối chiếu; bản thay thế chỉ có hiệu lực sau khi được duyệt đúng phạm vi.

- **Nháp:** có thể thay đổi nhưng chưa được dùng như quyết định chính thức.
- **Đóng băng:** tập dữ liệu và kết quả không được sửa tại chỗ; chờ duyệt.
- **Phê duyệt:** người có thẩm quyền xác nhận đúng phiên bản và phạm vi.
- **Thông báo:** lưu việc truyền đạt quyết định, thời điểm và đối tượng nhận.
- **Bị thay thế/bị hủy:** giữ nguyên lịch sử và căn cứ thay đổi hiệu lực.

Tên trạng thái có thể khác giữa các cơ sở đào tạo. Nếu quy trình cho phép phê duyệt từng nhóm, phải lưu rõ nhóm nào đã duyệt; không được gán toàn bộ đợt là đã duyệt khi còn nhóm chờ xử lý.

Phê duyệt phải gắn với mã phiên bản cụ thể, không gắn mơ hồ với “bản mới nhất”. Nếu nội dung đã thay đổi sau khi người duyệt kiểm tra, phê duyệt cũ không được tự chuyển sang nội dung mới.

## 7. Sản phẩm mẫu: điểm điều chỉnh đến sau hạn nhận dữ liệu

### 7.1. Bối cảnh và chính sách giả định

Cơ sở đào tạo **ĐT-A** xét kết thúc kỳ **2026-2** cho hồ sơ theo học **SV-028 / CT-CNTT-v3 / khóa 2026**.

Phiên bản chính sách **HV-2027.1** của ĐT-A được giả định áp dụng cho hồ sơ này:

- Điểm số dùng thang 4; học phần có điểm từ 1,0 trở lên được coi là đạt.
- GPA kỳ dùng các lần đăng ký có điểm số trong kỳ; Đạt/Không đạt không tham gia GPA.
- GPA tích lũy chọn kết quả điểm số cao nhất giữa các lần đăng ký cùng học phần.
- Một học phần chỉ được tính tín chỉ tích lũy một lần.
- Điểm 0 của lần đăng ký không đạt vẫn thuộc mẫu số GPA cho đến khi được kết quả cao hơn thay thế theo quy tắc trên.
- Tín chỉ của học phần Đạt/Không đạt được tích lũy khi đạt, nhưng không vào GPA.
- Trạng thái “Bình thường” khi cả GPA kỳ và GPA tích lũy đều từ 2,00 trở lên; nếu một trong hai dưới 2,00 thì đề xuất “Cảnh báo”.
- So ngưỡng bằng giá trị chưa làm tròn; hiển thị GPA với hai chữ số thập phân.
- Không có ngoại lệ, không có dữ liệu chờ và không áp dụng thêm điều kiện lịch sử trong ví dụ này.

Các quy tắc này chỉ phục vụ tình huống, không đại diện cho mọi chính sách học vụ hoặc các hệ quả như buộc thôi học.

Ảnh chụp **AS-2026-2-v1** có biên học thuật đến hết kỳ ngày **31/05/2027**, hạn nhận dữ liệu là **12:00 ngày 10/06/2027, UTC+07:00**, bao gồm các phê duyệt đã được ghi nhận đến đúng thời điểm đó.

### 7.2. Dữ liệu trước kỳ đang xét

| Học phần | Tín chỉ | Điểm số được chọn trước kỳ | Đóng góp điểm × tín chỉ | Tín chỉ đã đạt |
|---|---:|---:|---:|---:|
| CS101 | 3 | 2,0 | 6,0 | 3 |
| MATH101 | 3 | 0,0 | 0,0 | 0 |
| ENG101 | 2 | 3,0 | 6,0 | 2 |
| GEN101 | 2 | 4,0 | 8,0 | 2 |
| Tổng | 10 | | 20,0 | 7 |

GPA trước kỳ là 20 / 10 = 2,00. Lần đăng ký cũ của MATH101 vẫn có trong lịch sử dù sinh viên chưa tích lũy được tín chỉ của học phần đó.

### 7.3. Dữ liệu kỳ 2026-2 đủ điều kiện tại hạn của v1

| Học phần | Lần đăng ký | Lớp học phần | Tín chỉ | Kết quả cuối đã duyệt |
|---|---|---|---:|---|
| MATH101 | R-MATH-02 | MATH-K262-B | 3 | 2,5 |
| CS102 | R-CS102-01 | CS102-K262-A | 3 | 3,0 |
| PHY101 | R-PHY101-01 | PHY-K262-C | 2 | 1,0 |
| PE101 | R-PE101-01 | PE-K262-D | 1 | Đạt, không tính GPA |

R-MATH-02 có hai lần thi. Lần thi thứ nhất không đạt; lần thi thứ hai tạo kết quả cuối 2,5 đã được phê duyệt. Ảnh chụp giữ căn cứ của hai lần thi nhưng dùng **một kết quả cuối của R-MATH-02**, không cộng thêm 3 tín chỉ cho mỗi lần thi.

Tại hạn nhận dữ liệu của v1:

    GPA kỳ = (3 × 2,5 + 3 × 3,0 + 2 × 1,0) / (3 + 3 + 2)
           = 18,5 / 8
           = 2,3125 → hiển thị 2,31

Tín chỉ đạt trong kỳ là 3 + 3 + 2 + 1 = **9**.

Đối với tích lũy, MATH101 có kết quả 2,5 thay thế kết quả 0,0 trong phép tính GPA. Thay thế trong phép tính không có nghĩa xóa lần đăng ký cũ:

    Tử số tích lũy = 20,0 − 0,0 + 18,5 = 38,5
    Mẫu số tích lũy = 10 − 3 + 8 = 15
    GPA tích lũy = 38,5 / 15 = 2,566666… → hiển thị 2,57
    Tín chỉ tích lũy = 7 + 3 + 3 + 2 + 1 = 16

PE101 tạo 1 tín chỉ tích lũy nhưng không làm mẫu số GPA tăng từ 15 lên 16. Đề xuất trạng thái của v1 là **Bình thường**.

### 7.4. Điều chỉnh sau hạn và phiên bản thay thế

Lúc **13:10 ngày 10/06/2027**, hệ thống ghi nhận phê duyệt sửa kết quả cuối CS102 từ 3,0 thành 0,0 do phát hiện sai sót. Điều chỉnh có hiệu lực với lần đăng ký R-CS102-01 của kỳ 2026-2.

Không được tự thay điểm trong AS-2026-2-v1: phê duyệt này đến sau hạn 12:00. Phải giữ được hai sự thật:

- Tại hạn của v1, phiên bản kết quả 3,0 là dữ kiện đủ điều kiện đã được biết và sử dụng.
- Sau đó xuất hiện một phiên bản điều chỉnh làm thay đổi kết quả cần xét.

Giả sử quy trình ĐT-A cho phép xét thay thế, người có thẩm quyền mở **AS-2026-2-v2** với cùng biên học thuật nhưng hạn nhận dữ liệu mới là **12:00 ngày 11/06/2027, UTC+07:00**. Không âm thầm kéo dài hạn nhận của v1.

Trong v2:

    GPA kỳ = (7,5 + 0,0 + 2,0) / 8
           = 9,5 / 8
           = 1,1875 → hiển thị 1,19

    GPA tích lũy = (20,0 − 0,0 + 9,5) / (10 − 3 + 8)
                = 29,5 / 15
                = 1,966666… → hiển thị 1,97

    Tín chỉ đạt trong kỳ = 3 + 0 + 2 + 1 = 6
    Tín chỉ tích lũy = 7 + 3 + 0 + 2 + 1 = 13

| Chỉ tiêu | AS-2026-2-v1 | AS-2026-2-v2 |
|---|---:|---:|
| GPA kỳ hiển thị | 2,31 | 1,19 |
| GPA tích lũy hiển thị | 2,57 | 1,97 |
| Tín chỉ đạt trong kỳ | 9 | 6 |
| Tín chỉ tích lũy | 16 | 13 |
| Đề xuất trạng thái | Bình thường | Cảnh báo |
| Điểm CS102 được dùng | 3,0 | 0,0 |

Sau khi v2 được phê duyệt thay thế, v1 vẫn được bảo quản, nhưng được đánh dấu không còn là căn cứ hiện hành cho phạm vi đã bị thay thế. Việc thay thế quyết định và thông báo lại phải theo thẩm quyền của ĐT-A, không phải hệ quả tự động chỉ từ việc tính ra GPA mới.

### 7.5. Hồ sơ chốt và tiêu chí nghiệm thu đầu-cuối

Sản phẩm bàn giao của tình huống là **hai hồ sơ chốt có quan hệ thay thế**, gồm bảng chỉ tiêu ở mục 7.4, chi tiết đóng góp ở mục 7.2–7.3 và bảng căn cứ sau. Các mã trong bảng là định danh của tình huống giả định, không phải mã chứng từ thật.

| Thuộc tính bắt buộc | Hồ sơ v1 | Hồ sơ v2 |
|---|---|---|
| Cơ sở và hồ sơ theo học | ĐT-A; SV-028; CT-CNTT-v3; khóa 2026 | Giữ cùng phạm vi |
| Chính sách áp dụng | HV-2027.1 theo khóa/chương trình đã nêu | HV-2027.1, không phải đổi chính sách |
| Phiên bản ảnh chụp | AS-2026-2-v1 | AS-2026-2-v2, tiền nhiệm là v1 |
| Biên học thuật | Hết ngày 31/05/2027 của kỳ 2026-2 | Giữ nguyên biên học thuật |
| Hạn nhận, bao gồm thời điểm bằng hạn | 10/06/2027 12:00, UTC+07:00 | 11/06/2027 12:00, UTC+07:00 |
| Nguồn CS102 của R-CS102-01 | Phiên bản 3,0 đủ điều kiện tại hạn v1 | Phiên bản 0,0; phê duyệt được ghi nhận 10/06 lúc 13:10 |
| Chi tiết chọn điểm học lại | MATH101 cũ 0,0 bị thay trong GPA bởi R-MATH-02 2,5; giữ lịch sử cả hai lần đăng ký | Giữ cùng cách chọn |
| Kết quả tính và đề xuất | GPA kỳ 18,5/8; tích lũy 38,5/15; 16 tín chỉ; Bình thường | GPA kỳ 9,5/8; tích lũy 29,5/15; 13 tín chỉ; Cảnh báo |
| Điều kiện có hiệu lực | Quyết định duyệt phải tham chiếu đúng v1 và hồ sơ này | Quyết định duyệt thay thế phải tham chiếu v2, v1 và phạm vi SV-028 |
| Dấu vết phải lưu khi thực hiện | Người/thời điểm đóng băng, phiên bản bộ tính và nguồn, người/thời điểm duyệt, thông báo | Cùng các dấu vết đó, thêm lý do sửa điểm và thông báo thay thế |

Không tự điền người duyệt, mã quyết định hoặc thời điểm thông báo khi quy trình chưa thực hiện. Hồ sơ nháp có thể đã đủ các con số nhưng vẫn chưa là quyết định có hiệu lực.

| Ca nghiệm thu | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| Chốt v1 | Với dữ kiện đủ điều kiện đến 10/06 lúc 12:00, đóng băng v1 | Giữ điểm CS102 3,0; tính ra bộ chỉ tiêu v1; còn tái hiện được sau khi nguồn đổi |
| Điều chỉnh đến muộn | Ghi nhận phê duyệt CS102 0,0 lúc 13:10 | V1 không đổi; tạo việc cần xét lại theo quy trình, chưa tự phát sinh quyết định Cảnh báo |
| Mở và duyệt v2 | Người có thẩm quyền cho xét thay thế với hạn nhận mới, đối soát và duyệt v2 | Bộ chỉ tiêu v2 khớp; quyết định v2 thay v1 cho SV-028; lưu cả lịch sử và thông báo |
| Nhận lại yêu cầu | Gửi lại đúng yêu cầu duyệt v2 với cùng mã nhận diện | Trả kết quả duyệt đã có; không thêm quyết định hoặc nhân lần cảnh báo |

Ba lựa chọn thiết kế quan trọng:

1. **Giữ hai chiều thời gian:** cùng biên học thuật nhưng khác hạn nhận giúp giải thích hợp lệ vì sao CS102 có hai phiên bản; không phải v1 tính sai trên dữ kiện nó được phép dùng.
2. **Giữ kết quả theo lần đăng ký trước khi chọn để tích lũy:** hai lần thi của R-MATH-02 chỉ tạo một kết quả cuối 2,5; cách này ngăn cộng 6 tín chỉ cho học phần 3 tín chỉ.
3. **Tách kết quả tính khỏi quyết định hiệu lực:** v2 có đề xuất Cảnh báo chưa đủ để tự thu hồi quyết định v1; cần duyệt thay thế và thông báo đúng thẩm quyền của ĐT-A.

**Trường hợp biên:** Nếu phê duyệt và ghi nhận điều chỉnh đều hoàn tất đúng 12:00 của v1, quy tắc “đến và bao gồm hạn” cho phép dùng phiên bản mới ngay trong v1 trước đóng băng. Nếu chỉ ký duyệt trước hạn nhưng hệ thống ghi nhận sau hạn, nó vẫn chưa đủ điều kiện của v1 theo quy tắc tình huống. Với phúc khảo, chỉ có đơn đề nghị mà chưa có kết quả duyệt không được thay điểm; với công nhận tín chỉ, phải giữ cả phiên bản quyết định và phạm vi CT-CNTT-v3 được công nhận.

## 8. Dữ liệu muộn, sai dữ liệu và thay đổi quy định không phải cùng một loại việc

### 8.1. Dữ liệu đến muộn

Ví dụ: bảng điểm đã được duyệt sau hạn; quyết định công nhận tín chỉ hoàn thành sau đợt chính. Chính sách có thể cho xét ở đợt bổ sung, hoặc cho tạo phiên bản thay thế.

Cần ghi rõ cơ chế được chọn. Không được vừa tuyên bố “tái hiện dữ kiện tại hạn cũ” vừa đưa dữ liệu chỉ được biết sau hạn đó mà không công bố một chiều thời gian mới.

### 8.2. Sai dữ liệu nguồn

Ví dụ: điểm cuối của một lần đăng ký bị nhập sai. Quy trình điều chỉnh phải tạo dấu vết ai sửa, căn cứ nào, thời điểm duyệt và phiên bản bị thay thế. Ảnh chụp mới tham chiếu phiên bản nguồn đã điều chỉnh.

Không sửa riêng tổng GPA trong ảnh chụp để “khớp” với bảng điểm mà không có chi tiết nguồn tương ứng.

### 8.3. Sai cách tính

Ví dụ: bộ tính cộng hai lần tín chỉ của một học phần vì nhầm lần thi với lần đăng ký. Có thể phải xét lại nhiều hồ sơ dù dữ liệu điểm không thay đổi.

Phải xác định phạm vi ảnh hưởng, phiên bản bộ tính lỗi, phiên bản đã sửa và các quyết định liên quan. Giữ nguyên dấu vết của phiên bản cũ để giải thích vì sao quyết định trước đây khác.

### 8.4. Thay đổi chính sách

Quy định mới không tự động làm sai mọi ảnh chụp cũ. Trước hết cần xác định điều khoản hiệu lực và chuyển tiếp của cơ sở đào tạo.

Nếu có yêu cầu áp dụng lại cho một nhóm hồ sơ, ảnh chụp mới phải chỉ ra chính sách mới và căn cứ xét lại. Không gắn cùng một mã phiên bản cho hai bộ quy tắc khác nhau.

### 8.5. Điều chỉnh một hồ sơ hay toàn đợt?

Không phải thay đổi nào cũng cần tính lại toàn bộ người học. Tuy nhiên, nếu xét lại một phần, phải giữ được ranh giới hiệu lực:

- Phiên bản nào còn hiệu lực với nhóm không bị thay đổi?
- Phiên bản nào thay thế quyết định của hồ sơ bị điều chỉnh?
- Báo cáo tổng hợp hiện hành đã kết hợp đúng các phần còn hiệu lực chưa?
- Các chỉ tiêu phụ thuộc, như số lần cảnh báo, có bị tính thêm do phiên bản thay thế không?

Một quyết định được thay thế không được tính thành một lần cảnh báo mới chỉ vì đã phát sinh thêm phiên bản kỹ thuật.

## 9. Những ràng buộc bảo vệ tính nhất quán

### 9.1. Cùng dữ liệu và quy tắc phải tái hiện được cùng kết quả

Khi giữ nguyên phạm vi, đầu vào, chính sách, phiên bản chương trình và bộ tính, việc tính lại phải cho cùng chi tiết đóng góp và quyết định đề xuất. Khác biệt phải truy được đến một thay đổi có tên, không phải do màn hình đang lấy dữ liệu mới.

Cần phân biệt:

- **Tái hiện:** kiểm tra lại ảnh chụp cũ bằng đúng dữ liệu đã giữ.
- **Tính thử hiện tại:** xem điều gì sẽ thay đổi nếu dùng nguồn hiện hành.
- **Xét thay thế:** tạo một phiên bản nghiệp vụ mới với thẩm quyền và hiệu lực rõ ràng.

### 9.2. Không tạo hai ảnh chụp chính thức do gửi lại cùng yêu cầu

Nếu thao tác đóng băng hoặc phê duyệt bị gửi lại vì mất kết nối, hệ thống cần nhận diện đó là cùng một yêu cầu, trả về kết quả đã có hoặc báo trạng thái đang xử lý. Không tạo thêm một quyết định và không nhân số lần cảnh báo.

Khóa nhận diện phải tính đến cơ sở đào tạo, đợt xét, phạm vi và phiên bản. Một yêu cầu tính nháp mới không được nhầm là bản chính thức đã duyệt.

### 9.3. Bất biến nội dung không có nghĩa bất biến mọi siêu dữ liệu

Sau khi đóng băng, điểm nguồn được dùng, quy tắc, danh sách đối tượng và kết quả không được sửa tại chỗ. Tuy nhiên, có thể phát sinh thêm sự kiện phê duyệt, thông báo, thay thế hoặc hủy theo quy trình.

Các sự kiện đó phải được ghi nối tiếp với thời điểm và người thực hiện. Không xóa dấu vết rằng phiên bản từng được duyệt và từng được thông báo.

### 9.4. Báo cáo phải nói rõ đang hiển thị loại nào

Một báo cáo cần thể hiện ít nhất cơ sở đào tạo, kỳ/đợt, phiên bản, hạn nhận dữ liệu và trạng thái phê duyệt. Nhãn “kết quả mới nhất” thiếu các thông tin này dễ làm người dùng nhầm bản nháp với quyết định chính thức.

Bảng điểm hiện hành, ảnh chụp của đợt cũ và quyết định đang có hiệu lực có thể khác nhau một cách hợp lệ. Giao diện cần giải thích sự khác biệt thay vì cố ép mọi màn hình về cùng một con số.

## 10. Sử dụng kết quả ở các nghiệp vụ phía sau

Ảnh chụp xét học vụ có thể được dùng cho đăng ký học kỳ sau, theo dõi tiến độ hoặc chuẩn bị hồ sơ xét tốt nghiệp. Mỗi nơi sử dụng phải biết mình cần:

- Quyết định có hiệu lực gần nhất cho hồ sơ nào.
- Kết quả của một đợt lịch sử cụ thể.
- Hay dữ liệu hiện hành để tính thử một mục tiêu khác.

Không lấy trạng thái học vụ “Bình thường” làm bằng chứng người học đã đủ điều kiện tốt nghiệp. Xét tốt nghiệp có thể cần kiểm tra đầy đủ chương trình, điều kiện đầu ra, các nghĩa vụ và chính sách khác.

Tương tự, quy tắc xét học bổng hoặc cho phép đăng ký học phần có thể không trùng với quy tắc xếp loại học vụ. Nếu tái sử dụng chỉ tiêu từ ảnh chụp, phải xác nhận định nghĩa của chỉ tiêu và phạm vi thời gian phù hợp.

Khi kiểm điều kiện tiên quyết cho kỳ sau, bộ phận đăng ký phải đối chiếu kết quả được công nhận với chương trình áp dụng cho đúng khóa, chẳng hạn CT-CNTT-v3/khóa 2026, và quy định rõ dùng quyết định ở đợt nào. Ảnh chụp xét học vụ không giữ chỗ trong lớp học phần: trùng lịch phải kiểm theo lịch lớp của kỳ đăng ký; tranh suất cuối và chuyển từ danh sách chờ phải kiểm lại sức chứa, điều kiện đủ và ưu tiên tại thời điểm cấp chỗ. Không dùng nhãn “Bình thường” hoặc số chỗ còn ở đợt chốt cũ để bỏ qua các kiểm tra đó.

Khi một ảnh chụp bị thay thế, nghiệp vụ phía sau cần được thông báo đúng phạm vi ảnh hưởng. Tính lại GPA không đồng nghĩa tự động thu hồi học bổng, hủy đăng ký hay thay quyết định tốt nghiệp; mỗi hành động cần quy trình và thẩm quyền riêng của cơ sở đào tạo.

## 11. Câu hỏi để hoàn thiện quy định chốt tại một cơ sở đào tạo

1. Đợt xét dùng kỳ học nào, tính đến biên học thuật nào và hạn nhận dữ liệu nào?
2. “Điểm chính thức” được chứng minh bằng sự kiện duyệt nào?
3. Hồ sơ chuyển chương trình hoặc học hai chương trình thuộc phạm vi nào?
4. Chính sách được chọn theo khóa tuyển sinh, chương trình hay điều khoản chuyển tiếp nào?
5. Khi học lại/cải thiện, từng chỉ tiêu chọn kết quả nào, có áp dụng cùng cách chọn không?
6. Tín chỉ công nhận, miễn học và học phần Đạt/Không đạt được xử lý ra sao?
7. Dữ liệu chưa hoàn tất làm chặn quyết định hay chỉ tạo cờ chờ?
8. Có lưu đủ phiên bản nguồn để tái hiện mà không phụ thuộc dữ liệu hiện hành không?
9. Ai được đóng băng, ai phê duyệt và ai cho phép xét thay thế?
10. Quyết định thay thế ảnh hưởng số lần cảnh báo và các đợt xét tiếp theo thế nào?
11. Người học được xem kết quả nào, gửi kiến nghị theo kênh nào và quyết định phản hồi được gắn vào phiên bản nào?
12. Khi quyết định thay đổi, những bộ phận nào cần nhận thông tin và báo cáo nào cần được cập nhật?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo cáo của v1 hôm sau tự đổi GPA theo điểm hiện hành | Chỉ lưu mã kết quả, không giữ phiên bản; mất căn cứ quyết định đã thông báo | Sai: mở CS102 hiện hành. Đúng: đọc phiên bản 3,0 mà v1 đã dùng, giữ phiên bản 0,0 cho đợt xét lại |
| Điểm có hiệu lực thuộc kỳ cũ được đưa vào v1 dù ghi nhận sau hạn | Gộp ngày hiệu lực với thời điểm biết dữ kiện; phá vỡ ý nghĩa hạn nhận | Kiểm cả biên học thuật, thời điểm duyệt và thời điểm ghi nhận; chuyển dữ kiện muộn sang quy trình bổ sung/thay thế có hạn mới |
| Hai lần thi R-MATH-02 được cộng thành 6 tín chỉ đạt | Nhầm lần thi với lần đăng ký; tăng giả tiến độ và có thể sai GPA | Hợp nhất theo kết quả cuối hợp lệ của một lần đăng ký, sau đó chọn kết quả học phần theo chính sách; chỉ tích lũy 3 tín chỉ MATH101 |
| Áp dụng quy chế mới nhất cho mọi khóa hoặc lấy tín chỉ học phần hiện hành | Không giữ chương trình/khóa và phiên bản chính sách; người học bị xét sai căn cứ | Cố định CT-CNTT-v3, khóa 2026, HV-2027.1 và số tín chỉ đúng lần đăng ký; thay đổi căn cứ phải có điều khoản chuyển tiếp |
| Làm tròn GPA 1,966666… thành 2,0 rồi kết luận đủ ngưỡng 2,00 | Dùng số hiển thị thay số quyết định; có thể bỏ sót cảnh báo | Theo HV-2027.1, so 29,5/15 trực tiếp với 2,00; hiển thị 1,97 riêng, không dùng nó để tính tiếp |
| Sửa riêng tổng GPA, hoặc đếm thêm cảnh báo vì duyệt lại cùng v2 | Không đối soát chi tiết nguồn và không nhận diện yêu cầu lặp; tổng không giải trình được, lịch sử học vụ bị nhân đôi | Tính lại từ phiên bản nguồn hợp lệ, đối chiếu tử/mẫu; duyệt gắn mã yêu cầu và phiên bản; đếm theo quyết định hiệu lực của đợt, không theo số lần bấm |

## Bài thực hành

Các bài dưới đây là **bốn bộ dữ kiện độc lập**, không cộng thêm vào ví dụ ĐT-A. Quy tắc ghi rõ trong từng bài chỉ áp dụng cho cơ sở, chương trình và phiên bản được nêu.

### Bài 1. Chọn tập nguồn tại hạn nhận

Cơ sở ĐT-B xét hồ sơ S-B theo CT-B-v1, khóa 2026, chính sách HV-B1. Biên học thuật đến hết 31/05/2027; hạn nhận là 10/06/2027 lúc 12:00, UTC+07:00, bao gồm thời điểm bằng hạn. Một kết quả chỉ được dùng nếu thuộc biên học thuật và **cả duyệt lẫn ghi nhận** không muộn hơn hạn.

| Kết quả | Thuộc phạm vi học thuật | Thời điểm duyệt | Thời điểm hệ thống ghi nhận |
|---|---|---|---|
| K1 | Kỳ kết thúc 31/05 | 10/06 11:50 | 10/06 11:50 |
| K2 | Kỳ kết thúc 31/05 | 10/06 11:55 | 10/06 12:01 |
| K3 | Kỳ bắt đầu 01/06, ngoài phạm vi | 10/06 11:00 | 10/06 11:00 |

Mọi thời điểm trong bảng cùng năm 2027 và múi giờ của hạn. **Đầu ra:** bảng ba dòng Gồm/Loại kèm lý do; nêu thêm quyết định nếu K2 được ghi nhận đúng 12:00 thay vì 12:01. Không cần tính GPA.

### Bài 2. Đối soát học lại và tín chỉ không tính GPA

ĐT-C xét S-C, CT-C-v2, khóa 2025, HV-C2. Các kết quả đều chính thức và đủ điều kiện tại hạn. Chính sách chọn điểm cao nhất mỗi học phần cho GPA tích lũy; điểm số không đạt vẫn vào mẫu số; đạt từ 1,0; Đạt/Không đạt tích lũy khi Đạt nhưng không tính GPA. Mỗi học phần chỉ tích lũy một lần. GPA kỳ lấy các lần đăng ký điểm số trong kỳ. Đề xuất Bình thường khi cả GPA kỳ và tích lũy từ 2,00; so giá trị chưa làm tròn.

| Học phần | Tín chỉ | Kết quả trước kỳ | Kết quả lần đăng ký trong kỳ xét |
|---|---:|---:|---|
| HP-A | 3 | 1,0 | 2,0; kết quả cuối sau hai lần thi |
| HP-B | 2 | 3,0 | Không có lần đăng ký mới |
| HP-C | 2 | Chưa học | Đạt, không tính GPA |
| HP-D | 2 | Chưa học | 0,0 |

**Đầu ra:** tử/mẫu GPA kỳ và tích lũy, tín chỉ đạt trong kỳ, tín chỉ tích lũy, trạng thái đề xuất và giải thích vì sao hai lần thi HP-A không tạo thêm tín chỉ. Hiển thị GPA hai chữ số thập phân, không dùng số đã làm tròn để xét ngưỡng.

### Bài 3. Phúc khảo và công nhận tín chỉ đến muộn

ĐT-D xét S-D, CT-D-v4, khóa 2025, HV-D1, biên đến 31/05/2027, hạn v1 là 05/06/2027 lúc 16:00, UTC+07:00. HV-D1 chỉ dùng quyết định đã duyệt và ghi nhận đến hạn; đơn phúc khảo đang chờ không chặn xét và chưa thay điểm. Công nhận CR-7 dành riêng cho CT-D-v4, đóng góp 2 tín chỉ, không tính GPA; các kết quả ở đây không trùng nhóm tương đương.

- R-X có điểm cuối 2,0 đã duyệt và ghi nhận ngày 04/06. Đơn phúc khảo còn chờ tại hạn v1; ngày 06/06 lúc 09:00 mới duyệt và ghi nhận điểm điều chỉnh 2,5.
- CR-7 được ký duyệt 05/06 lúc 15:50 nhưng ghi nhận 16:05.
- HV-D1 cho phép người có thẩm quyền mở v2 thay thế, cùng biên học thuật, hạn mới 06/06 lúc 12:00; cả hai nguồn trên đã hợp lệ trước hạn mới. Không có dữ kiện khác thay đổi.

**Đầu ra:** bảng v1/v2 chỉ ra phiên bản điểm R-X, việc có/không tính CR-7 và lý do; liệt kê ít nhất bốn dấu vết cần giữ khi duyệt thay thế. Không suy ra tổng GPA do chưa có đủ bảng điểm.

### Bài 4. Thiết kế thay thế một phần và chống xử lý lặp

ĐT-E xét cùng đợt E-2027 cho S-E1 và S-E2, CT-E-v1, khóa 2026, HV-E1. V1 đã được duyệt, cả hai hồ sơ nhận Cảnh báo, đây là lần cảnh báo đầu tiên của mỗi người. Sau đó có điểm điều chỉnh cho S-E1, đã được duyệt và ghi nhận sau hạn v1. Người có thẩm quyền cho xét v2 với hạn mới bao gồm điều chỉnh đó và chỉ thay thế phạm vi S-E1; v2 đề xuất và được duyệt Bình thường. S-E2 không thay đổi.

HV-E1 đếm cảnh báo theo quyết định đang có hiệu lực của từng hồ sơ trong mỗi đợt, không đếm bản nháp hoặc bản đã bị thay thế. Yêu cầu duyệt v2 có mã E-REQ-02 bị gửi lại hai lần do mất kết nối, cùng nội dung và cùng phạm vi.

**Đầu ra:** bảng ánh xạ quyết định hiện hành của hai hồ sơ và số lần cảnh báo hiện còn tính; ba tiêu chí nghiệm thu dạng Điều kiện–Khi–Thì cho thay thế một phần, gửi lại yêu cầu và báo cáo lịch sử. Chỉ rõ thông tin phải xuất hiện trong thông báo thay thế cho S-E1; không tự hủy quyết định S-E2.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** K1 được gồm vì đúng phạm vi và đủ hai mốc trước hạn. K2 bị loại vì hệ thống chỉ ghi nhận lúc 12:01, dù đã ký duyệt 11:55. K3 bị loại vì ngoài biên học thuật, dù hai mốc xử lý sớm. Nếu K2 ghi nhận đúng 12:00 thì được gồm do HV-B1 dùng hạn bao gồm; phải giữ bằng chứng mốc ghi nhận, không chỉ ngày ký.

**Bài 2.** GPA kỳ = (3 × 2,0 + 2 × 0,0) / (3 + 2) = 6/5 = **1,20**. Trước kỳ, tử/mẫu là (3 × 1,0 + 2 × 3,0)/5 = 9/5. Tích lũy bỏ đóng góp HP-A cũ rồi thêm kết quả kỳ: (9 − 3 + 6)/(5 − 3 + 5) = 12/7, hiển thị **1,71**. HP-C không vào mẫu; HP-D 0,0 vẫn vào mẫu. Tín chỉ đạt trong kỳ = 3 + 2 = **5**; tích lũy = HP-A 3 + HP-B 2 + HP-C 2 = **7**. Đề xuất **Cảnh báo** do các giá trị GPA đều dưới 2,00. Hai lần thi chỉ hình thành một kết quả cuối cho lần đăng ký HP-A; học lại thay cách chọn điểm, không tạo thêm quyền tích lũy 3 tín chỉ HP-A.

**Bài 3.**

| Nội dung | V1 | V2 |
|---|---|---|
| Điểm R-X | 2,0; phúc khảo còn chờ không thay điểm | 2,5; phiên bản điều chỉnh đã duyệt và ghi nhận trước hạn mới |
| CR-7 | Không tính; ghi nhận lúc 16:05 sau hạn 16:00 | Tính 2 tín chỉ, không vào GPA; hợp lệ với CT-D-v4 và trước hạn mới |

Giữ phiên bản điểm 2,0 và 2,5, đơn/kết quả duyệt phúc khảo, quyết định CR-7 với phạm vi chương trình, các mốc duyệt/ghi nhận và hai hạn nhận, chính sách HV-D1, chi tiết chỉ tiêu, quyết định thay thế và thông báo. Những dấu vết này giải thích vì sao v1 hợp lệ tại hạn cũ dù khác v2; không đủ dữ liệu để bịa tổng GPA.

**Bài 4.**

| Hồ sơ | Quyết định hiện hành của đợt | Số lần cảnh báo còn tính |
|---|---|---:|
| S-E1 | V2: Bình thường; thay v1 chỉ cho S-E1 | 0 |
| S-E2 | V1: Cảnh báo, không thuộc phạm vi thay thế | 1 |

- **Thay thế một phần:** Với v1 còn hiệu lực cho hai hồ sơ, khi duyệt v2 chỉ cho S-E1 thì báo cáo hiện hành dùng v2 cho S-E1 và v1 cho S-E2; không gắn v1 “hết hiệu lực toàn bộ”.
- **Gửi lại:** Với E-REQ-02 đã duyệt cùng nội dung/phạm vi, khi nhận lại mã đó thì trả kết quả duyệt đã có; không thêm phiên bản, quyết định hay lần cảnh báo. Nếu cùng mã mà khác nội dung, phải báo xung đột thay vì coi là lần duyệt mới.
- **Lịch sử:** Với v2 đã thay thế, khi mở báo cáo lịch sử v1 thì vẫn thấy Cảnh báo của S-E1 cùng nhãn “đã bị thay thế cho hồ sơ này”; báo cáo hiện hành không đếm cảnh báo đó theo HV-E1.

Thông báo cho S-E1 phải nêu cơ sở, đợt, hồ sơ, quyết định/phiên bản cũ và mới, phạm vi thay thế, kết quả hiệu lực, căn cứ/thời điểm duyệt và kênh kiến nghị của cơ sở. Giữ dấu vết gửi/nhận theo quy trình; không gửi dữ liệu S-E2 cho S-E1. Số 0 ở đây tuân theo HV-E1 giả định, không phải quy tắc xóa cảnh báo lịch sử cho mọi trường.

</details>

## Câu hỏi tự kiểm tra

Dùng nguyên dữ kiện và chính sách giả định của ĐT-A ở mục 7, không cộng thêm một tình huống khác.

### Đề bài

1. Vì sao v1 không tự cập nhật khi điểm CS102 được sửa lúc 13:10 ngày 10/06?
2. Nếu GPA tích lũy 1,966666… được hiển thị một chữ số thành 2,0, có được kết luận đạt ngưỡng 2,00 không?
3. Một báo cáo cộng 3 tín chỉ cho mỗi lần thi của R-MATH-02 đã nhầm những đối tượng nào?
4. Phải giữ những căn cứ gì để giải thích chênh lệch giữa v1 và v2?
5. Sau khi v2 thay thế v1, có được tính là hai lần xét cảnh báo không?
6. Nếu chỉ còn mã bản ghi CS102 hiện hành và bảng tổng GPA của v1, đã đủ tái hiện phép tính cũ chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phê duyệt điều chỉnh được ghi nhận sau hạn của v1. V1 phản ánh tập dữ kiện đủ điều kiện tại hạn riêng của nó; xét lại cần phiên bản và căn cứ mới.
2. Không. Quy tắc ví dụ dùng giá trị chưa làm tròn; 1,966666… nhỏ hơn 2,00. Cách hiển thị không được thay đổi điều kiện quyết định.
3. Đã nhầm lần thi với lần đăng ký và quyền tích lũy của học phần. Hai lần thi ở đây tạo một kết quả cuối cho một lần đăng ký 3 tín chỉ.
4. Cần phiên bản điểm cũ/mới, phê duyệt sửa điểm, hai hạn nhận dữ liệu, chính sách và bộ tính, chi tiết đóng góp, quyết định thay thế và dấu vết thông báo.
5. Không được nhân lần cảnh báo chỉ vì có hai phiên bản. Trong ví dụ, v1 đề xuất Bình thường; v2 đề xuất Cảnh báo. Số lần cảnh báo thực tế phải theo quyết định có hiệu lực và quy tắc của ĐT-A.
6. Chưa đủ nếu mã đó chỉ mở bản hiện hành. Phải truy được phiên bản 3,0 đã dùng cùng các kết quả, quy tắc lựa chọn và số tín chỉ tương ứng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ xét xác định đúng cơ sở đào tạo, hồ sơ theo học, khóa, chương trình và phiên bản chính sách áp dụng.
- [ ] Biên học thuật, hạn nhận, múi giờ và quy tắc bao gồm/không bao gồm thời điểm bằng hạn được ghi tách biệt.
- [ ] Danh sách thuộc diện xét, bị chặn và loại khỏi phạm vi được cố định, có lý do và đối soát đủ số hồ sơ.
- [ ] Mỗi kết quả được chọn truy được đến phiên bản nguồn, trạng thái duyệt và mốc ghi nhận tại hạn, không chỉ bản hiện hành.
- [ ] Chi tiết phân biệt học phần, lớp học phần, kỳ, lần đăng ký và lần thi; không cộng trùng tín chỉ do thi lại/học lại.
- [ ] Tín chỉ công nhận, nhóm tương đương và Đạt/Không đạt được xử lý đúng phiên bản chương trình; GPA có tử/mẫu khớp chi tiết.
- [ ] Giá trị so ngưỡng tuân đúng chính sách, được kiểm riêng với giá trị hiển thị đã làm tròn và các hồ sơ sát ngưỡng.
- [ ] Bản đóng băng không sửa nội dung tại chỗ; duyệt/từ chối gắn đúng phiên bản và người có thẩm quyền.
- [ ] Sửa điểm hoặc phúc khảo/công nhận muộn tạo nhánh xử lý có căn cứ; phiên bản thay thế có hạn mới, quan hệ tiền nhiệm và phạm vi hiệu lực rõ.
- [ ] Gửi lại cùng yêu cầu không tạo quyết định hoặc lần cảnh báo mới; thay thế một phần không làm mất hiệu lực nhóm còn lại.
- [ ] Báo cáo và thông báo phân biệt bản nháp, lịch sử và quyết định hiện hành; người nhận chỉ xem dữ liệu đúng phạm vi được phép.
- [ ] Có thể tái hiện lại kết quả từ nguồn, chương trình, chính sách và bộ tính đã giữ; sự kiện duyệt/thông báo/thay thế được lưu nối tiếp.

## Kết luận

Chốt kết quả xét học vụ là cố định một **căn cứ quyết định có phiên bản**, không phải khóa một ô GPA. Ảnh chụp đáng tin cậy cần nối được phạm vi người học, các lần đăng ký và lần thi, kết quả được chọn, chính sách của cơ sở đào tạo, các mốc thời gian và quyết định phê duyệt.

Dữ liệu nguồn vẫn có thể được điều chỉnh. Điều cần bảo vệ là khả năng giải thích trung thực “đã quyết định dựa trên gì”, đồng thời chỉ rõ phiên bản nào hiện còn hiệu lực.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu quy định và cấu trúc dữ liệu, không quy định thay cho HV-2027.1 giả định. Khi áp dụng thực tế phải kiểm tra văn bản còn hiệu lực, quy chế của cơ sở, đối tượng áp dụng và điều khoản chuyển tiếp; không suy ra nghĩa vụ chốt phiên bản chỉ từ một chuẩn trao đổi dữ liệu.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu căn cứ đánh giá kết quả học tập, tích lũy, học lại và xử lý học vụ để xác định các quy tắc mà ảnh chụp phải ghi nhận theo quy chế cụ thể của cơ sở. Cổng chính thức: [moet.gov.vn](https://moet.gov.vn/), tìm theo số văn bản và kiểm tra sửa đổi liên quan.
2. **European Commission, ECTS Users’ Guide 2015**, các mục về tích lũy/chuyển đổi tín chỉ và Transcript of Records. Dùng đối chiếu cách giải trình tín chỉ, kết quả đã đạt và công nhận tín chỉ trong hồ sơ chốt; không coi ECTS là quy tắc GPA bắt buộc cho Việt Nam. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech, Comprehensive Learner Record (CLR) Standard**. Dùng tra cứu cấu trúc bản ghi thành tích, tổ chức cấp và bằng chứng khi thiết kế đầu ra kết quả có thể kiểm chứng; hiệu lực quyết định xét học vụ và thay thế vẫn cần quy trình riêng của cơ sở. Cổng tiêu chuẩn chính thức: [1EdTech](https://www.1edtech.org/), tra cứu Comprehensive Learner Record.
