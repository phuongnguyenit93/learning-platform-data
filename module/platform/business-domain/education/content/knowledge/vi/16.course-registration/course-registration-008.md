# Đăng ký nhiều học phần với kết quả thành công một phần

> **Trọng tâm bài học:** Xác định kết quả riêng cho từng mục hoặc nhóm đăng ký, đồng thời giữ nhất quán suất lớp, lịch và tải học tập của sinh viên. **Nguyên tắc cốt lõi:** Mục độc lập đủ điều kiện được giữ lại, nhưng một nhóm bắt buộc chỉ được xác nhận khi toàn bộ thành phần hợp lệ theo chương trình của đúng khóa, cơ sở đào tạo và phiên bản chính sách áp dụng.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, yêu cầu nhiều mục, lần đăng ký và lần thi khi đọc một biên nhận.
- Xác định đơn vị xác nhận độc lập, nhóm bắt buộc và thứ tự ưu tiên có thể làm thay đổi kết quả đăng ký.
- Tính tải tín chỉ sau mỗi quyết định và phân loại mục xác nhận, vào chờ, bị từ chối hoặc chưa rõ kết quả.
- Thiết kế biên nhận và bằng chứng quyết định cho tiên quyết, trùng lịch, tranh suất cuối, học lại và công nhận tín chỉ.
- Kiểm chứng gửi lại, chuyển chờ và thay đổi sau phúc khảo mà không tạo trùng hồ sơ hoặc làm mất đăng ký hợp lệ.

## 1. Bối cảnh và mục tiêu nghiệp vụ

Trong một đợt đăng ký, sinh viên thường chọn nhiều lớp học phần rồi gửi cùng lúc. Đến thời điểm xử lý, có lớp vẫn còn chỗ, có lớp đã đủ sĩ số, có học phần chưa đạt điều kiện tiên quyết và có lớp trùng lịch. Nếu cơ sở đào tạo cho phép **thành công một phần**, hệ thống phải giữ những đăng ký đã hợp lệ và trả kết quả riêng cho những mục còn lại.

Ví dụ, sinh viên chọn bảy mục nhưng chỉ hai mục được xác nhận. Màn hình không thể chỉ báo “Gửi thành công”, cũng không được báo “Đăng ký thất bại” cho toàn bộ yêu cầu. Cần chỉ rõ:

- Đã được xác nhận vào lớp nào, bao nhiêu tín chỉ.
- Mục nào vào danh sách chờ và có thực sự giữ chỗ hay không.
- Mục nào bị từ chối, do quy tắc nào và có thể xử lý tiếp ra sao.
- Mục nào chưa rõ kết quả do gián đoạn xử lý, cần tra cứu thay vì tạo đăng ký mới.

Bài học tập trung vào nghiệp vụ giao dịch đăng ký trong quản lý đào tạo: lựa chọn ranh giới xác nhận, áp dụng chương trình theo khóa, xử lý phụ thuộc giữa các mục và đối soát kết quả. Nó không thay thế phân tích chương trình đào tạo, kết quả học tập, lịch học hoặc công nợ; các phân hệ đó cung cấp dữ liệu và quy tắc cho quyết định đăng ký.

> Toàn bộ tên trường, mã học phần và chính sách trong tình huống dưới đây là giả định để học tập. Không dùng các ngưỡng và cách xử lý này như quy định chung cho mọi cơ sở đào tạo.

## 2. Phân biệt đúng các đối tượng

| Đối tượng | Ý nghĩa trong nghiệp vụ | Điểm dễ nhầm |
|---|---|---|
| Học phần | Đơn vị trong chương trình đào tạo, có mã, số tín chỉ và điều kiện học tập | Học phần không phải một chỗ ngồi cụ thể |
| Lớp học phần | Lần tổ chức giảng dạy một học phần trong kỳ học, có lịch, sĩ số và đối tượng được đăng ký | Hai lớp của cùng học phần có thể có lịch và suất khác nhau |
| Kỳ học | Khoảng tổ chức đào tạo mà đăng ký sẽ thuộc về | Một kỳ có thể có nhiều đợt đăng ký, bổ sung và rút học phần |
| Chương trình áp dụng | Phiên bản chương trình gắn với khóa và hồ sơ đào tạo của sinh viên | Không dùng mặc định chương trình mới nhất cho tất cả sinh viên |
| Yêu cầu đăng ký nhiều mục | Một lần gửi tập hợp lựa chọn để xử lý | Một yêu cầu không nhất thiết là một giao dịch tất cả-hoặc-không |
| Mục yêu cầu | Một lựa chọn lớp hoặc một nhóm lựa chọn phải đi cùng nhau | Không mặc định một dòng giao diện luôn là đơn vị xác nhận độc lập |
| Lần đăng ký | Hồ sơ sinh viên đăng ký học phần qua lớp học phần, có định danh và vòng đời riêng | Một lần gửi lại yêu cầu không được tạo thêm lần đăng ký |
| Lần thi | Một lần dự thi hoặc được ghi nhận kết quả đánh giá theo quy chế thi | Thi lại không mặc nhiên phải tạo lần đăng ký học lại |

Một sinh viên có thể có lần đăng ký học phần ở kỳ trước với kết quả không đạt và lần đăng ký học lại ở kỳ hiện tại. Trong mỗi lần đăng ký, việc tổ chức các lần thi là nghiệp vụ riêng. Cần tra đúng hồ sơ khi kiểm tra học lại, cải thiện điểm hay thi lại.

Nếu học phần có lớp lý thuyết và nhóm thực hành bắt buộc, đơn vị xử lý có thể là một nhóm gồm cả hai. Xác nhận riêng lý thuyết nhưng để thực hành thất bại có thể tạo một đăng ký không có khả năng học thực tế.

## 3. Chốt hợp đồng “thành công một phần”

Trước khi viết luồng xử lý, cơ sở đào tạo phải quyết định các nội dung sau.

### 3.1. Ranh giới được phép thành công độc lập

Có ba lựa chọn thường gặp:

1. **Tất cả-hoặc-không:** toàn bộ danh sách phải hợp lệ mới xác nhận.
2. **Độc lập theo mục:** mục nào đủ điều kiện thì xác nhận, mục khác bị từ chối hoặc vào chờ.
3. **Độc lập theo nhóm ràng buộc:** các nhóm độc lập được xử lý riêng, nhưng các thành phần trong một nhóm phải cùng thành công.

Bài này dùng lựa chọn thứ ba. Một nhóm chỉ gồm một lớp thông thường vẫn được coi là một mục. Nhóm lý thuyết và thực hành bắt buộc là một mục có nhiều thành phần.

Một điều kiện **tiên quyết** yêu cầu học phần trước đã được công nhận hoàn thành. Việc chọn cả hai học phần trong cùng yêu cầu không làm điều kiện đó được thỏa mãn. Nếu chương trình cho phép học đồng thời theo quan hệ **song hành**, phải mô tả riêng cách kiểm tra và cách nhóm các đăng ký phụ thuộc.

### 3.2. Khi nào đã được xác nhận

Theo chính sách ví dụ, một mục chỉ được coi là xác nhận khi cùng bảo đảm:

- Có lần đăng ký được ghi nhận đúng sinh viên, lớp, kỳ và chương trình áp dụng.
- Suất của lớp đã được phân bổ cho sinh viên.
- Tổng tín chỉ và lịch học của sinh viên vẫn hợp lệ sau xác nhận.
- Mọi thành phần bắt buộc trong nhóm đã được ghi nhận nhất quán.
- Có bằng chứng quyết định và định danh để người học tra cứu lại.

Nếu có cơ chế giữ chỗ tạm, cần một trạng thái riêng như `HELD`, thời điểm hết hạn và điều kiện chuyển sang xác nhận. Không gọi giữ chỗ là đăng ký hoàn tất nếu sinh viên còn phải làm thêm bước quyết định.

