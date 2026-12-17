# Đối soát số chỗ còn lại với các lần đăng ký đang có hiệu lực

> **Trọng tâm bài học:** Đối chiếu sức chứa của một lớp học phần với các phân bổ đăng ký và giữ chỗ có hiệu lực tại cùng điểm cắt để giải thích từng chỗ chênh lệch. **Nguyên tắc cốt lõi:** Chỉ sửa bộ đếm sau khi xác minh đúng cơ sở, kỳ, phiên bản chính sách và quyền chiếm chỗ; tổng số khớp không thay thế việc kiểm tra định danh, cũng không cho phép tự thu hồi quyền học.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, lượt giữ chỗ và lần thi khi dựng tập đối soát.
- Tính C, R, H, B và D từ một ảnh chụp nhất quán, loại việc đếm đôi giữ chỗ đã chuyển thành đăng ký.
- Kiểm chứng hiệu lực phân bổ theo cơ sở, chương trình của khóa và phiên bản chính sách thay vì suy từ trạng thái hiện tại.
- Lập hồ sơ đối soát có căn cứ cho từng chênh lệch, tách sửa thống kê khỏi quyết định thay đổi quyền học.
- Đề xuất cách xử lý khi tranh suất cuối, giảm sức chứa, nhận kết quả phúc khảo hoặc công nhận tín chỉ mà không cấp hoặc trả chỗ hai lần.

## 1. Đối soát để trả lời câu hỏi nào?

Một lớp học phần hiển thị “còn 3 chỗ” chưa có nghĩa là ba sinh viên tiếp theo có thể đăng ký thành công. Con số đó có thể chưa trừ chỗ đang được giữ cho người trong danh sách chờ, chưa nhận giao dịch đăng ký vừa xác nhận, hoặc đang cộng lại chỗ của một yêu cầu hủy chưa hoàn tất.

Mục tiêu của đối soát là xác minh tại một thời điểm xác định:

> Sức chứa đã được phê duyệt của lớp học phần có khớp với các phân bổ chỗ đang có hiệu lực hay không, và số chỗ nào thực sự được phép cấp tiếp?

Kết quả không chỉ là một phép đếm. Bộ phận đào tạo cần biết:

- Lớp nào bị sai số và sai bao nhiêu?
- Những lần đăng ký, lượt giữ chỗ hoặc thay đổi sức chứa nào tạo ra chênh lệch?
- Đây là độ trễ cập nhật, dữ liệu trùng, giao dịch chưa hoàn tất hay vượt sức chứa thực sự?
- Có thể sửa bộ đếm theo dữ liệu đã xác minh hay phải tạm ngừng cấp thêm chỗ và xin quyết định?
- Việc sửa có ảnh hưởng quyền đăng ký, thứ tự danh sách chờ, học phí hoặc lịch học của sinh viên không?

Đối soát chỗ không đồng nghĩa với kiểm tra toàn bộ điều kiện học vụ. Tuy nhiên, kết quả phải giải thích được các lần đăng ký liên quan theo đúng chương trình của khóa, quy định đăng ký và phiên bản chính sách áp dụng.

## 2. Phân biệt các đối tượng trước khi đếm

| Đối tượng | Ý nghĩa trong bài toán | Có trực tiếp chiếm chỗ của lớp đang xét không? |
|---|---|---|
| Học phần | Đơn vị trong danh mục và chương trình, ví dụ Cơ sở dữ liệu, 3 tín chỉ | Không. Học phần chưa phải một lớp mở cụ thể |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có mã lớp, lịch và sức chứa | Đây là đối tượng được quản lý chỗ |
| Kỳ học | Khoảng tổ chức đào tạo chứa các lớp học phần | Không được cộng lẫn đăng ký giữa các kỳ |
| Lần đăng ký | Một hồ sơ/giao dịch sinh viên đăng ký vào lớp học phần, có trạng thái và lịch sử riêng | Có nếu trạng thái và thời gian hiệu lực thuộc nhóm chiếm chỗ |
| Lượt giữ chỗ | Phân bổ tạm thời có hạn để sinh viên hoàn tất xác nhận hoặc nhận suất từ danh sách chờ | Có nếu chính sách quy định giữ chỗ và lượt đó còn hiệu lực |
| Mục danh sách chờ | Thứ tự chờ xét cấp chỗ khi chưa được phân bổ | Không, trừ khi đã chuyển thành một lượt giữ chỗ cụ thể |
| Lần thi | Một lần dự thi, thi lại hoặc thi cải thiện được quản lý theo quy định khảo thí | Không tự động là một chỗ học trên lớp |
| Kết quả học phần | Điểm, kết quả đạt, miễn hoặc tín chỉ được công nhận | Không tự tạo hay giải phóng chỗ của một lớp cụ thể |

Một sinh viên có thể có nhiều lần đăng ký lịch sử cho cùng học phần. Có thể đã hủy lần đầu, đăng ký lại vào lớp khác, rồi học lại ở kỳ sau. Đếm tất cả các dòng đó sẽ làm sai sức chứa hiện tại.

Ngược lại, không được loại sinh viên học lại khỏi số chỗ chỉ vì học phần này từng có điểm. Nếu sinh viên đang học trong lớp và lần đăng ký còn hiệu lực, sinh viên vẫn chiếm chỗ như các thành viên khác.

**Đơn vị đối soát mặc định:** một lớp học phần trong một kỳ tại một cơ sở đào tạo. Nếu hai mã lớp dùng chung một phòng hoặc cùng nhóm thực hành, phải xác định thêm tài nguyên sức chứa chung. Không cộng sức chứa của hai mã lớp để suy ra sức chứa vật lý khi chúng thực chất dùng chung một nguồn chỗ.

## 3. Chốt chính sách và mốc thời gian trước khi tính

Không có tập trạng thái chiếm chỗ áp dụng cho mọi trường. Trước một lần đối soát, phải xác định tối thiểu:

1. Cơ sở đào tạo sở hữu lớp và đơn vị có quyền phê duyệt sức chứa.
2. Kỳ học, lớp học phần và các nhóm học đi kèm nếu có.
3. Phiên bản quy định đăng ký, giữ chỗ, danh sách chờ và rút học phần.
4. Thời điểm hiệu lực của sức chứa và các hạn ngạch.
5. Chương trình áp dụng cho khóa của từng sinh viên khi cần kiểm tra điều kiện.
6. Mốc đối soát và cách nhận diện giao dịch đã hoàn tất ở mốc đó.

### 3.1. Bộ quy tắc giả định dùng trong bài

Toàn bộ mã, số liệu và quy tắc sau đây là **tình huống học tập của Trường A giả định**, không phải quy định của một cơ sở có thật:

| Thông tin | Giá trị sử dụng |
|---|---|
| Cơ sở sở hữu lớp | Trường A |
| Kỳ học | HK1-2026-2027 |
| Quy định đăng ký | P-DK/2026.3, có hiệu lực từ 01/08/2026 |
| Chương trình của sinh viên khóa K24 | CT-K24/2 |
| Học phần | CSDL201, 3 tín chỉ |
| Lớp học phần | CSDL201-A |
| Sức chứa đã được duyệt | 30 chỗ |
| Giữ chỗ khi mời từ danh sách chờ | 10 phút, không gia hạn nếu không có căn cứ được duyệt |
| Danh sách chờ chưa được mời | Không chiếm chỗ |
| Đăng ký đã xác nhận | Chiếm một chỗ |
| Hủy/rút được duyệt có hiệu lực giải phóng chỗ | Không còn chiếm chỗ từ lúc nghiệp vụ này hoàn tất |
| Yêu cầu hủy đang chờ xử lý | Chưa giải phóng chỗ |
| Ưu tiên cấp chỗ | Xét danh sách chờ hợp lệ trước lượt đăng ký mới |
| Hạn ngạch riêng | Không có trong ví dụ số liệu chính |

P-DK/2026.3 giả định kiểm tra điều kiện tiên quyết theo kết quả đã được công nhận và CT-K24/2; không chấp nhận đăng ký trùng lịch bắt buộc. Trước khi xác nhận suất từ danh sách chờ, hệ thống kiểm tra lại các điều kiện có thể đã thay đổi.

Nếu trường khác cho phép “đăng ký có điều kiện”, giữ chỗ trong thời gian chờ duyệt ngoại lệ, hoặc không trả chỗ sau một mốc rút học phần, phải mô hình hóa các quy tắc đó riêng. Không đổi ý nghĩa trạng thái chỉ để số liệu khớp.

### 3.2. Hiệu lực nghiệp vụ khác thời điểm màn hình cập nhật

Ví dụ, lần đăng ký được xác nhận lúc 09:00:01 nhưng màn hình thống kê nhận cập nhật lúc 09:00:05. Đối chiếu thống kê tại 09:00:02 với danh sách đăng ký tại 09:00:06 sẽ tạo ra một chênh lệch không thể giải thích bằng phép đếm đơn thuần.

Mỗi kết quả cần ghi:

- Mốc nghiệp vụ cần kiểm tra, kèm múi giờ.
- Phiên bản sức chứa và chính sách được dùng.
- Điểm dữ liệu đã xử lý tới, chẳng hạn số thứ tự giao dịch cuối cùng.
- Các nguồn được đọc có cùng điểm cắt hay không.
- Có giao dịch nào đang dở dang hoặc bản cập nhật đến muộn hay không.

Mốc thời gian giống nhau trên hai báo cáo chưa đủ chứng minh chúng nhìn thấy cùng tập giao dịch. Nếu không có ảnh chụp nhất quán, dùng điểm cắt đã thống nhất hoặc ghi kết quả “chưa đủ căn cứ kết luận”, thay vì sửa dữ liệu ngay.

## 4. Bất biến về số chỗ

Ký hiệu tại một điểm cắt nhất quán:

- **C:** sức chứa đã được duyệt và có hiệu lực của lớp.
- **R:** số phân bổ cho các lần đăng ký chính thức còn chiếm chỗ.
- **H:** số lượt giữ chỗ còn hiệu lực, chưa chuyển thành đăng ký chính thức.
- **U = R + H:** tổng số chỗ đang được sử dụng hoặc giữ.
- **B = C − U:** số dư chỗ có dấu.

Trong mô hình đơn giản của bài:

```text
C = R + H + B
U không được lớn hơn C khi không có phê duyệt vượt sức chứa.
```

Nếu B = 1, còn một chỗ chưa phân bổ. Nếu B = 0, đã hết chỗ. Nếu B = −2, có chênh lệch vượt hai chỗ cần điều tra.

Giao diện có thể hiển thị số chỗ còn lại là max(0, B), nhưng báo cáo đối soát phải giữ giá trị âm. Nếu chỉ lưu số đã chặn về 0, lớp vượt sức chứa và lớp vừa đủ sức chứa trông sẽ giống nhau.

### 4.1. Không đếm trùng lúc chuyển giữ chỗ thành đăng ký

Một sinh viên nhận suất từ danh sách chờ có thể xuất hiện trong cả hồ sơ mời và hồ sơ đăng ký. Điều đó không cho phép tính hai chỗ.

Quá trình xác nhận hợp lệ phải chuyển quyền chiếm chỗ:

```text
Trước xác nhận: R = 27, H = 3, U = 30
Sau xác nhận:   R = 28, H = 2, U = 30
```

Có thể dùng một định danh phân bổ chỗ xuyên suốt lượt giữ và lần đăng ký để đối chiếu. Điều quan trọng về nghiệp vụ là mỗi phân bổ chỉ có một chủ thể và một trạng thái chiếm chỗ tại một thời điểm, không phải bắt buộc dùng một cấu trúc dữ liệu cụ thể.

### 4.2. Chỗ vật lý còn lại khác chỗ được phép cấp cho người đang hỏi

Nếu lớp còn một chỗ nhưng bốn người đang chờ theo chính sách ưu tiên, một sinh viên mới không mặc nhiên được lấy chỗ đó.

Cần tách:

- **Chỗ chưa phân bổ:** B theo sức chứa và các phân bổ đang có hiệu lực.
- **Chỗ được phép cấp trực tiếp:** xét thêm ưu tiên danh sách chờ, đợt đăng ký, hạn ngạch và điều kiện của người yêu cầu.
- **Chỗ hiển thị trên danh mục:** có thể là dữ liệu thống kê trễ, không phải cam kết đăng ký thành công.

Tương tự, còn chỗ cho sinh viên ngành X không có nghĩa sinh viên ngành Y được đăng ký. Với hạn ngạch riêng, phải đối soát cả tổng lớp và từng nguồn chỗ. Hạn ngạch có thể là giới hạn con nằm trong C, không phải những sức chứa độc lập để cộng thêm vào C.

## 5. Xác định lần đăng ký nào đang có hiệu lực

Không nên gói toàn bộ logic vào điều kiện “trạng thái khác đã hủy”. Cần một bảng ánh xạ có tên chính sách, phiên bản và thời gian áp dụng.

Theo P-DK/2026.3 của ví dụ:

| Trạng thái/nghiệp vụ tại điểm cắt | Tính vào R? | Tính vào H? | Căn cứ |
|---|---:|---:|---|
| Lưu nguyện vọng, chưa gửi đăng ký | Không | Không | Chưa được cấp chỗ |
| Yêu cầu đang kiểm tra, chưa cấp giữ chỗ | Không | Không | Không có phân bổ chỗ |
| Yêu cầu đang kiểm tra, đã cấp giữ chỗ riêng | Không | Có | Đếm lượt giữ, không đếm thêm yêu cầu |
| Được mời từ danh sách chờ, giữ chỗ còn hạn | Không | Có | Một suất đã tạm phân bổ |
| Đăng ký đã xác nhận | Có | Không | Giữ chỗ nếu có phải được kết thúc/chuyển đổi |
| Đã gửi yêu cầu hủy nhưng chưa được chấp thuận | Có | Không | Quyền học và phân bổ chưa kết thúc |
| Đã hủy có hiệu lực, giải phóng chỗ | Không | Không | Không đếm dòng lịch sử này |
| Đã rút có hiệu lực giải phóng chỗ theo quy định | Không | Không | Có thể vẫn giữ hồ sơ học vụ, học phí |
| Giữ chỗ đã hết hạn | Không | Không | Không được xác nhận sau hạn bằng quyền cũ |
| Chờ đến lượt, chưa nhận lời mời | Không | Không | Danh sách chờ không phải danh sách học |