### 3.3. Thứ tự xử lý là một quy tắc nghiệp vụ

Khi nhiều mục cùng tranh hạn mức tín chỉ còn lại hoặc trùng lịch với nhau, thứ tự xử lý có thể thay đổi kết quả. Cần thống nhất một cách rõ ràng:

- Theo thứ tự ưu tiên sinh viên đã xác nhận.
- Theo nhóm học phần bắt buộc trước tự chọn.
- Hoặc theo một cơ chế phân bổ chính thức khác của trường.

Không để thứ tự ngẫu nhiên của xử lý song song trở thành quy tắc chọn học phần thay sinh viên. Nếu cho phép xử lý song song, kết quả vẫn phải tuân theo cơ chế ưu tiên đã công bố.

Ưu tiên trong một yêu cầu cũng không đương nhiên cho sinh viên quyền vượt lên trước yêu cầu của người khác. Cách phân xử suất giữa nhiều người phải có quy định riêng.

## 4. Bộ chính sách và dữ liệu áp dụng trong ví dụ

Cơ sở giả định **Trường Đại học Minh Hòa**, mã `MHU`, có:

| Thành phần | Phiên bản dùng trong tình huống |
|---|---|
| Chương trình | `CNTT-K2025-v2`, đã được gán cho hồ sơ đào tạo của sinh viên khóa 2025 |
| Chính sách đăng ký | `MHU-DK-2026.2`, áp dụng cho đợt đăng ký chính kỳ `HK1-2026-2027` |
| Quy tắc xét kết quả học tập | `MHU-KQ-2026.1`, dùng kết quả chính thức và quyết định công nhận còn hiệu lực |
| Biểu phí | `MHU-HP-2026.1`, tính nghĩa vụ từ các đăng ký đã xác nhận; danh sách chờ chưa phát sinh học phí |

Các quy tắc liên quan của `MHU-DK-2026.2`:

1. Cho phép kết quả thành công một phần theo mục hoặc nhóm bắt buộc.
2. Xét các mục theo thứ tự ưu tiên mà sinh viên gửi và đã được hệ thống chấp nhận.
3. Sinh viên trong tình huống được đăng ký tối đa 18 tín chỉ xác nhận trong kỳ.
4. Điều kiện tiên quyết phải được hoàn thành theo `CNTT-K2025-v2`; chỉ đăng ký học cùng kỳ không đủ.
5. Không chấp nhận giao nhau giữa các buổi học bắt buộc trong cùng khoảng tuần học. Phải xét cả ngày, giờ và khoảng ngày hoặc tuần diễn ra, không chỉ tên thứ trong tuần.
6. Lớp hết chỗ có thể nhận vào danh sách chờ nếu sinh viên đồng ý. Vào chờ không giữ suất và không tính vào 18 tín chỉ xác nhận.
7. Học phần đã có tín chỉ được công nhận còn hiệu lực không được đăng ký lại trong đợt này, trừ khi có ngoại lệ đã phê duyệt.
8. Học lại do không đạt được phép nếu không còn lần đăng ký đang hoạt động trùng học phần trong cùng kỳ.
9. Khi hồ sơ phúc khảo chưa có quyết định chính thức, sử dụng kết quả chính thức đang có hiệu lực. Nếu kết quả thay đổi sau đó, mở xử lý rà soát, không âm thầm xóa đăng ký đã xác nhận.
10. Một nhóm lý thuyết và thực hành bắt buộc phải được xác nhận cùng nhau.

Đây là các quy tắc riêng của tình huống, không phải khẳng định rằng mọi trường đều dùng cùng cách tính tải học tập, điều kiện học lại hoặc hiệu lực phúc khảo.

### Hồ sơ đầu vào

Sinh viên `SV25031`:

- Theo chương trình `CNTT-K2025-v2`.
- Đã có 9 tín chỉ xác nhận trong `HK1-2026-2027`.
- Không có hạn chế đăng ký đang hiệu lực; hồ sơ công nợ không chặn đợt này.
- Đã đạt học phần nhập môn lập trình.
- Chưa hoàn thành học phần cơ sở dữ liệu.
- Có kết quả không đạt chính thức đối với `INT240`; phúc khảo đang chờ quyết định.
- Đã được công nhận tín chỉ `ENG210` theo quyết định `CN-117` còn hiệu lực.
- Có một lớp đã xác nhận học thứ Tư từ 08:00 đến 09:50, tuần 1–15.

Các mục gửi theo thứ tự ưu tiên:

| Ưu tiên | Lựa chọn | Tín chỉ | Dữ kiện quyết định |
|---|---|---:|---|
| 1 | `INT201-01`: Cơ sở dữ liệu | 3 | Còn chỗ; tiên quyết nhập môn lập trình đã đạt; không trùng lịch |
| 2 | `INT210-02`: Phát triển ứng dụng web | 3 | Yêu cầu đã hoàn thành `INT201` trước khi học |
| 3 | `INT220-01`: Mạng máy tính | 3 | Học thứ Tư 09:00–10:50, tuần 1–15; giao với lớp đang học |
| 4 | `MAT230-01`: Toán rời rạc | 3 | Có một suất lúc xem trước, nhưng người khác xác nhận suất đó trước |
| 5 | `ENG210-03`: Tiếng Anh chuyên ngành | 3 | Đã có tín chỉ được công nhận, không có ngoại lệ đăng ký lại |
| 6 | `INT240-02`: Cấu trúc dữ liệu, học lại | 3 | Kết quả không đạt đang có hiệu lực; đủ các điều kiện còn lại |
| 7 | `INT250`: Công nghệ phần mềm, nhóm lý thuyết và thực hành | 4 | Cả hai thành phần còn chỗ, không trùng lịch; vượt tải nếu xét sau mục 6 |

Không có xung đột lịch nào khác trong dữ liệu giả định. Các dữ kiện “còn chỗ” của mục 1, 6 và 7 là trạng thái tại lúc xử lý; riêng mục 4 minh họa thay đổi giữa xem trước và xác nhận.

## 5. Luồng nghiệp vụ từ gửi yêu cầu đến biên nhận

Sơ đồ phân biệt lỗi toàn yêu cầu, quyết định từng mục và kết quả chưa rõ cần đối soát. Nhánh danh sách chờ chỉ được dùng khi các điều kiện học vụ còn lại đạt và có lựa chọn vào chờ hợp lệ; không dùng chờ để bỏ qua tiên quyết hay tải học tập.

Nếu một mục chưa rõ kết quả có thể đã chiếm suất, tải hoặc lịch, không được mặc định nó chưa có tác động để xác nhận mục sau. Chỉ tiếp tục các đơn vị chứng minh được là an toàn; phần phụ thuộc phải dừng ở `NOT_PROCESSED` cho tới khi đối soát đủ căn cứ.

```mermaid
flowchart TD
    A["Nhận mã yêu cầu và danh sách có ưu tiên"] --> B{"Yêu cầu hợp lệ và không phải gửi lại?"}
    B -->|Không| C["Trả lỗi mức yêu cầu hoặc biên nhận đã có"]
    B -->|Có| D["Chốt chương trình, chính sách và nhóm bắt buộc"]
    D --> E["Xét mục kế tiếp trên hồ sơ sinh viên hiện có"]
    E --> F{"Đủ điều kiện học vụ, tải và lịch?"}
    F -->|Không| G["Từ chối mục, giữ nguyên tải và lịch"]
    F -->|Có| H{"Phân bổ được suất cho toàn đơn vị?"}
    H -->|Có| I["Xác nhận lần đăng ký, suất và tải nhất quán"]
    H -->|Không| J["Vào chờ nếu được phép, nếu không thì từ chối"]
    H -->|Chưa rõ kết quả| K["Ghi nhận cần đối soát, không tự tạo lần đăng ký mới"]
    G --> L{"Còn mục chưa xét?"}
    I --> L
    J --> L
    K --> L
    L -->|Có và còn xử lý được| E
    L -->|Không hoặc phải dừng| M["Tổng hợp biên nhận, chỉ rõ phần đã biết và phần còn tồn"]
```

### Bước 1: Kiểm tra mức yêu cầu

Kiểm tra sinh viên, kỳ học, đợt đăng ký, định dạng danh sách và quyền thực hiện. Xác định phiên bản chính sách và chương trình áp dụng.

Ví dụ lỗi mức yêu cầu:

- Đợt đăng ký đã đóng và không có quyền bổ sung.
- Yêu cầu thuộc một kỳ khác với các lớp được chọn.
- Không xác định được hồ sơ đào tạo hoặc chương trình áp dụng.
- Một mã yêu cầu đã dùng nhưng được gửi lại với nội dung khác.

Các lỗi này có thể ngăn toàn bộ yêu cầu trước khi tạo bất kỳ xác nhận nào. Cần phân biệt với lỗi học vụ của riêng một mục.

Nếu yêu cầu đã được nhận hợp lệ nhưng đợt đăng ký đóng trong lúc đang xử lý, chính sách phải xác định dùng thời điểm nhận hay thời điểm xác nhận từng mục. Trong ví dụ, yêu cầu được nhận trong hạn và hoàn tất trong cùng cửa sổ nên không phát sinh tranh chấp này.

### Bước 2: Chuẩn hóa các mục và nhóm bắt buộc

Gắn định danh ổn định cho từng mục, giữ thứ tự ưu tiên, nhận diện trùng lựa chọn và nhóm lý thuyết–thực hành.

- Hai dòng cùng lớp không được tạo hai lần đăng ký.
- Hai lớp khác nhau của cùng học phần không được tự hiểu là hai nhu cầu độc lập.
- Nếu sinh viên muốn lớp thay thế, cần biểu diễn thành “ưu tiên lớp A, không được thì chọn B”, không phải hai đăng ký cùng lúc.
- Nhóm bắt buộc phải thể hiện đủ thành phần trước khi quyết định.

Việc kiểm tra sơ bộ giúp sinh viên sửa lựa chọn, nhưng không bảo đảm suất còn tồn tại đến khi xác nhận.

### Bước 3: Xét từng đơn vị xác nhận

Với mỗi mục hoặc nhóm theo thứ tự:

1. Đọc trạng thái đào tạo hiện có và các mục trước đã xác nhận.
2. Kiểm tra điều kiện tiên quyết, công nhận tín chỉ, học lại và hạn chế cá nhân.
3. Kiểm tra lịch với lớp đã có và lớp vừa được xác nhận trong cùng yêu cầu.
4. Tính tải học tập sau khi thêm mục.
5. Kiểm tra suất thực tế và quy tắc phân bổ tại thời điểm xác nhận.
6. Ghi nhận xác nhận hoặc kết quả khác của mục đó.

Khi một mục bị từ chối, không cộng tín chỉ và lịch của nó vào trạng thái dùng để xét mục sau. Với chính sách ví dụ, mục vào danh sách chờ cũng không làm tăng tải học tập đã xác nhận.

Các quyết định vẫn phải nhất quán nếu chính sinh viên gửi thêm yêu cầu ở một thiết bị khác. Chỉ xét đúng thứ tự trong một yêu cầu nhưng bỏ qua đăng ký đồng thời của cùng sinh viên có thể làm vượt 18 tín chỉ hoặc tạo lịch trùng.

### Bước 4: Bảo vệ ranh giới xác nhận

Ở mức nghiệp vụ, cần bảo đảm không xảy ra tình trạng:

- Có lần đăng ký xác nhận nhưng chưa được phân bổ suất.
- Đã trừ suất nhưng không có sinh viên nào được ghi nhận.
- Xác nhận được lý thuyết trong khi thực hành bắt buộc thất bại.
- Hai yêu cầu của cùng sinh viên cùng dùng một phần hạn mức tín chỉ còn lại.
- Hai sinh viên cùng được xác nhận cho suất cuối trong lớp không cho phép vượt sĩ số.

Cách thực hiện kỹ thuật có thể khác nhau, nhưng bằng chứng sau xử lý phải chứng minh được các bất biến này. Nếu một thành phần trong nhóm lỗi trước khi nhóm hoàn tất, các thay đổi chưa xác nhận của nhóm phải được hủy hoặc giải phóng. Không lấy suất của một mục độc lập đã thành công để bù cho lỗi của mục khác.

### Bước 5: Tổng hợp kết quả và cho phép tra cứu

Biên nhận cần có kết quả từng mục, trạng thái xử lý chung, tổng tín chỉ đã xác nhận sau giao dịch và thời điểm chốt.

Một lần gửi thành công về mặt truyền nhận chưa chứng minh rằng sinh viên đã được nhận vào lớp. Nếu gửi thông báo hoặc tính học phí chưa xong, phải thể hiện trạng thái riêng của các việc đó, không đổi một đăng ký đã xác nhận thành thất bại chỉ vì thông báo bị lỗi.

## 6. Sản phẩm mẫu: biên nhận thành công một phần

Kịch bản đầu-cuối sử dụng hồ sơ `SV25031` của MHU trong `HK1-2026-2027`: đã có 9 tín chỉ, giới hạn 18, chương trình `CNTT-K2025-v2` và chính sách `MHU-DK-2026.2`. Sinh viên gửi yêu cầu `REG-SV25031-001` với bảy mục theo thứ tự ở mục 4, đồng ý vào chờ cho `MAT230-01`; cơ sở đào tạo kiểm tra từng đơn vị theo mục 5 rồi cấp biên nhận sau đây. Các kết quả chính thức, lịch và quyết định công nhận đầu vào vẫn giữ nguyên trong suốt lần xử lý mẫu.

| Mục | Kết quả | Lý do hoặc bằng chứng | Tín chỉ xác nhận sau mục |
|---|---|---|---:|
| `INT201-01` | `CONFIRMED` | Đủ điều kiện; có lần đăng ký và suất được phân bổ | 12 |
| `INT210-02` | `REJECTED` | `PREREQUISITE_NOT_COMPLETED`: `INT201` mới đăng ký, chưa hoàn thành | 12 |
| `INT220-01` | `REJECTED` | `SCHEDULE_CONFLICT`: giao với lớp đã xác nhận trong tuần 1–15 | 12 |
| `MAT230-01` | `WAITLISTED` | Hết suất lúc xác nhận; sinh viên đã đồng ý vào chờ | 12 |
| `ENG210-03` | `REJECTED` | `CREDIT_ALREADY_RECOGNIZED`: quyết định `CN-117` đang hiệu lực | 12 |
| `INT240-02` | `CONFIRMED` | Được học lại theo kết quả chính thức đang hiệu lực | 15 |
| Nhóm `INT250` | `REJECTED` | `CREDIT_LIMIT_EXCEEDED`: 15 + 4 = 19, vượt 18 | 15 |

Biên nhận tổng hợp:

- 2 mục xác nhận, bổ sung 6 tín chỉ.
- 1 mục vào danh sách chờ, chưa có suất và chưa được tính học phí.
- 4 mục bị từ chối.
- Tổng tải xác nhận của kỳ sau xử lý: **9 + 3 + 3 = 15 tín chỉ**.
- Yêu cầu đã xử lý xong, kết quả xác nhận là **thành công một phần**.

Nhóm `INT250` bị từ chối trước khi xác nhận nên không được giữ lại lớp lý thuyết hoặc nhóm thực hành nào. Việc còn chỗ trong cả hai thành phần không loại bỏ điều kiện tải học tập.