Hủy đăng ký, hoàn học phí và xóa một khoản phải thu là các nghiệp vụ khác nhau. Một lớp có thể đã được trả chỗ trong khi khoản phí rút học phần vẫn tồn tại. Không dùng “còn khoản nợ” làm căn cứ duy nhất để giữ chỗ, cũng không dùng “đã hoàn tiền” làm bằng chứng duy nhất rằng đăng ký đã chấm dứt.

### 5.1. Hết hạn giữ chỗ phải có quy tắc ranh giới rõ

Ví dụ giữ chỗ hết hạn lúc 09:10:00:

- Chính sách giả định cho phép xác nhận khi thời gian của dịch vụ có thẩm quyền nhỏ hơn 09:10:00.
- Từ 09:10:00, quyền xác nhận cũ không còn hiệu lực.
- Việc xác nhận và thu hồi giữ chỗ phải tranh chấp trên cùng phân bổ; không được để cả hai cùng thắng.
- Nếu tác vụ dọn dẹp chạy muộn, không được vừa công bố chỗ đã trống vừa cho phép dùng lời mời cũ.

Đối soát có thể phát hiện dòng giữ chỗ còn ghi “đang giữ” dù thời hạn đã qua. Việc sửa phải đồng thời đóng quyền xác nhận cũ và cập nhật phân bổ/bộ đếm theo quy trình đã được phép. Chỉ tăng bộ đếm chỗ trống sẽ để lại rủi ro cấp đôi.

### 5.2. Đăng ký khác lần thi

Một sinh viên thi lại CSDL201 nhưng không học lại không chiếm chỗ CSDL201-A chỉ vì có tên trong đợt thi. Ngược lại, một sinh viên học lại và đăng ký CSDL201-A vẫn chiếm một chỗ, dù đang có nhiều lần thi trước đó.

Phúc khảo làm thay đổi kết quả của một lần đánh giá hoặc kết quả học phần theo quyết định. Không được lấy số hồ sơ phúc khảo cộng vào R, và cũng không tự hủy đăng ký hiện tại khi kết quả phúc khảo vừa được công nhận.

## 6. Dữ liệu tối thiểu cho một lần đối soát

| Nhóm dữ liệu | Thông tin cần có |
|---|---|
| Lớp học phần | Mã cơ sở, kỳ, mã lớp, học phần, trạng thái mở lớp |
| Sức chứa | Giá trị, phiên bản, thời điểm hiệu lực, quyết định phê duyệt |
| Lần đăng ký | Mã lần đăng ký, sinh viên, lớp, trạng thái, khoảng hiệu lực |
| Phân bổ chỗ | Mã phân bổ, loại chính thức/giữ chỗ, chủ thể liên quan, nguồn chỗ nếu có |
| Giữ chỗ | Thời điểm cấp, hết hạn, trạng thái xác nhận/thu hồi, liên kết lời mời |
| Danh sách chờ | Thứ tự theo chính sách, trạng thái, liên kết với lời mời và phân bổ |
| Lịch sử thay đổi | Mã yêu cầu, mã nghiệp vụ, phiên bản, thời điểm hoàn tất và người/hệ thống thực hiện |
| Quy định áp dụng | Cơ sở, mã chính sách, phiên bản và căn cứ chọn phiên bản |
| Kết quả thống kê | Số chỗ lưu sẵn, phiên bản/điểm cắt và thời điểm cập nhật |

Chỉ lấy dữ liệu cá nhân đủ để xác minh người được cấp chỗ. Báo cáo tổng hợp không cần công khai điểm, nội dung phúc khảo hoặc thông tin tài chính của từng sinh viên.

Khi nối hồ sơ đăng ký với lịch học, kết quả học tập và thanh toán, một lần đăng ký có thể sinh nhiều dòng. Không đếm số dòng sau phép nối như số người học. Cần đếm định danh phân bổ hợp lệ và kiểm tra ràng buộc “một phân bổ không cấp cho hai chủ thể”. Dùng phép đếm phân biệt không thể che việc cùng sinh viên đang có hai phân bổ sai cho cùng lớp.

## 7. Quy trình đối soát có thể kiểm chứng

Sơ đồ sau mô tả luồng nghiệp vụ, không quy định một công nghệ lưu trữ cụ thể:

```mermaid
flowchart TD
    A["Chốt cơ sở, kỳ, lớp và điểm cắt"] --> B["Xác minh sức chứa và phiên bản chính sách"]
    B --> C["Dựng tập đăng ký và giữ chỗ có hiệu lực"]
    C --> D{"Đủ căn cứ và không đếm trùng?"}
    D -->|Không| E["Ghi ngoại lệ, bảo vệ chỗ chưa xác minh"]
    D -->|Có| F["Tính R, H, B và chênh lệch D"]
    F --> G{"Chỉ sai dữ liệu dẫn xuất?"}
    G -->|Có| H["Sửa theo quyền được duyệt và kiểm tra phiên bản"]
    G -->|Không| I["Chuyển thẩm quyền xử lý quyền học hoặc sức chứa"]
    H --> J["Đọc lại, thử lặp và lưu hồ sơ kết quả"]
    I --> J
    E --> K["Bổ sung căn cứ rồi đối soát lại"]
    K --> A
```

### Bước 1: Khoanh phạm vi và đóng băng điểm cắt

Chọn CSDL201-A, HK1-2026-2027, Trường A. Ghi nhận phiên bản sức chứa, P-DK/2026.3 và điểm cắt dữ liệu.

Không bắt buộc phải khóa toàn bộ hệ thống đăng ký trong suốt quá trình đọc báo cáo. Có thể dùng một ảnh chụp nhất quán hoặc nguồn dữ liệu đã xử lý đến cùng một điểm. Tuy nhiên, mọi hành động sửa sau đó phải kiểm tra dữ liệu chưa bị thay đổi kể từ lúc phân tích.

### Bước 2: Lấy sức chứa có hiệu lực

Xác minh C từ quyết định có hiệu lực tại điểm cắt. Không dùng sức chứa hiện tại để kết luận rằng một ảnh chụp lịch sử bị sai.

Nếu sức chứa được giảm từ 30 xuống 28 khi đã có 29 phân bổ, không thể làm số liệu hợp lệ bằng cách gán chỗ còn lại bằng 0. Cần ghi nhận vượt một chỗ so với mức mới và chuyển bộ phận có thẩm quyền xử lý. Không tự chọn một sinh viên để loại khỏi lớp.

### Bước 3: Dựng danh sách phân bổ có hiệu lực

Với mỗi lần đăng ký/lượt giữ:

1. Kiểm tra đúng cơ sở, kỳ, lớp và nguồn chỗ.
2. Xác định trạng thái tại điểm cắt, không chỉ trạng thái cuối cùng đang nhìn thấy hôm nay.
3. Áp dụng quy tắc chiếm chỗ của phiên bản chính sách đúng.
4. Xác minh liên kết giữ chỗ → đăng ký, loại việc đếm đôi một phân bổ.
5. Tách dòng lịch sử, yêu cầu bị từ chối và mục danh sách chờ chưa được mời.
6. Đưa hồ sơ thiếu căn cứ vào nhóm chưa xác định, không mặc định coi là chỗ trống.