Nếu sinh viên đổi ưu tiên để xét `INT250` trước `INT240`, sau mục `INT201` tải là 12; nhóm 4 tín chỉ có thể được nhận thành 16, rồi học lại 3 tín chỉ bị từ chối vì thành 19. Đây là lý do thứ tự phải được công khai và gắn với nội dung yêu cầu, không thay đổi ngầm khi xử lý.

### Phân tích thiết kế và nghiệm thu sản phẩm

1. **Biên nhận từng mục thay vì một cờ thành công chung:** Bảng trên cùng JSON ở mục 10.2 là đầu ra hoàn chỉnh của cùng yêu cầu; tổng 2 xác nhận + 1 chờ + 4 từ chối khớp bảy đơn vị đã gửi. Nhờ vậy sinh viên biết lựa chọn nào còn cần xử lý mà không gửi lại toàn bộ.
2. **Tải được cập nhật sau từng xác nhận:** Chỉ `INT201` và `INT240` làm tải tăng từ 9 lên 15. Không cộng `MAT230` đang chờ hay các mục bị từ chối, nên có thể giải thích được lý do nhóm `INT250` vượt tải dự kiến 19.
3. **Ranh giới nhóm không bị phá bởi thành công một phần:** `INT250` có hai thành phần nhưng vẫn là một đơn vị quyết định, tính 4 tín chỉ một lần. Thành công một phần chỉ áp dụng giữa các đơn vị độc lập, không phải quyền bỏ qua thực hành bắt buộc.
4. **Ngoại lệ có bằng chứng riêng:** Suất `MAT230` bị người khác nhận trước là trường hợp biên giữa xem trước và xác nhận; biên nhận trả hồ sơ chờ `WL-25031-031`, không trả một lần đăng ký xác nhận giả. Phúc khảo chưa có quyết định không thay kết quả chính thức của `INT240`.

| Điều kiện đầu vào (Given) | Sự kiện (When) | Kết quả nghiệm thu (Then) |
|---|---|---|
| Đã đạt nhập môn, `INT201-01` còn suất và tải đang 9 | Xét mục 1 | Có đúng lần đăng ký `ENR-25031-101`, suất tương ứng và tải 12 |
| `INT201` vừa được đăng ký nhưng chưa hoàn thành | Xét `INT210-02` | Từ chối thiếu tiên quyết; không ảnh hưởng lần đăng ký `INT201` |
| `MAT230-01` hết suất lúc xét, đã đồng ý vào chờ | Xét mục 4 | Tạo một hồ sơ chờ, không giữ suất, không tăng tải hay phát sinh học phí theo chính sách mẫu |
| Tải đã là 15, nhóm `INT250` cần 4 tín chỉ | Xét mục 7 | Từ chối cả nhóm vì dự kiến 19 lớn hơn 18; không giữ riêng thành phần nào |
| Yêu cầu đã hoàn tất nhưng sinh viên mất phản hồi | Gửi lại đúng mã và nội dung | Trả cùng biên nhận, không tạo thêm hồ sơ, suất hay nghĩa vụ học phí |

## 7. Thiết kế trạng thái mà không đánh đồng các kết quả

### 7.1. Hai chiều trạng thái của yêu cầu

Nên tách **tiến độ xử lý** khỏi **kết quả xác nhận**:

| Chiều | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Tiến độ | `RECEIVED`, `PROCESSING`, `COMPLETED`, `RECONCILING` | Yêu cầu đang ở bước nào, còn kết quả nào chưa xác định |
| Kết quả xác nhận | `ALL_CONFIRMED`, `PARTIALLY_CONFIRMED`, `NONE_CONFIRMED` | Có bao nhiêu đơn vị yêu cầu đã được xác nhận |

`COMPLETED` không có nghĩa là tất cả được nhận. Một yêu cầu có toàn bộ mục vào chờ vẫn có thể đã xử lý xong nhưng chưa có đăng ký xác nhận nào.

Khi còn mục chưa rõ kết quả, có thể hiển thị số mục đã biết nhưng không gắn nhãn “đã xử lý xong”. Không tính mục chưa rõ là bị từ chối để cho sinh viên bấm gửi lại như một lựa chọn mới.

### 7.2. Trạng thái từng mục

| Trạng thái | Ý nghĩa và điều kiện |
|---|---|
| `CONFIRMED` | Đã có đăng ký và suất hợp lệ; trả định danh lần đăng ký |
| `WAITLISTED` | Đã vào chờ; trả định danh hồ sơ chờ và quy tắc tiếp nhận suất |
| `REJECTED` | Không được xác nhận theo một điều kiện đã xác định |
| `NOT_PROCESSED` | Chưa xét, ví dụ phần còn lại dừng vì sự cố toàn yêu cầu |
| `UNKNOWN` | Chưa đủ bằng chứng để kết luận đã xác nhận hay chưa; cần đối soát |
| `ALREADY_CONFIRMED` | Không tạo mới vì lần đăng ký mục tiêu đã tồn tại; trả hồ sơ hiện có |

`ALREADY_CONFIRMED` cần được giải thích rõ trong hợp đồng kết quả: có thể giúp sinh viên đạt mục tiêu nhưng không tính là một đăng ký mới hay thêm tín chỉ. Nó khác với học phần đã được công nhận tín chỉ từ trước. Trong ví dụ, `ENG210` không có một lần đăng ký lớp hiện tại để trả về; lý do từ chối là không được đăng ký lại sau công nhận.

Trạng thái của mục yêu cầu cũng khác vòng đời lâu dài của lần đăng ký. Một mục từng `CONFIRMED` có thể dẫn đến lần đăng ký sau này bị rút hoặc chuyển lớp. Biên nhận lịch sử phải giữ nguyên điều đã xảy ra, đồng thời cho phép xem tình trạng hiện tại.

## 8. Các tình huống làm thay đổi quyết định

### 8.1. Tranh suất cuối

Hai sinh viên cùng nhìn thấy một suất còn lại không có nghĩa cả hai được quyền nhận suất đó. Khi xác nhận, hệ thống phải có đúng một quyết định phân bổ theo chính sách.

Với `MAT230-01`:

1. Sinh viên xem thấy còn một suất.
2. Một yêu cầu khác được xác nhận trước và chiếm suất hợp lệ.
3. Yêu cầu hiện tại được kiểm tra lại, không còn suất.
4. Do đã có lựa chọn chấp nhận danh sách chờ, mục chuyển sang `WAITLISTED`.

Nếu trường dùng ưu tiên theo khóa, thời điểm tiếp nhận hay xét theo đợt, cần ghi lại tiêu chí đó. Không mô tả “ai bấm trước thì thắng” khi thực tế chính sách không như vậy.

Không tạo danh sách chờ ngầm nếu sinh viên chưa đồng ý với nghĩa vụ và cách chuyển từ chờ sang có suất.

### 8.2. Hai lớp trong cùng yêu cầu trùng nhau

Giả sử hai lựa chọn đều không trùng với lịch đã có nhưng trùng với nhau. Nếu mục ưu tiên cao được xác nhận, mục sau phải xét trên lịch đã được bổ sung và có thể bị từ chối.

Kiểm tra cả danh sách một lần trước khi ghi, rồi xác nhận độc lập theo dữ liệu cũ, có thể khiến cả hai cùng được nhận. Đây là lỗi nghiệp vụ ngay cả khi mỗi mục riêng lẻ từng vượt qua bước kiểm tra sơ bộ.

### 8.3. Đăng ký đồng thời trên hai thiết bị

Sinh viên còn 3 tín chỉ khả dụng nhưng gửi hai yêu cầu độc lập, mỗi yêu cầu 3 tín chỉ. Không được để cả hai cùng xác nhận chỉ vì đều đọc tổng tải cũ.

Việc bảo vệ suất theo lớp chưa đủ. Phải bảo vệ cả các ràng buộc cấp sinh viên–kỳ học: tổng tín chỉ, trùng lịch, đăng ký trùng học phần và các ngoại lệ được phép.

### 8.4. Chuyển lớp và lựa chọn thay thế

Trong yêu cầu thành công một phần, “rút lớp cũ rồi đăng ký lớp mới” là một rủi ro đặc biệt. Nếu rút thành công nhưng lớp mới thất bại, sinh viên mất chỗ đang có.

Cần biểu diễn chuyển lớp thành thao tác riêng có hợp đồng rõ ràng: chỉ thay lớp cũ khi lớp mới được xác nhận, hoặc cơ sở đào tạo công bố rõ rằng hai bước độc lập. Không suy diễn rằng chấp nhận thành công một phần cũng là chấp nhận mất lớp cũ.

Tương tự, hai lớp thay thế cho cùng học phần phải được xét như một nhóm lựa chọn có thứ tự và dừng sau khi nhận đủ mục tiêu, không xác nhận cả hai.

### 8.5. Học lại, phúc khảo và công nhận tín chỉ

- **Học lại:** kiểm tra kết quả của lần đăng ký trước và chính sách học lại đang áp dụng. Không đếm số lần gửi yêu cầu như số lần học lại.
- **Phúc khảo:** kết quả dự kiến, đơn phúc khảo và quyết định chính thức là các đối tượng khác nhau. Cần quy định thời điểm kết quả mới bắt đầu có hiệu lực.
- **Công nhận tín chỉ:** đối chiếu quyết định còn hiệu lực, học phần đích và phạm vi chương trình. Học phần nguồn có tên giống không đủ để tự công nhận.
- **Thi lại:** xác định đây là một lần thi thuộc hồ sơ học tập đã có hay yêu cầu học lại qua một lần đăng ký mới; không dùng chung một nhánh xử lý theo tên gọi.

Ví dụ, sau khi `INT240` đã được đăng ký học lại, phúc khảo làm điểm cũ chuyển thành đạt. Theo chính sách giả định, hồ sơ được đưa vào rà soát để xác định còn cần học lại hay có chuyển sang cải thiện điểm hay không. Không tự động xóa lần đăng ký, trả suất hoặc xóa công nợ khi chưa có quyết định phù hợp.

### 8.6. Chuyển từ danh sách chờ sang có suất

Vào chờ không phải một sự xác nhận trì hoãn chắc chắn. Khi có suất, cần kiểm tra lại các điều kiện có thể đã đổi:

- Sinh viên đã đăng ký thêm lớp làm vượt tải hoặc trùng lịch chưa?
- Đã được công nhận tín chỉ hoặc có kết quả mới chưa?
- Còn thuộc đối tượng được nhận lớp và còn trong thời hạn không?
- Chính sách áp dụng cho lần chuyển chờ là phiên bản nào?
- Có cần sinh viên xác nhận nhận suất trong một hạn cụ thể không?

Nếu có giữ suất trong thời gian chờ phản hồi, phải ghi hạn hết hiệu lực và cách trả suất. Trong ví dụ ban đầu chỉ có trạng thái vào chờ, chưa phát sinh giữ suất này.

## 9. Gửi lại, gián đoạn và đối soát

### 9.1. Chống tạo trùng theo mục tiêu nghiệp vụ

Một yêu cầu được gửi lại cùng mã và cùng nội dung phải tra được kết quả trước đó, không tạo thêm đăng ký, trừ thêm suất hoặc tính thêm học phí.

Cần phân biệt:

- **Gửi lại để lấy kết quả:** giữ nguyên mã yêu cầu; không xét lại những mục đã có kết quả cuối cùng như một yêu cầu mới.
- **Thử lại một mục bị từ chối sau khi sửa lựa chọn:** tạo yêu cầu mới có liên kết với yêu cầu cũ; xét dữ liệu tại thời điểm mới.
- **Gửi cùng mã nhưng đổi lớp hoặc đổi thứ tự:** từ chối do không cùng nội dung; không coi là lần gửi lại hợp lệ.
- **Gửi bằng mã mới nhưng lớp đã xác nhận:** kiểm tra lần đăng ký hiện có và trả thông tin tương ứng, không chỉ dựa vào mã truyền nhận.

Biên nhận gửi lại phản ánh quyết định của yêu cầu gốc. Nếu sinh viên đã rút lớp sau đó, cần hiển thị cả tình trạng hiện tại, không ghi đè biên nhận lịch sử.

### 9.2. Mất phản hồi sau khi đã ghi nhận

Giả sử sinh viên bấm gửi, hệ thống xác nhận `INT201-01`, nhưng kết nối bị ngắt trước khi trả kết quả. Màn hình báo lỗi kết nối không chứng minh đăng ký thất bại.

Cách xử lý đúng:

1. Giữ mã yêu cầu để tra cứu.
2. Trả những kết quả đã xác định được.
3. Đưa mục chưa rõ vào trạng thái đối soát, không tự tạo một đăng ký khác.
4. Xác minh theo hồ sơ đăng ký, phân bổ suất và bằng chứng xử lý.
5. Hoàn tất kết quả của yêu cầu hoặc thông báo rõ mục chưa xử lý.

Không tự động hủy những mục đã xác nhận chỉ để tạo một kết quả chung “thất bại”. Nếu nghiệp vụ cần hủy, phải là thao tác tiếp theo có lý do, thẩm quyền và xử lý học phí tương ứng.

### 9.3. Đối soát giữa đăng ký, suất và học phí

Các kiểm tra cần có:

| Kiểm tra | Sai lệch cần phát hiện |
|---|---|
| Lần đăng ký ↔ phân bổ suất | Đã xác nhận nhưng không chiếm suất, hoặc chiếm suất không có hồ sơ |
| Sinh viên–kỳ ↔ tổng tải | Tổng tín chỉ không khớp hoặc vượt giới hạn sau nhiều yêu cầu |
| Nhóm bắt buộc ↔ thành phần | Chỉ có lý thuyết hoặc chỉ có thực hành |
| Danh sách chờ ↔ xác nhận | Vừa còn hồ sơ chờ hoạt động vừa có đăng ký xác nhận ngoài ý muốn |
| Đăng ký ↔ nghĩa vụ học phí | Tính phí hai lần hoặc tính phí cho mục chỉ đang chờ |
| Biên nhận ↔ lịch sử xử lý | Màn hình nói bị từ chối nhưng hồ sơ thực tế đã xác nhận |

Nếu tính học phí hoặc gửi thông báo xử lý sau, cần cơ chế thực hiện lại không tạo trùng và có nơi theo dõi phần còn tồn. Trạng thái “đang đồng bộ học phí” không cho phép thu hai lần và cũng không tự làm mất suất đã xác nhận.

## 10. Dữ liệu cần lưu và cách trả kết quả

### 10.1. Bằng chứng tối thiểu

**Ở mức yêu cầu:**

- Mã yêu cầu, sinh viên, hồ sơ đào tạo, kỳ và đợt đăng ký.
- Thời điểm tiếp nhận, thời điểm kết thúc, danh tính người thực hiện.
- Chương trình và các phiên bản chính sách thực tế được dùng.
- Danh sách có thứ tự, các nhóm bắt buộc và lựa chọn vào chờ.
- Tiến độ xử lý, số mục theo từng trạng thái và dấu vết gửi lại.

**Ở mức mục:**

- Mã mục, học phần, lớp, thành phần nhóm, loại đăng ký mới hoặc học lại.
- Kết quả, mã lý do và diễn giải đủ để xử lý tiếp.
- Định danh lần đăng ký hoặc hồ sơ chờ nếu có.
- Dữ kiện quan trọng tại quyết định: kết quả tiên quyết, quyết định công nhận, tải sau xác nhận, xung đột lịch và quyết định phân bổ suất.
- Thời điểm kiểm tra, thời điểm ghi nhận và ngoại lệ đã được phê duyệt nếu sử dụng.