Nếu có hồ sơ chưa xác định, báo cáo phải nêu mức độ không chắc chắn và chưa đưa số chỗ đó ra cấp thêm như thể đã được xác minh.

### Bước 4: Tính số kỳ vọng và so với số lưu sẵn

```text
R = số phân bổ chính thức còn hiệu lực
H = số giữ chỗ còn hiệu lực chưa chuyển thành chính thức
B_kỳ_vọng = C - R - H
D = B_lưu_sẵn - B_kỳ_vọng
```

- D > 0: hệ thống đang công bố nhiều chỗ trống hơn căn cứ xác minh.
- D < 0: hệ thống đang công bố ít chỗ trống hơn căn cứ xác minh.
- D = 0: phép đối chiếu số lượng khớp, nhưng vẫn cần kiểm tra cấu trúc phân bổ.

Ví dụ hai phân bổ bị gán nhầm cho cùng một sinh viên và một sinh viên hợp lệ bị thiếu phân bổ có thể khiến tổng số vẫn đúng. Đối soát vì thế phải kiểm tra cả số lượng và định danh.

### Bước 5: Giải thích chênh lệch theo từng sự kiện

Mỗi đơn vị chênh lệch cần liên hệ được với một hoặc nhiều căn cứ:

- Xác nhận đăng ký nhưng bộ đếm chưa được trừ.
- Hủy được duyệt nhưng bộ đếm chưa được cộng.
- Lời mời được tạo nhưng thiếu phân bổ giữ chỗ.
- Giữ chỗ hết hạn nhưng quyền xác nhận chưa đóng.
- Cùng yêu cầu bị xử lý lặp.
- Sức chứa thay đổi nhưng thống kê vẫn dùng phiên bản cũ.
- Hai nguồn nhìn thấy các tập giao dịch khác nhau.

Không kết luận là “mất đồng bộ” rồi tăng/giảm tổng mà không chỉ ra phần dữ liệu nào đã xác minh.

### Bước 6: Chọn hành động và tái kiểm tra

Phân biệt sửa dữ liệu dẫn xuất với thay đổi quyền học của sinh viên:

- Tính lại bộ đếm từ tập phân bổ đã được xác minh có thể là thao tác khôi phục thống kê.
- Hủy một lần đăng ký, thu hồi lời mời, thay đổi thứ tự chờ hoặc tăng sức chứa là thay đổi nghiệp vụ cần căn cứ và thẩm quyền tương ứng.
- Nếu có nguy cơ cấp vượt, có thể tạm dừng cấp mới ở lớp bị ảnh hưởng theo quy trình vận hành đã duyệt; không nhất thiết chặn các lớp khác.
- Sau sửa, đọc lại tại điểm cắt mới và ghi nhận kết quả. Chạy lại cùng yêu cầu sửa không được cộng/trừ thêm lần nữa.

## 8. Sản phẩm mẫu: Ví dụ đối soát đầy đủ

### 8.1. Dữ liệu tại 09:00, UTC+07:00

Đây là ảnh chụp nhất quán theo quy định giả định đã nêu:

| Nhóm hồ sơ của CSDL201-A | Số lượng | Chỗ tính vào U |
|---|---:|---:|
| Đăng ký chính thức còn hiệu lực | 27 | 27 |
| Trong 27 người trên có sinh viên học lại | 1 | Đã nằm trong 27, không cộng thêm |
| Lời mời đang giữ chỗ, chưa xác nhận | 2 | 2 |
| Người đang chờ, chưa có lời mời | 4 | 0 |
| Lần đăng ký đã hủy có hiệu lực | 3 | 0 |
| Giữ chỗ lịch sử đã hết hạn | 2 | 0 |
| Hồ sơ lần thi lại, không đăng ký học lại lớp này | 6 | 0 |
| Quyết định công nhận tín chỉ, không đăng ký lớp này | 1 | 0 |

Các nhóm lịch sử, lần thi và quyết định công nhận không được hiểu là những tập sinh viên độc lập để cộng vào sĩ số. Bảng phân loại hồ sơ chỉ nhằm chỉ ra dòng nào thuộc phép đếm.

```text
C = 30
R = 27
H = 2
U = 29
B_kỳ_vọng = 30 - 27 - 2 = 1
B_lưu_sẵn = 3
D = 3 - 1 = +2
```

Điều tra cho thấy bộ đếm chỉ trừ 27 đăng ký chính thức, chưa trừ hai lượt giữ chỗ còn hiệu lực. Do đó, sửa số lưu sẵn từ 3 về 1 là hợp lý **sau khi kiểm tra hai giữ chỗ là thật, không trùng và chưa được chuyển thành đăng ký**.

Vì đang có bốn người chờ, một chỗ này phải đi qua cơ chế xét danh sách chờ. Không quảng bá nó như một chỗ cho mọi sinh viên mới cùng tranh.

### 8.2. Diễn biến tiếp theo, không cộng dồn nhầm ảnh chụp

| Mốc | Nghiệp vụ hoàn tất | R | H | B | Người còn ở trạng thái chờ chưa được mời |
|---|---|---:|---:|---:|---:|
| 09:00 | Ảnh chụp ban đầu | 27 | 2 | 1 | 4 |
| 09:01 | Cấp lời mời cho W001 đủ điều kiện | 27 | 3 | 0 | 3 |
| 09:02 | W001 xác nhận, chuyển giữ chỗ thành đăng ký | 28 | 2 | 0 | 3 |
| 09:03 | Một trong hai giữ chỗ ban đầu hết hạn, quyền cũ đóng | 28 | 1 | 1 | 3 |
| 09:04 | Cấp lời mời cho người kế tiếp đủ điều kiện | 28 | 2 | 0 | 2 |

Giả định không có giao dịch nào khác giữa các mốc. Lời mời hết hạn lúc 09:03 thuộc một người đã được mời trước ảnh chụp ban đầu, không phải W001.

Việc phát lại thông báo “W001 xác nhận thành công” không làm R tăng từ 28 lên 29. Đó vẫn là một nghiệp vụ, một phân bổ và một lần đăng ký.

### 8.3. Tranh suất cuối

Tại 09:00, hai tiến trình cùng thấy B = 1 và cùng muốn cấp lời mời cho hai người kế tiếp:

- Cả hai có thể đọc được cùng một số chỗ trống.
- Chỉ một giao dịch được phép cấp phân bổ cuối cùng.
- Giao dịch còn lại phải đọc lại trạng thái và giữ người chưa được cấp ở vị trí chờ phù hợp.
- Không được gửi hai lời mời đều cam kết giữ chỗ nếu mô hình chỉ còn một chỗ và mỗi lời mời là một giữ chỗ thực.

Nếu cả hai cùng thành công, U thành 31 và B thành −1. Một tác vụ đối soát chạy sau đó có thể phát hiện nhưng không ngăn được việc đã hứa suất cho hai người. Vì vậy, đối soát là lớp phát hiện và khôi phục, không thay thế cơ chế cấp chỗ không vượt sức chứa.

### 8.4. Hồ sơ đối soát hoàn chỉnh và quyết định xử lý

Để hoàn thiện đầu ra của ca 8.1, bổ sung các định danh **giả định**: ảnh chụp DS-01, sức chứa C-v1, lần đối soát DS-CSDL201-A-01; 27 đăng ký mang mã R01–R27 và hai giữ chỗ độc lập H01, H02. C-v1 đã có hiệu lực tại điểm cắt. Từng hồ sơ trong tập này đã được xác minh thuộc đúng lớp, chưa bị đếm đôi và không còn ngoại lệ chưa rõ. Thao tác sửa dưới đây xảy ra trước các sự kiện 09:01 ở ca 8.2, không ghi đè diễn biến về sau.

| Trường hồ sơ | Kết quả hoàn chỉnh của ca DS-CSDL201-A-01 |
|---|---|
| Phạm vi | Trường A; HK1-2026-2027; CSDL201-A; học phần CSDL201 |
| Căn cứ | P-DK/2026.3; C-v1; CT-K24/2 khi xác minh điều kiện của sinh viên K24 |
| Điểm cắt | DS-01 tại 09:00, UTC+07:00; các nguồn đã khớp cùng tập giao dịch |
| Tập chiếm chỗ | R01–R27 là 27 phân bổ chính thức; H01 và H02 là hai phân bổ giữ chỗ còn hạn, chưa chuyển đổi |
| Kết quả tính | C = 30; R = 27; H = 2; U = 29; B kỳ vọng = 1 |
| Sai lệch trước sửa | B lưu sẵn = 3; D = +2; thiếu trừ hai giữ chỗ H01 và H02 |
| Quyết định | Người có quyền khôi phục thống kê theo quy trình đã duyệt cho phép đặt B lưu sẵn về 1 nếu DS-01/C-v1 chưa bị thay thế |
| Không được làm kèm | Không hủy đăng ký; không đổi điểm, học phí hoặc thứ tự chờ; không tự tăng C |
| Kết quả đọc lại | Tại cùng tập dữ liệu: B lưu sẵn = 1; D = 0; R và H không đổi; phát lại cùng yêu cầu sửa vẫn cho B = 1 |
| Khả năng cấp tiếp | Một chỗ chưa phân bổ; không mở đăng ký trực tiếp cho người mới vì còn bốn người chờ. Chuyển xét người chờ đủ điều kiện theo P-DK/2026.3 |
| Kết luận | Đóng sai lệch thống kê +2; tiếp tục luồng danh sách chờ riêng, chưa cam kết chỗ cho bất kỳ người mới nào bằng hồ sơ đối soát này |

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Đếm phân bổ thay vì đếm hồ sơ người học:** R01–R27 và H01–H02 không chồng nhau, nên việc người học có nhiều lần thi hoặc có hồ sơ lời mời lịch sử không làm tăng U. Liên kết chuyển đổi là căn cứ để phân biệt một chỗ với hai bản ghi.
2. **Gắn kết quả với DS-01 và C-v1:** Một phép tính đúng tại 09:00 có thể sai khi áp vào 09:02. Nếu phiên bản đã đổi, bỏ đề nghị sửa cũ và tính lại; không đặt B = 1 lên trạng thái có B = 0 ở ca 8.2.
3. **Tách khôi phục thống kê khỏi cấp chỗ:** D về 0 chỉ xác nhận dữ liệu dẫn xuất đã khớp. Quyền ưu tiên của danh sách chờ, điều kiện tiên quyết và trùng lịch vẫn phải được kiểm tra khi cấp suất thật.

Các tiêu chí chấp nhận cho đầu ra này:

| Given — Dữ kiện | When — Hành động | Then — Kết quả phải quan sát được |
|---|---|---|
| DS-01/C-v1 chưa đổi; đã xác minh R = 27 và H = 2 | Thực hiện yêu cầu sửa thống kê được duyệt rồi phát lại yêu cầu đó | B lưu sẵn bằng 1 ở cả hai lần; không thêm hoặc bớt phân bổ |
| Có giao dịch mới hoặc sức chứa đổi sau DS-01 | Áp dụng đề nghị sửa cũ | Không ghi đè số mới; chuyển sang đối soát tại điểm cắt mới |
| Hai luồng cùng thấy còn một chỗ, mỗi lời mời giữ một chỗ | Cùng yêu cầu cấp suất cuối | Tối đa một phân bổ được cấp; người còn lại vẫn được xử lý theo danh sách chờ |
| Chưa chứng minh H02 còn hiệu lực hay đã chuyển đổi | Người vận hành muốn đóng sai lệch | Không kết luận đã xử lý xong và không mở chỗ chưa xác minh; ghi ngoại lệ liên kết H02 để làm rõ |

## 9. Những thay đổi học vụ dễ làm suy luận sai

### 9.1. Kiểm tra tiên quyết theo chương trình của khóa

K24 theo CT-K24/2 có thể có điều kiện học CSDL201 khác K25 theo CT-K25/1. Khi xác minh một lượt đăng ký bị nghi cấp sai, phải lấy đúng chương trình đã áp dụng cho sinh viên và căn cứ học vụ tại thời điểm quyết định.

Không dùng chương trình mới nhất cho tất cả khóa rồi kết luận hàng loạt đăng ký cũ vô hiệu. Nếu phát hiện cấp sai điều kiện, ghi ngoại lệ học vụ và chuyển xử lý; không coi chỗ đó tự động trống khi quyền học vẫn chưa bị thu hồi hợp lệ.

### 9.2. Trùng lịch sau khi vào danh sách chờ

Một người có thể đủ điều kiện khi vào danh sách chờ, sau đó đăng ký một lớp khác trùng lịch với CSDL201-A. Trước khi cấp/xác nhận suất cần kiểm tra lại theo P-DK/2026.3.

Nếu không đủ điều kiện, xử lý mục chờ theo chính sách, ghi lý do và xét người tiếp theo. Nếu đã có giữ chỗ, phải đóng hoặc chuyển xử lý giữ chỗ đó đúng quy tắc. Không để một mục chờ bị loại nhưng phân bổ giữ chỗ vẫn tồn tại.

### 9.3. Học lại, cải thiện và lịch sử nhiều lần đăng ký

Lần học trước đã kết thúc không chiếm chỗ hiện tại. Lần đăng ký học lại ở CSDL201-A thì có. Quy tắc lấy điểm cao nhất hoặc điểm mới nhất không quyết định số chỗ.

Nếu sinh viên chuyển lớp trong cùng kỳ, cần kiểm chứng cả lớp nguồn và lớp đích. “Có yêu cầu chuyển” không có nghĩa lớp nguồn đã trả chỗ. Với quy trình chuyển bảo toàn quyền học, chỉ kết thúc phân bổ cũ khi việc chuyển được hoàn tất theo chính sách, tránh vừa mất chỗ nguồn vừa chưa có chỗ đích.

### 9.4. Phúc khảo và công nhận tín chỉ