Không chỉ lưu câu báo lỗi, vì nội dung hiển thị có thể thay đổi. Cũng không chỉ lưu phiên bản chính sách mà bỏ qua kết quả đầu vào đã thay đổi sau phúc khảo. Cần đủ tham chiếu lịch sử để tái dựng căn cứ quyết định, theo quyền truy cập và thời hạn lưu trữ của cơ sở đào tạo.

### 10.2. Minh họa biên nhận

Đây là ví dụ cấu trúc dữ liệu nghiệp vụ, không quy định bắt buộc một giao thức triển khai:

```json
{
  "requestId": "REG-SV25031-001",
  "studentId": "SV25031",
  "termId": "HK1-2026-2027",
  "curriculumVersion": "CNTT-K2025-v2",
  "registrationPolicyVersion": "MHU-DK-2026.2",
  "processingStatus": "COMPLETED",
  "confirmationOutcome": "PARTIALLY_CONFIRMED",
  "confirmedCreditsBefore": 9,
  "newlyConfirmedCredits": 6,
  "confirmedCreditsAfter": 15,
  "counts": {
    "confirmed": 2,
    "waitlisted": 1,
    "rejected": 4
  },
  "items": [
    {
      "itemId": "1",
      "sectionId": "INT201-01",
      "status": "CONFIRMED",
      "registrationId": "ENR-25031-101"
    },
    {
      "itemId": "2",
      "sectionId": "INT210-02",
      "status": "REJECTED",
      "reasonCode": "PREREQUISITE_NOT_COMPLETED",
      "requiredCourseId": "INT201"
    },
    {
      "itemId": "3",
      "sectionId": "INT220-01",
      "status": "REJECTED",
      "reasonCode": "SCHEDULE_CONFLICT"
    },
    {
      "itemId": "4",
      "sectionId": "MAT230-01",
      "status": "WAITLISTED",
      "waitlistEntryId": "WL-25031-031",
      "seatAllocated": false
    },
    {
      "itemId": "5",
      "sectionId": "ENG210-03",
      "status": "REJECTED",
      "reasonCode": "CREDIT_ALREADY_RECOGNIZED",
      "recognitionDecisionId": "CN-117"
    },
    {
      "itemId": "6",
      "sectionId": "INT240-02",
      "status": "CONFIRMED",
      "registrationId": "ENR-25031-102",
      "registrationType": "RETAKE"
    },
    {
      "itemId": "7",
      "groupId": "INT250-LECTURE-PRACTICE",
      "status": "REJECTED",
      "reasonCode": "CREDIT_LIMIT_EXCEEDED",
      "projectedCredits": 19,
      "creditLimit": 18
    }
  ]
}
```

Ở giao diện, sinh viên cần thấy thông điệp cụ thể:

> Đã xác nhận 2 mục, thêm 6 tín chỉ. Tổng tín chỉ đã đăng ký trong kỳ: 15. Có 1 mục đang chờ, chưa giữ suất; 4 mục chưa được chấp nhận. Các lớp đã xác nhận vẫn được giữ, không cần gửi lại toàn bộ danh sách.

Các nút xử lý tiếp nên theo từng trường hợp: chọn lớp khác khi trùng lịch, xem điều kiện tiên quyết, xem danh sách chờ hoặc gửi đề nghị ngoại lệ nếu có thẩm quyền tiếp nhận. Không khuyến khích bấm lại toàn bộ yêu cầu như cách chữa mọi lỗi.

## 11. Tiêu chí chấp nhận và bất biến nghiệp vụ

### 11.1. Bất biến

1. Không vượt sĩ số cho phép nếu không có quyết định vượt chỉ tiêu hợp lệ.
2. Mỗi mục xác nhận có đúng hồ sơ đăng ký và phân bổ suất phù hợp.
3. Không phát sinh hai đăng ký hoạt động trùng học phần trong cùng kỳ ngoài ngoại lệ được phép.
4. Tổng tải và lịch hợp lệ sau mỗi quyết định xác nhận, kể cả khi có yêu cầu đồng thời.
5. Nhóm bắt buộc không tồn tại ở trạng thái chỉ xác nhận một phần.
6. Danh sách chờ không được báo là đã có suất.
7. Gửi lại không tạo thêm đăng ký, phân bổ suất hoặc nghĩa vụ học phí.
8. Mục bị từ chối không làm mất một mục độc lập đã xác nhận.
9. Mọi quyết định học vụ truy được về cơ sở đào tạo, chương trình theo khóa và chính sách có hiệu lực.
10. Kết quả chưa rõ không bị biến thành thất bại giả chỉ để kết thúc màn hình.

### 11.2. Các kịch bản kiểm chứng

| Kịch bản | Kết quả mong đợi |
|---|---|
| Danh sách có một mục hợp lệ và một mục thiếu tiên quyết | Giữ mục hợp lệ; mục còn lại nêu rõ học phần tiên quyết chưa hoàn thành |
| Hai người tranh suất cuối | Tối đa một người được xác nhận; người còn lại vào chờ hoặc bị từ chối theo lựa chọn và chính sách |
| Hai mục hợp lệ riêng lẻ nhưng trùng lịch với nhau | Kết quả tuân theo ưu tiên; không xác nhận cả hai ngoài ngoại lệ |
| Hai yêu cầu của cùng sinh viên cùng vượt phần tải còn lại | Chỉ các xác nhận còn giữ được giới hạn tải mới được chấp nhận |
| Lý thuyết còn chỗ nhưng thực hành bắt buộc hết chỗ | Không để lại đăng ký xác nhận riêng lý thuyết |
| Ngắt kết nối sau khi đã xác nhận một mục | Tra lại được cùng kết quả; không nhân đôi hồ sơ khi gửi lại |
| Yêu cầu mới chứa lớp đã được xác nhận | Trả hồ sơ hiện có hoặc lý do trùng; không cộng thêm tín chỉ |
| Gửi cùng mã yêu cầu nhưng đổi thứ tự ưu tiên | Không âm thầm xử lý như cùng nội dung |
| Toàn bộ mục vào danh sách chờ | Tiến độ có thể hoàn tất nhưng số mục xác nhận là 0 |
| Phúc khảo đổi kết quả sau khi đăng ký học lại | Mở rà soát theo chính sách; không tự xóa hồ sơ và công nợ |
| Học phần được công nhận qua một mã tương đương | Xét quyết định tương đương có hiệu lực trong đúng chương trình, không chỉ so tên |
| Chuyển chờ sang có suất sau khi sinh viên đã thêm lớp khác | Kiểm tra lại tải, lịch và các điều kiện trước khi xác nhận |
| Tính học phí bị chậm sau xác nhận | Giữ trạng thái đăng ký đã xác nhận; theo dõi và xử lý phần học phí, không thu trùng |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo thất bại cả danh sách vì `INT210` thiếu tiên quyết, rồi hủy `INT201` đã xác nhận | Nhầm ranh giới toàn yêu cầu với đơn vị xác nhận; sinh viên mất lớp hợp lệ | Sai: một mục lỗi thì hủy hết → Đúng: giữ `ENR-25031-101`, trả lý do riêng cho `INT210` theo hợp đồng thành công một phần |
| Cho `INT210` đăng ký vì `INT201` nằm trước nó trong cùng danh sách | Nhầm đã đăng ký với đã hoàn thành; nhận sinh viên chưa đủ điều kiện học vụ | Đối chiếu kết quả hoàn thành chính thức của đúng chương trình; chỉ dùng quan hệ song hành khi chương trình áp dụng thực sự cho phép |
| Tin suất hoặc tải ở màn hình xem trước là số cuối cùng | Bỏ qua yêu cầu đồng thời; hai sinh viên nhận cùng suất cuối hoặc một sinh viên vượt tải qua hai thiết bị | Kiểm chứng phân bổ suất và tải/lịch sinh viên–kỳ tại quyết định xác nhận; ca tranh một suất phải chỉ có tối đa một xác nhận hợp lệ |
| Hiển thị `WAITLISTED` như đã nhận lớp, cộng 3 tín chỉ và tính phí | Đánh đồng hồ sơ chờ với lần đăng ký xác nhận; tải và công nợ sai | Với `MAT230`, trả mã hồ sơ chờ, `seatAllocated: false`, không cộng tín chỉ hay phí theo chính sách mẫu; kiểm tra lại khi chuyển chờ |
| Giữ lớp lý thuyết `INT250` dù thực hành bắt buộc không nhận được | Áp dụng thành công một phần bên trong nhóm không được tách; sinh viên có hồ sơ nhưng không học đủ thành phần | Xem hai thành phần là một đơn vị; nếu không xác nhận đủ thì giải phóng phần chưa hoàn tất của nhóm, không tác động nhóm độc lập đã thành công |
| Gửi lại làm tạo thêm đăng ký hoặc âm thầm thay thứ tự dưới cùng mã yêu cầu | Không giữ định danh và nội dung ổn định; mất căn cứ giải thích tải, suất và học phí | Cùng mã + cùng nội dung thì trả kết quả gốc; cùng mã + đổi ưu tiên thì từ chối dùng lại mã, yêu cầu mới phải đối chiếu đăng ký hiện có |
| Dùng chính sách khóa mới nhất hoặc coi đơn phúc khảo là điểm đã đổi | Không gắn hiệu lực quy tắc/kết quả với hồ sơ đào tạo; quyết định đăng ký không tái dựng được | Lưu chương trình theo khóa, cơ sở, phiên bản và căn cứ chính thức tại thời điểm xét; quyết định phúc khảo có hiệu lực sau đó phải qua rà soát, không tự xóa học lại |

## Bài thực hành

Dùng chính sách `MHU-DK-2026.2`, chương trình `CNTT-K2025-v2` và hồ sơ mẫu trừ những thay đổi được nêu rõ. Năm bài là các ca độc lập, không cộng dồn thay đổi giữa các bài.

1. **Tính tải theo thứ tự ưu tiên:** Sinh viên đang có 9 tín chỉ, giới hạn 18; đưa nhóm `INT250` 4 tín chỉ lên ngay sau `INT201` 3 tín chỉ, trước các mục còn lại. Nhóm đủ chỗ và không trùng lịch; mọi điều kiện khác giữ như mẫu. Lập bảng tải sau `INT201`, `INT250`, `INT240`; kết luận `INT240` còn được xác nhận không và tổng tải cuối.
2. **Ngoại lệ nhóm bắt buộc:** Xét riêng `INT250` khi tải ban đầu là 9, lý thuyết còn chỗ nhưng nhóm thực hành bắt buộc hết chỗ. Sinh viên không chọn vào chờ; các điều kiện khác hợp lệ. Viết kết quả của đơn vị yêu cầu, thay đổi tín chỉ, suất của hai thành phần và nghĩa vụ học phí; giải thích có được xác nhận riêng lý thuyết để tìm thực hành sau không.
3. **Chuyển chờ khi hồ sơ đã đổi:** `MAT230` 3 tín chỉ đang chờ sau kết quả mẫu. Sinh viên được xác nhận thêm một lớp 3 tín chỉ khác, đạt 18 tín chỉ; lúc này một suất `MAT230` trống. Không có ngoại lệ vượt tải. Lập quyết định có được tự chuyển sang xác nhận không, tải dự kiến, hai kiểm tra cần làm lại ngoài tải và thông tin cần trả nếu không nhận được suất. Không tự đặt quy tắc xóa hoặc giữ chờ mà chính sách chưa nêu.
4. **Phạm vi chính sách và chứng cứ học vụ:** Trường đổi quy tắc để `INT210` được học song hành với `INT201`, nhưng chỉ áp dụng cho chương trình khóa 2026. `SV25031` vẫn thuộc khóa 2025, không có quyết định chuyển chương trình; phúc khảo `INT240` cũng chưa có quyết định chính thức. Lập bảng quyết định cho `INT210` và `INT240`, kèm chương trình, căn cứ kết quả và cách xử lý nếu điểm `INT240` sau đó chuyển thành đạt.
5. **Tổng hợp biên nhận khi mất phản hồi:** Yêu cầu mẫu đã hoàn tất với 2 mục xác nhận, 1 chờ, 4 từ chối, tổng 15 tín chỉ, nhưng phản hồi bị mất. Sinh viên gửi lại đúng mã và nội dung; tác vụ đồng bộ học phí còn chưa xong. Soạn thông báo trả sinh viên cùng bốn kiểm tra đối soát giữa biên nhận, lần đăng ký, suất và học phí; nêu có tranh suất lại hoặc tính thêm học phí cho `INT201` không.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Sau `INT201`, tải là 12; sau nhóm `INT250`, tải là 16; `INT240` dự kiến thành 19 nên bị từ chối, tải vẫn 16. Các mục còn lại vẫn không đủ điều kiện hoặc chỉ vào chờ; tổng cuối là **16 tín chỉ**. Thứ tự mới đã dành hạn mức cho nhóm 4 tín chỉ trước, nên kết quả khác biên nhận mẫu chứ không phải tính sai.
2. Từ chối toàn đơn vị `INT250` do thiếu suất thực hành bắt buộc; tăng tín chỉ bằng 0, tải vẫn 9. Không có phân bổ suất xác nhận cho cả hai thành phần và không phát sinh nghĩa vụ học phí của nhóm theo chính sách mẫu; giải phóng phần giữ tạm nếu có. Không được xác nhận riêng lý thuyết, vì nhóm phải cùng thành công; muốn giữ một thành phần để hoàn thiện sau cần chính sách khác với trạng thái và thời hạn rõ ràng.
3. Không được tự xác nhận: tải dự kiến **18 + 3 = 21**, vượt 18. Phải kiểm tra lại lịch với lớp vừa thêm, điều kiện học vụ/kết quả và quyết định công nhận đang hiệu lực; đồng thời xác định thời hạn và chính sách chuyển chờ áp dụng. Trả lý do không đủ tải và thông tin hồ sơ chờ; chuyển trạng thái chờ theo quy tắc của trường, không tự khẳng định chờ bị xóa hoặc còn nguyên vô hạn, cũng không tự rút lớp khác thay sinh viên.
4. `INT210` bị từ chối vì thiếu tiên quyết: chương trình `CNTT-K2025-v2` không được hưởng quy tắc song hành chỉ dành cho khóa 2026. `INT240` vẫn được xét học lại theo kết quả không đạt chính thức còn hiệu lực và các điều kiện còn lại của mẫu; đơn phúc khảo chưa thay kết quả. Lưu tham chiếu chương trình, chính sách áp dụng, kết quả chính thức và hồ sơ phúc khảo để giải thích quyết định. Nếu kết quả sau đó chuyển thành đạt, mở rà soát học lại/cải thiện điểm và tác động học phí theo quyết định có thẩm quyền, không tự xóa đăng ký. Chỉ dùng quy tắc chương trình khác khi có căn cứ điều chỉnh hợp lệ cho chính hồ sơ đó.
5. Thông báo mẫu: “Yêu cầu `REG-SV25031-001` đã xử lý xong: 2 mục được xác nhận, thêm 6 tín chỉ; tổng kỳ là 15. Một mục đang chờ và chưa có suất, 4 mục bị từ chối. Đây là biên nhận của yêu cầu đã gửi; học phí đang được đồng bộ, không cần gửi lại toàn bộ.” Bốn kiểm tra: (a) hai định danh đăng ký khớp `ENR-25031-101` và `ENR-25031-102`, không có bản trùng; (b) mỗi đăng ký xác nhận khớp một phân bổ suất, còn `WL-25031-031` không chiếm suất; (c) tải trước/sau và số mục khớp 9/15 và 2/1/4; (d) nghĩa vụ theo biểu phí chỉ ghi nhận một lần cho đăng ký xác nhận, không tính cho chờ hay từ chối. Không tạo lại quyết định đã hoàn tất hoặc tranh suất lại. Phần học phí còn tồn tiếp tục theo cùng định danh, không tính thêm lần nữa, vì gửi lại chỉ lấy kết quả gốc.