Kết quả phúc khảo có thể làm sinh viên đạt điều kiện tiên quyết, hoặc không còn cần học lại. Quyết định công nhận tín chỉ cũng có thể đáp ứng một phần chương trình.

Những quyết định này thay đổi căn cứ học vụ, không tự động là giao dịch hủy lớp. Nếu sinh viên đang có một lần đăng ký hiệu lực, chỗ chỉ được giải phóng khi quy trình hủy/rút/điều chỉnh tương ứng hoàn tất. Cần lưu liên kết đến căn cứ phúc khảo hoặc công nhận nếu đó là lý do thay đổi, không xóa lịch sử đăng ký.

### 9.5. Thanh toán và giữ chỗ

Có trường xác nhận chỗ trước, thanh toán sau; có trường giữ tạm trong một khoảng thời gian chờ thanh toán. Hai mô hình cho số chỗ khác nhau.

Theo quy định giả định của bài, không suy ra hiệu lực từ một cờ thanh toán đơn lẻ. Nếu áp dụng giữ chỗ chờ thanh toán, phải bổ sung loại giữ chỗ, thời hạn và quy tắc xử lý thanh toán đến muộn. Một khoản thanh toán đến sau khi suất đã được cấp cho người khác không được tự chiếm lại suất cũ.

## 10. Phân loại sai lệch và cách xử lý

| Dấu hiệu | Cần xác minh | Hướng xử lý có căn cứ |
|---|---|---|
| Số chỗ trống lưu sẵn lớn hơn kỳ vọng | Xác nhận/giữ chỗ chưa trừ, hủy bị cộng lặp | Tạm bảo vệ cấp chỗ nếu cần; tính lại dữ liệu dẫn xuất sau khi xác minh |
| Số chỗ trống lưu sẵn nhỏ hơn kỳ vọng | Hủy chưa cộng, giữ chỗ hết hạn chưa đóng | Kết thúc phân bổ theo quy tắc trước khi mở chỗ cho lượt mới |
| Tổng đã khớp nhưng một sinh viên có hai phân bổ | Yêu cầu lặp, liên kết giữ chỗ chuyển đổi bị thiếu | Xác định phân bổ hợp lệ; xử lý bản trùng có nhật ký |
| Có đăng ký hiệu lực nhưng không có phân bổ | Giao dịch dở dang, lỗi dữ liệu hoặc cấp ngoài luồng | Không coi là không chiếm chỗ; kiểm tra quyền đã cam kết và sức chứa trước sửa |
| Có phân bổ nhưng không tìm thấy lần đăng ký/lượt giữ | Dữ liệu liên kết thiếu, giao dịch chưa hoàn tất | Không giải phóng chỉ vì một lần đọc không thấy hồ sơ; xác minh trạng thái chuẩn |
| U > C | Cấp tranh suất, giảm sức chứa hoặc phê duyệt vượt chưa phản ánh | Phân biệt lỗi với ngoại lệ được duyệt; không tự hủy sinh viên |
| Hai báo cáo lệch nhưng điểm cắt khác nhau | Độ trễ, giao dịch đang truyền | Đối chiếu lại cùng điểm cắt trước khi kết luận sai |
| Tổng lớp đúng nhưng nguồn chỗ theo nhóm bị vượt | Hạn ngạch dùng chung hay độc lập, chuyển hạn ngạch | Sửa phân bổ nguồn theo phê duyệt, không chỉ chỉnh tổng |

Chỉ tự động sửa khi loại sai lệch và quyền sửa đã được quy định rõ. Các trường hợp thay đổi quyền học, tranh chấp ưu tiên, vượt sức chứa thật hoặc thiếu hồ sơ gốc cần chuyển người có thẩm quyền.

Đặc biệt, không dùng cách “xóa bớt các đăng ký cuối cùng đến khi vừa sức chứa”. Thời điểm đến chỉ là một phần của chính sách; có thể còn ngoại lệ đã duyệt, nhóm ưu tiên hoặc cam kết hợp lệ khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đếm mọi lần đăng ký của CSDL201 ở mọi kỳ vào sĩ số CSDL201-A | Nhầm học phần với lớp học phần, kéo lịch sử vào hiện tại và báo hết chỗ giả | Khoanh cơ sở + kỳ + lớp + khoảng hiệu lực; chỉ đưa phân bổ của lớp đang xét vào R |
| Tính một người đã xác nhận trong cả R và H | Hồ sơ lời mời được giữ lại để lưu vết nhưng bị xem như giữ chỗ độc lập, làm U tăng giả một chỗ | Kiểm tra liên kết chuyển giữ chỗ thành đăng ký. Sai: R = 28, H = 3 sau chuyển đổi; đúng: R = 28, H = 2 với U vẫn bằng 30 |
| Cộng trả chỗ ngay khi sinh viên gửi yêu cầu hủy | Nhầm yêu cầu với quyết định có hiệu lực, có thể cấp thêm suất trong khi quyền học cũ còn tồn tại | Theo P-DK/2026.3, giữ phân bổ trong R tới khi hủy/rút hoàn tất và có hiệu lực giải phóng chỗ |
| Đối chiếu bộ đếm cũ với danh sách đăng ký mới rồi sửa ngay | Hai nguồn khác điểm cắt nên chênh lệch do độ trễ bị chẩn đoán thành mất dữ liệu | Dùng cùng ảnh chụp hoặc điểm xử lý; nếu chưa có, ghi chưa đủ căn cứ và không áp dụng đề nghị sửa |
| Chặn B âm về 0 ngay trong hồ sơ đối soát | Che mất việc vượt sức chứa, khiến lỗi cấp đôi trông như lớp vừa đủ | Giữ B có dấu và căn cứ C; ví dụ C = 28, U = 29 phải ghi B = −1 và chuyển thẩm quyền, dù màn hình người học hiện 0 |
| Đặt lại bộ đếm theo báo cáo cũ hoặc cộng/trừ lặp sau lỗi mạng | Không kiểm tra phiên bản và không nhận diện yêu cầu sửa, làm sai trạng thái đã có giao dịch mới | Gắn đề nghị sửa với điểm cắt/phiên bản; tính lại khi thay đổi; đọc lại và kiểm chứng phát lại yêu cầu không đổi kết quả |
| Xem kết quả phúc khảo hoặc công nhận tín chỉ là lệnh tự trả chỗ | Nhầm căn cứ học vụ với nghiệp vụ hủy/rút, có thể vừa giữ quyền học cũ vừa cấp suất cho người khác | Lưu quyết định làm căn cứ; chỉ giải phóng phân bổ sau nghiệp vụ điều chỉnh có hiệu lực theo đúng khóa, cơ sở và chính sách |

## 11. Lưu vết một lần sửa và tránh sửa lặp

Một hồ sơ đối soát nên giữ:

- Mã lần đối soát, phạm vi lớp/kỳ/cơ sở.
- Chính sách và phiên bản sức chứa được áp dụng.
- Điểm cắt, thời gian kiểm tra, trạng thái nguồn dữ liệu.
- C, R, H, B kỳ vọng, số lưu sẵn và chênh lệch.
- Các mã đăng ký/giữ chỗ gây sai lệch, không chỉ số tổng.
- Nguyên nhân đã xác minh, hành động và căn cứ phê duyệt.
- Dữ liệu trước/sau, người hoặc tác vụ thực hiện.
- Kết quả kiểm tra lại, hồ sơ ngoại lệ còn mở.

Khi sửa bộ đếm, ưu tiên đặt nó về kết quả tính từ tập dữ liệu đã xác minh ở một phiên bản xác định, thay vì phát lệnh “cộng thêm 2” không có điều kiện. Nếu có giao dịch mới phát sinh, phải tính lại hoặc áp dụng thay đổi với kiểm tra phiên bản để không ghi đè số mới.

Nếu sửa từ B = 3 về B = 1 xong rồi cùng yêu cầu được chạy lại, số vẫn phải là 1, không thành −1. Tính lặp an toàn là yêu cầu nghiệp vụ vì tác vụ vận hành có thể được gửi lại sau lỗi mạng hoặc chưa nhận được xác nhận.

Việc sửa chỗ không được tự động phát sinh thay đổi học phí, kết quả học tập hoặc thông báo đã hủy lớp nếu hành động thực tế chỉ là phục hồi thống kê.

## Checklist nghiệm thu / rà soát

Một lần đối soát được coi là đã giải quyết phạm vi khi:

- [ ] Ghi đúng cơ sở, kỳ, lớp, chính sách và phiên bản sức chứa; các nguồn cùng điểm cắt hoặc phần độ trễ được giải thích rõ.
- [ ] Liên kết được mỗi phân bổ đang hiệu lực với một đăng ký hoặc giữ chỗ hợp lệ; tách lần thi và đăng ký lịch sử khỏi R.
- [ ] Xác minh không phân bổ nào được tính đồng thời ở cả R và H; có căn cứ cho các lượt chuyển đổi.
- [ ] Kiểm tra cùng sinh viên không vô tình nhận nhiều phân bổ cho cùng lớp, kể cả khi tổng số vẫn khớp.
- [ ] Đối chiếu bộ đếm dẫn xuất với C − R − H ở phiên bản đã xác minh, ghi cả D trước và sau xử lý.
- [ ] Giữ giá trị B âm, nếu có, cùng ngoại lệ/biện pháp xử lý được ghi nhận; không tự hủy sinh viên để ép khớp.
- [ ] Chứng minh việc cấp tiếp tuân thủ ưu tiên chờ, hạn ngạch, lịch học và điều kiện theo chương trình của khóa tại đúng cơ sở.
- [ ] Kiểm tra phiên bản trước sửa, đọc lại sau sửa và phát lại yêu cầu không làm cấp hoặc trả chỗ thêm lần nữa.
- [ ] Giữ các hồ sơ chưa đủ căn cứ trong nhóm ngoại lệ, không “đóng thành công” chỉ vì tổng số đã khớp; hạn chế báo cáo ở dữ liệu cá nhân cần thiết.

Các tình huống nên được kiểm chứng khi triển khai quy trình:

- Hai yêu cầu cùng tranh chỗ cuối: tối đa một phân bổ mới.
- Xác nhận lời mời và hết hạn xảy ra ở ranh giới: chỉ một kết quả hợp lệ.
- Phát lại yêu cầu xác nhận/hủy: không cấp hoặc trả chỗ hai lần.
- Lời mời chuyển thành đăng ký: U không đổi.
- Thay đổi sức chứa giữa lúc đọc và sửa: không ghi đè bằng kết quả cũ.
- Một lớp nguồn trả chỗ khi chuyển lớp: quyền học không bị mất ngoài quy tắc.
- Kết quả phúc khảo/công nhận tín chỉ đến sau: không tự đổi phân bổ khi chưa có nghiệp vụ điều chỉnh.
- Hệ thống thống kê chậm: không chẩn đoán sai thành mất đăng ký.

## Bài thực hành

Năm ca dưới đây độc lập, tăng dần từ tính số đến thiết kế xử lý ngoại lệ; không tiếp tục cộng dồn vào ví dụ CSDL201-A. Trừ dữ kiện thay thế trong mỗi ca, áp dụng cách tính hiệu lực của P-DK/2026.3 tại cùng điểm cắt.

**Bài 1 — Ca A: Tính số cơ bản.** Lớp có C = 40, 35 đăng ký chính thức, trong đó hai sinh viên đã gửi yêu cầu hủy nhưng chưa được chấp thuận. Có ba giữ chỗ còn hạn và năm người chờ chưa được mời. Bộ đếm ghi còn bốn chỗ. Lập một dòng kết quả gồm R, H, B, D và hướng cấp số chỗ còn lại.

**Bài 2 — Ca B: Loại đếm trùng.** C = 25, có 23 đăng ký chính thức và hai hồ sơ lời mời. Một lời mời chưa được xác nhận, còn hạn. Lời mời còn lại đã chuyển thành một trong 23 đăng ký chính thức. Bộ đếm ghi hết chỗ. Tính H, B và D; kết luận bộ đếm có khớp không, đồng thời nêu hai căn cứ phải kiểm tra trước khi sửa.

**Bài 3 — Ca C: Công nhận tín chỉ.** Lớp có C = 30, đang có R = 29, H = 1. Một quyết định công nhận tín chỉ vừa được ban hành cho sinh viên trong R. Bộ đếm tự tăng số chỗ trống lên một. Chỉ ra bước nghiệp vụ còn thiếu, tính B đúng trước bước đó và viết một tiêu chí Given–When–Then để không trả chỗ sớm.

**Bài 4 — Ca D: Thay đổi sức chứa.** Tại điểm cắt cũ, C = 30 và U = 29. Sau đó quyết định giảm C xuống 28 có hiệu lực. Một báo cáo vẫn hiển thị còn một chỗ. Tính B ở điểm cắt mới khi U chưa đổi; quyết định có được chỉ sửa về 0 rồi đóng hồ sơ không. Đề xuất ba hành động cho hồ sơ ngoại lệ mà không tự loại sinh viên.

**Bài 5 — Ca E: Tổng hợp điều kiện và danh sách chờ.** CT-K24/2 yêu cầu đã đạt học phần X trước khi học Y. Sinh viên K24 đang chờ lớp Y, sau phúc khảo được công nhận đạt X. Lớp Y hiện hết chỗ. Quyết định có được cấp ngay đăng ký chính thức không; viết luồng xét khi sau đó có một chỗ được trả hợp lệ, gồm kiểm tra hiệu lực kết quả, lịch, ưu tiên và xử lý trường hợp chỗ bị luồng khác cấp trước.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1 — Ca A:** R vẫn là 35 vì hai yêu cầu hủy chưa hoàn tất. H = 3, B = 40 − 35 − 3 = 2. D = 4 − 2 = +2. Danh sách chờ không chiếm thêm năm chỗ, nhưng hai chỗ chưa phân bổ phải được xét cấp theo thứ tự và điều kiện của danh sách chờ, không mở trực tiếp cho người mới.