</details>

## Câu hỏi tự kiểm tra

1. Một yêu cầu gửi ba mục nhưng chỉ một mục được xác nhận có nhất thiết tạo ba lần đăng ký và ba lần thi không? Vì sao?
2. `COMPLETED` và `NONE_CONFIRMED` có thể cùng xuất hiện khi tất cả mục đều vào chờ không? Hai chiều trạng thái này trả lời hai câu hỏi nào?
3. Vì sao ưu tiên số 1 trong danh sách của một sinh viên không tự cho sinh viên đó quyền thắng suất cuối trước người khác?
4. Tại sao kiểm tra từng mục trên cùng ảnh chụp tải và lịch ban đầu vẫn có thể sai, dù không có sinh viên nào khác tranh suất?
5. Vì sao chỉ lưu phiên bản chính sách mà không lưu căn cứ kết quả tiên quyết và quyết định công nhận vẫn thiếu bằng chứng?
6. Một mục `UNKNOWN` khác `REJECTED` ở điểm nào, và vì sao không được đổi `UNKNOWN` thành từ chối chỉ để đóng màn hình?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Yêu cầu là lần gửi nhiều lựa chọn; chỉ mục xác nhận mới dẫn đến lần đăng ký mới trong tình huống này, còn chờ là hồ sơ riêng và từ chối không tạo đăng ký. Lần thi thuộc nghiệp vụ đánh giá của hồ sơ học tập, không được sinh ra bằng cách đếm mục hay lần gửi yêu cầu.
2. Có. `COMPLETED` trả lời việc xét các mục đã xong chưa; `NONE_CONFIRMED` trả lời có đơn vị nào đã được xác nhận không. Vào chờ là kết quả xử lý đã biết nhưng không chứng minh đã có suất.
3. Ưu tiên nội bộ chỉ giải quyết mục nào được xét trước trong chính yêu cầu đó, ví dụ mục nào dùng hạn mức còn lại. Quyền phân bổ suất giữa nhiều người thuộc quy định khác của cơ sở đào tạo, cần tiêu chí và bằng chứng riêng.
4. Chính các mục vừa được xác nhận làm thay đổi tải và lịch. Hai mục riêng lẻ có thể cùng đạt trên hồ sơ cũ nhưng khi ghép lại vượt tải hoặc trùng nhau; phải dùng trạng thái sau mỗi xác nhận và bảo vệ cả yêu cầu khác của cùng sinh viên.
5. Chính sách cho biết cách ra quyết định, còn kết quả và quyết định công nhận cho biết đầu vào thực tế. Phúc khảo hoặc công nhận bổ sung có thể làm đầu vào hiện tại khác lịch sử; thiếu tham chiếu tại thời điểm xét thì không tái dựng được lý do nhận hay từ chối.
6. `REJECTED` có căn cứ xác định không được nhận, còn `UNKNOWN` thiếu bằng chứng để kết luận đã xác nhận hay chưa. Đổi tên để đóng màn hình có thể khiến sinh viên tạo đăng ký mới dù lần cũ đã nhận suất; phải đối soát và báo rõ tiến độ còn tồn.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu đúng cơ sở, hồ sơ đào tạo, chương trình theo khóa, kỳ và phiên bản chính sách thực tế dùng cho từng quyết định.
- [ ] Mỗi đơn vị xác nhận có mã ổn định; nhóm lý thuyết–thực hành và lựa chọn thay thế không bị coi thành các nhu cầu độc lập sai nghĩa.
- [ ] Chứng minh tiên quyết dùng kết quả hoàn thành chính thức, không lấy việc vừa đăng ký cùng kỳ làm bằng chứng đã đạt.
- [ ] Kiểm tra lịch đủ ngày, giờ, khoảng tuần và cả lớp mới nhận trong cùng yêu cầu; tổng tải sau mỗi xác nhận không vượt ngưỡng nếu không có ngoại lệ hợp lệ.
- [ ] Ca hai người tranh suất cuối chỉ tạo tối đa một phân bổ hợp lệ; ca hai thiết bị của cùng sinh viên vẫn giữ đúng tải và lịch.
- [ ] Ca thiếu một thành phần bắt buộc không để lại phần xác nhận hoặc chiếm suất riêng lẻ ngoài chính sách.
- [ ] Biên nhận khớp số mục, tín chỉ trước/sau và định danh đăng ký/chờ; `COMPLETED` không bị diễn giải thành tất cả đều được nhận.
- [ ] Danh sách chờ nêu rõ chưa giữ suất và chưa tính phí trong chính sách mẫu; chuyển chờ có kiểm tra lại điều kiện và hiệu lực chính sách.
- [ ] Gửi lại cùng mã/nội dung trả cùng kết quả, không tạo trùng hồ sơ/suất/học phí; thay nội dung dưới mã cũ bị phát hiện, mục chưa rõ được đối soát riêng.
- [ ] Ca phúc khảo/công nhận thay đổi sau xác nhận có hồ sơ rà soát và căn cứ quyết định; thi lại không bị tự đổi thành lần đăng ký học lại mới.

## Kết luận

Thành công một phần giúp sinh viên giữ được các lựa chọn hợp lệ khi một số lựa chọn khác không đáp ứng điều kiện. Để kết quả đáng tin cậy, phải chốt rõ đơn vị xác nhận, thứ tự ưu tiên, ý nghĩa danh sách chờ và cách xử lý khi chưa biết kết quả.

Điểm kiểm chứng cuối cùng không phải thông báo “đã gửi”, mà là sự khớp nhau giữa lần đăng ký, suất lớp, lịch, tải học tập, căn cứ học vụ và nghĩa vụ học phí. Mỗi quyết định phải đứng vững trong đúng chương trình theo khóa và phiên bản chính sách của cơ sở đào tạo.

## Tài liệu tham khảo

Các nguồn dưới dùng để tra cứu nền tảng quản lý đào tạo và biểu diễn dữ liệu, không phải căn cứ khẳng định các ngưỡng, danh sách chờ hay ranh giới thành công một phần giả định của MHU. Khi áp dụng thực tế, phải đối chiếu quy chế của chính cơ sở và văn bản có hiệu lực cho hồ sơ đào tạo liên quan; liên kết dùng trang gốc chính thức để tránh đoán đường dẫn tài liệu con.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — [Cổng Bộ GDĐT](https://moet.gov.vn/).
   Tra cứu các nội dung đăng ký học tập, tổ chức đào tạo theo tín chỉ, đánh giá kết quả và công nhận/chuyển đổi tín chỉ để xác định phần quy tắc cần cụ thể hóa trong hợp đồng đăng ký của cơ sở.
2. **European Commission, ECTS Users’ Guide (2015)** — [European Education Area](https://education.ec.europa.eu/).
   Tra cứu quan hệ giữa học phần, khối lượng học tập, tín chỉ và công nhận kết quả để không đánh đồng tín chỉ dự kiến đăng ký, tín chỉ xác nhận và tín chỉ đã tích lũy hoặc được công nhận.
3. **1EdTech Consortium, Edu-API Specification** — [1EdTech](https://www.1edtech.org/).
   Tra cứu mô hình trao đổi dữ liệu giáo dục đại học về kỳ học, lớp được tổ chức và quan hệ ghi danh khi định danh các mục/biên nhận; chuẩn trao đổi dữ liệu không tự quy định cách phân bổ suất hay bảo đảm thành công toàn bộ danh sách.