**Bài 2 — Ca B:** Chỉ một lời mời còn là giữ chỗ độc lập, nên H = 1. B = 25 − 23 − 1 = 1, D = 0 − 1 = −1. Bộ đếm hết chỗ không khớp và có dấu hiệu đã trừ lặp lời mời chuyển đổi. Cần kiểm tra (1) liên kết lời mời đã chuyển thành đúng một trong 23 đăng ký và (2) các nguồn ở cùng điểm cắt, lời mời còn lại thực sự còn hạn trước khi sửa; không tính 23 + 2 một cách máy móc.

**Bài 3 — Ca C:** Công nhận tín chỉ chưa chấm dứt đăng ký. Cần nghiệp vụ hủy/rút/điều chỉnh có hiệu lực theo chính sách và đóng phân bổ tương ứng. Cho tới khi đó R = 29, H = 1, B = 0. Tiêu chí: Given quyết định công nhận đã có nhưng đăng ký còn hiệu lực; When cập nhật căn cứ học vụ; Then không tăng B và không cấp chỗ mới dựa chỉ trên quyết định công nhận. Lý do là căn cứ không thay thế giao dịch kết thúc quyền học.

**Bài 4 — Ca D:** Không được đóng hồ sơ bằng cách đổi về 0. Tại mốc sau giảm sức chứa, B = 28 − 29 = −1. Ba hành động: (1) xác minh quyết định, thời điểm hiệu lực và tập phân bổ tại điểm cắt mới; (2) ghi vượt một chỗ với B có dấu, bảo vệ việc cấp mới theo quy trình được duyệt; (3) chuyển người có thẩm quyền quyết định phương án sức chứa/quyền học, lưu căn cứ và đối soát lại sau quyết định. Màn hình có thể hiển thị 0, nhưng hồ sơ vẫn giữ −1; không tự chọn người để loại.

**Bài 5 — Ca E:** Không cấp ngay khi lớp hết chỗ: thỏa tiên quyết chỉ giúp sinh viên đủ điều kiện được xét, không tạo chỗ. Khi có chỗ được trả hợp lệ, xác minh hiệu lực quyết định phúc khảo và điều kiện CT-K24/2 tại cơ sở áp dụng, kiểm tra lại lịch và ưu tiên theo P-DK/2026.3, rồi mới cấp lời mời/giữ chỗ trong giới hạn sức chứa. Nếu một luồng khác đã cấp chỗ trước, không hứa suất thứ hai; đọc lại trạng thái và giữ/xử lý vị trí chờ đúng chính sách. Khi xác nhận lời mời, kiểm tra lại điều kiện có thể thay đổi và chuyển cùng một phân bổ H sang R, không cộng thêm U.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mỗi sinh viên chỉ đếm một lần” vẫn chưa đủ làm quy tắc đối soát nếu thiếu phạm vi lớp và kỳ?
2. D = 0 có chứng minh mọi quyền chiếm chỗ đều hợp lệ không? Nêu một tình huống không phát hiện được bằng tổng số.
3. Khi một giữ chỗ chuyển thành đăng ký, R, H và U phải biến đổi như thế nào và vì sao?
4. Hai báo cáo ghi cùng giờ xuất có chắc cùng điểm cắt giao dịch không? Cần thêm căn cứ gì?
5. Tại ranh giới hết hạn, vì sao không thể chỉ tăng B rồi để lời mời cũ tiếp tục được xác nhận?
6. Báo cáo tổng hợp gửi bộ phận điều phối cần số chỗ, nhưng có cần kèm điểm phúc khảo và chi tiết thanh toán từng sinh viên không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một sinh viên có thể có nhiều lần đăng ký hợp lệ ở các lớp hoặc kỳ khác nhau. Phải khoanh cơ sở, kỳ và lớp rồi kiểm tra phân bổ, nếu không sẽ gộp nhầm lịch sử hoặc bỏ mất quyền chiếm chỗ ở một lớp khác.
2. Không. Ví dụ một sinh viên bị gán hai phân bổ và sinh viên hợp lệ khác thiếu một phân bổ khiến tổng vẫn khớp. Phải kiểm tra định danh, liên kết và quyền học chứ không chỉ C − R − H.
3. Với một suất chuyển đổi, R tăng 1, H giảm 1, U không đổi. Đó là chuyển trạng thái của cùng quyền chiếm chỗ, không phải cấp thêm một suất mới.
4. Không chắc: hai nguồn có thể cập nhật đến các giao dịch khác nhau dù giờ xuất giống nhau. Cần ảnh chụp nhất quán hoặc bằng chứng cả hai đã xử lý tới cùng điểm cắt và xác định các giao dịch đang dở dang.
5. Cả người dùng lời mời cũ lẫn người nhận suất mới có thể được cam kết cùng một chỗ. Thu hồi quyền xác nhận cũ và cập nhật phân bổ phải cùng tuân theo quy tắc ranh giới, bảo đảm chỉ một kết quả chiếm chỗ hợp lệ.
6. Không cần công khai các chi tiết đó trong báo cáo tổng hợp. Chỉ dùng mã hồ sơ và căn cứ cần thiết để truy vết; người được phân quyền xử lý ngoại lệ mới tra cứu phần liên quan, vì đối soát chỗ không đòi hỏi phổ biến toàn bộ hồ sơ học vụ/tài chính.

</details>

## 14. Ghi nhớ

Đối soát số chỗ là đối chiếu **quyền chiếm chỗ đang có hiệu lực**, không phải đếm dòng đăng ký, số sinh viên từng học hoặc số lần thi.

Một kết quả đáng tin phải trả lời cùng lúc bốn điều: **đúng lớp và kỳ, đúng thời điểm, đúng phiên bản chính sách, đúng phân bổ không trùng**. Sửa bộ đếm chỉ là bước cuối sau khi những căn cứ đó đã được kiểm chứng.

## Tài liệu tham khảo

- **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung quy định về đăng ký học tập, tổ chức đào tạo và công nhận kết quả; đối chiếu quy chế của cơ sở và văn bản còn hiệu lực trước khi xây quy tắc chiếm chỗ. Nguồn chính thức: [Cổng thông tin Bộ GDĐT](https://moet.gov.vn), tra theo số hiệu văn bản. Văn bản này không phải nguồn cho quy tắc giữ chỗ 10 phút giả định trong bài.
- **Oracle PeopleSoft Campus Solutions — PeopleSoft Student Records, nội dung Managing Enrollment và Enrollment Processing.** Tra cứu cách phân biệt class enrollment capacity, wait list capacity, trạng thái đăng ký và xử lý danh sách chờ để đối chiếu các trường hợp đếm chỗ. Nguồn chính thức: [Oracle Help Center](https://docs.oracle.com), chọn tài liệu Campus Solutions và đúng phiên bản triển khai; không coi quy tắc của sản phẩm là chính sách bắt buộc của mọi trường.
- **1EdTech — EDU-API Specification.** Tra cứu mô hình học phần/lớp mở, đăng ký và định danh liên kết khi trao đổi dữ liệu giáo dục; dùng để kiểm tra không gộp nhầm đối tượng hay mất liên kết giữa các nguồn đối soát, không thay thế chính sách sức chứa của cơ sở. Nguồn chính thức: [1EdTech Consortium](https://www.1edtech.org), tìm EDU-API Specification.
