# Mở lớp có điều kiện và thời điểm xác nhận chính thức

> **Trọng tâm bài học:** Xác định khi nào lớp học phần có điều kiện được chuyển thành cam kết tổ chức chính thức và lần đăng ký nào được xác nhận theo quyết định đó. **Nguyên tắc cốt lõi:** Chỉ xác nhận dựa trên tập dữ liệu chốt, nguồn lực và phê duyệt hợp lệ của đúng cơ sở, đúng phiên bản chính sách; đạt sĩ số hoặc gửi thông báo không tự tạo quyết định mở lớp.

## Mục tiêu học tập

- Phân biệt việc công bố lớp, nhận đăng ký có điều kiện, xác nhận mở lớp và xác nhận từng lượt đăng ký.
- Chuyển quy định học vụ thành các tiêu chí mở lớp có nguồn, phiên bản và mốc hiệu lực cụ thể.
- Xác định chính xác tập người học được tính vào sĩ số quyết định, kể cả khi có tranh suất cuối hoặc danh sách chờ.
- Xử lý tình huống thiếu sĩ số, thiếu nguồn lực, thay đổi lịch, học lại, phúc khảo và công nhận tín chỉ mà không làm sai lịch sử quyết định.
- Kiểm chứng tác động đến học phí, kế hoạch học tập và thông báo cho người học.

## 1. Phạm vi

Trong quản lý đào tạo, một lớp học phần có thể được công bố để thăm dò nhu cầu hoặc nhận đăng ký trước khi cơ sở đào tạo chắc chắn sẽ tổ chức giảng dạy. Trạng thái **mở có điều kiện** cho phép tiến hành những bước đó nhưng chưa phải cam kết rằng lớp chắc chắn diễn ra.

Bài học này tập trung vào việc xác định lớp đang chờ điều gì, ai có quyền xác nhận, thời điểm nào kết quả trở thành chính thức và phải xử lý ra sao với người học đã đăng ký. Đây là nghiệp vụ thuộc phạm vi `BUSINESS_DOMAIN_EDUCATION`, liên quan trực tiếp đến chương trình đào tạo, mở lớp, đăng ký học phần, lịch học, học phí và việc tiếp tục tổ chức thi, quản lý điểm. Bài không trình bày lại kiến thức BA cơ bản.

> Mọi ngưỡng, thời hạn và quy tắc trong tình huống dưới đây đều thuộc một cơ sở đào tạo giả định. Chúng không phải quy định chung cho các trường hay khẳng định về pháp luật hiện hành. Khi áp dụng thực tế, phải thay bằng quy chế của đúng cơ sở, đúng chương trình và đúng phiên bản chính sách.

## 2. Phân biệt các đối tượng trước khi xác định điều kiện

| Đối tượng | Ý nghĩa trong bài toán mở lớp | Điều không được suy ra |
|---|---|---|
| Học phần | Đơn vị kiến thức của chương trình, có mã, số tín chỉ và yêu cầu học tập | Có học phần trong chương trình không có nghĩa kỳ nào cũng mở lớp |
| Chương trình áp dụng cho khóa | Phiên bản chương trình gắn với khóa/ngành của người học, kèm quy tắc tiên quyết và tương đương | Không dùng chương trình mới nhất cho mọi khóa |
| Kỳ học | Khoảng đào tạo mà lớp dự kiến diễn ra, có lịch đăng ký và các mốc xử lý riêng | Hạn đăng ký không mặc nhiên là hạn quyết định mở lớp |
| Lớp học phần | Một lần tổ chức học phần trong kỳ, có lịch, giảng viên, địa điểm và giới hạn tiếp nhận | Lớp được xác nhận không có nghĩa mọi người trong danh sách đều đã đủ điều kiện học |
| Lần đăng ký | Một lượt yêu cầu học của một người học vào một lớp; có trạng thái và lịch sử xử lý | Gửi yêu cầu không đồng nghĩa đã giữ chỗ hoặc đã được chấp nhận |
| Lần thi | Một lần tham dự đánh giá theo lịch thi và điều kiện dự thi | Đăng ký lớp hay mở lớp chính thức không tự tạo quyền dự mọi lần thi |

Một người học có thể rút một lần đăng ký rồi đăng ký lại. Hai lần đăng ký đó không được tính thành hai người khi xét sĩ số. Tương tự, học lại học phần là một nhu cầu học tập mới trong lịch sử của người học, không phải sửa tên một lần thi cũ thành một lần đăng ký mới.

## 3. Mở có điều kiện là một cam kết giới hạn

### 3.1. Những điều kiện có thể còn thiếu

Lớp có thể đang chờ một hoặc nhiều nhóm điều kiện:

1. **Nhu cầu học tập:** đạt sĩ số tối thiểu theo loại lớp, ngành hoặc nhóm người học.
2. **Nguồn lực:** có giảng viên đủ điều kiện, phòng phù hợp, thiết bị hoặc cơ sở thực hành.
3. **Khả năng tổ chức:** lịch không xung đột với các nguồn lực bắt buộc và đủ thời lượng học.
4. **Căn cứ học vụ:** lớp được phép phục vụ học phần trong kỳ, đúng đối tượng và chương trình áp dụng.
5. **Phê duyệt:** trường hợp đặc biệt đã được người có thẩm quyền chấp thuận, chẳng hạn mở lớp ít người để hỗ trợ kế hoạch tốt nghiệp.

Không được gộp tất cả thành một cờ “đủ điều kiện” mà không biết điều kiện nào chưa đạt. Thiếu sĩ số có thể được xem xét ngoại lệ; thiếu phòng thực hành đạt yêu cầu có thể là điều kiện không được miễn. Quyền miễn và phạm vi miễn phải được xác định riêng trong chính sách của cơ sở đào tạo.

### 3.2. Điều người học được biết ngay khi đăng ký

Thông tin công bố tối thiểu cần trả lời:

- Lớp hiện mới mở có điều kiện hay đã được xác nhận chính thức?
- Điều kiện còn thiếu là gì, trong phạm vi được phép công bố?
- Dự kiến chốt quyết định khi nào và theo múi giờ nào?
- Đăng ký hiện tại có giữ chỗ không, có hạn giữ chỗ không?
- Có thu tiền trước không; nếu có, khoản thu được xử lý thế nào khi lớp không mở?
- Lịch đang hiển thị là dự kiến hay đã được chốt?
- Nếu lớp không mở, người học được chuyển lớp, nhận lại tiền hay phải đăng ký lại theo thủ tục nào?

Cụm từ “đã đăng ký thành công” không đủ rõ nếu chỉ có nghĩa hệ thống đã nhận yêu cầu. Phản hồi phải nói đúng kết quả, chẳng hạn: “Đã giữ chỗ có điều kiện; lớp chưa được xác nhận mở. Kết quả dự kiến công bố ngày 04/08/2027.”

## 4. Tách trạng thái lớp khỏi trạng thái lần đăng ký

### 4.1. Vòng đời của lớp

```mermaid
stateDiagram-v2
    [*] --> DuKien
    DuKien --> MoCoDieuKien: Công bố và cho phép đăng ký
    MoCoDieuKien --> DangChot: Khóa tập dữ liệu quyết định
    DangChot --> MoChinhThuc: Đủ điều kiện và được phê duyệt
    DangChot --> KhongMo: Không đạt và không có ngoại lệ hợp lệ
    DangChot --> MoCoDieuKien: Gia hạn hợp lệ trước hạn quyết định cuối
    MoChinhThuc --> DangGiangDay: Bắt đầu tổ chức học
    MoChinhThuc --> HuySauXacNhan: Có quyết định hủy riêng
```

Đây là mô hình tham khảo, không áp đặt tên trạng thái cho mọi cơ sở. Điểm quan trọng là **không đổi lớp đã xác nhận về trạng thái dự kiến để che mất việc hủy sau cam kết**.

Việc gia hạn phải tạo ra quyết định có người duyệt, lý do và hạn mới. Không để lớp ở trạng thái có điều kiện vô thời hạn trong khi ngày học liên tục đến gần. Nếu chính sách cho phép xác nhận sớm khi đủ điều kiện, phải nêu rõ thời điểm đánh giá sớm, cách xử lý đăng ký sau đó và trách nhiệm nếu nhu cầu giảm trước ngày học.

### 4.2. Vòng đời của lần đăng ký

Một tập trạng thái có thể bao gồm:

| Trạng thái lần đăng ký | Có chiếm một chỗ trong ví dụ? | Có được tính vào sĩ số quyết định? |
|---|---:|---:|
| Đã tiếp nhận yêu cầu | Không | Không |
| Chờ xử lý điều kiện học vụ | Không | Không |
| Giữ chỗ có điều kiện | Có, nếu chưa hết hạn và còn hợp lệ | Có, nếu thỏa tiêu chí chính sách |
| Danh sách chờ | Không | Không |
| Đã xác nhận đăng ký | Có | Có |
| Đã rút hoặc bị từ chối | Không | Không |
| Đã hết hạn giữ chỗ | Không | Không |

Quy tắc đếm trong bảng là lựa chọn của ví dụ. Một cơ sở có thể dùng quy tắc khác nhưng phải công bố cách đếm và bảo đảm không tính người không thực sự có khả năng theo học.

**Trạng thái lớp và trạng thái đăng ký tạo thành hai trục độc lập.** Lớp đã mở chính thức vẫn có thể có người trong danh sách chờ. Ngược lại, một lượt giữ chỗ hợp lệ vẫn chỉ là đăng ký có điều kiện nếu lớp chưa được xác nhận.

Không nên dùng một cột “trạng thái chính thức” chung cho cả lớp và người học vì sẽ không thể giải thích người nào được học, người nào còn đang chờ và nguồn nghĩa vụ học phí xuất phát từ đâu.

## 5. Gắn điều kiện mở lớp với phiên bản chính sách

### 5.1. Hồ sơ quy tắc cần đủ căn cứ

Mỗi quyết định mở lớp cần tham chiếu ít nhất:

| Nhóm thông tin | Dữ liệu cần xác định |
|---|---|
| Cơ sở và phạm vi | Cơ sở đào tạo, đơn vị quản lý lớp, hệ đào tạo, kỳ học |
| Chính sách mở lớp | Mã, phiên bản, ngày hiệu lực, điều khoản và người phê duyệt |
| Chương trình | Phiên bản áp dụng cho từng khóa và quy tắc chuyển tiếp nếu có |
| Đối tượng học | Học mới, học lại, học cải thiện, học bổ sung hoặc nhóm khác được phép |
| Ngưỡng | Sĩ số tối thiểu, sức chứa tối đa, phần sức chứa dành riêng nếu có |
| Định nghĩa sĩ số | Trạng thái được tính, điều kiện học vụ, tình trạng giữ chỗ và cách loại trùng |
| Nguồn lực | Giảng viên, phòng, lịch, yêu cầu thiết bị và đơn vị xác nhận |
| Mốc thời gian | Nhận đăng ký, chốt số liệu, hạn quyết định, hạn phản hồi hoặc chuyển lớp |
| Ngoại lệ | Điều kiện nào được miễn, ai duyệt, hiệu lực và phạm vi áp dụng |
| Hệ quả | Xác nhận đăng ký, phát sinh học phí, thông báo và xử lý nếu không mở |

Một lớp phục vụ nhiều khóa có thể phải kiểm tra nhiều phiên bản chương trình cho các lần đăng ký khác nhau. Chính sách mở lớp chung của kỳ không được dùng để thay thế điều kiện tiên quyết riêng của từng khóa.

### 5.2. Tình huống xuyên suốt

Cơ sở giả định **Học viện An Minh**, kỳ **HK1-2027**, dự kiến mở lớp **CSDL-A01** cho học phần **CSDL201 – Cơ sở dữ liệu**, 3 tín chỉ.

Các căn cứ được cung cấp cho bài tập:

- Chính sách mở lớp `AM-ML/2027.1`, áp dụng cho kỳ HK1-2027: tối thiểu 25 người đủ điều kiện; tối đa 30 chỗ.
- Mốc chốt dữ liệu: **17:00 ngày 03/08/2027, múi giờ Asia/Ho_Chi_Minh**. Chỉ kết quả chấp nhận/giữ chỗ đã được ghi nhận trước mốc này mới thuộc tập quyết định. Sự kiện đúng 17:00:00 không thuộc tập đó.
- Hạn ban hành quyết định chính thức: **12:00 ngày 04/08/2027**, cùng múi giờ. Giảng dạy dự kiến bắt đầu ngày 09/08/2027.
- Chỉ lần đăng ký giữ chỗ còn hiệu lực, đủ điều kiện học vụ và không có xung đột lịch chưa xử lý mới được tính. Danh sách chờ và hồ sơ chờ kết quả phúc khảo không được tính.
- Không thu học phí ở bước giữ chỗ có điều kiện. Nghĩa vụ học phí chỉ được lập cho lần đăng ký được xác nhận sau khi lớp có quyết định mở chính thức.
- Lịch dự kiến của lượt giữ chỗ được dùng để kiểm tra xung đột khi tiếp nhận đăng ký lớp khác. Khi có thay đổi lịch, phải kiểm tra lại, không tự mặc định người học đã đồng ý với lịch mới.
- Điều kiện nguồn lực gồm giảng viên được phân công và phòng đáp ứng 30 người. Hai điều kiện này không được miễn theo chính sách của tình huống.
- Nếu chỉ có 22–24 người hợp lệ, Trưởng phòng Đào tạo có thể phê duyệt ngoại lệ về sĩ số trước hạn quyết định; dưới 22 người thì không áp dụng ngoại lệ này. Đây là quyền xét duyệt, không phải tự động mở lớp.
- Chương trình khóa K25 `CT-CNTT-K25/v1` yêu cầu đạt `CTDL101` trước khi học CSDL201. Chương trình khóa K24 `CT-CNTT-K24/v2` cho phép dùng học phần tương đương đã được công nhận theo quyết định cá nhân.
- Quy định đăng ký `AM-DK/2027.1` cho phép học lại học phần đã không đạt nếu các điều kiện khác vẫn thỏa. Với hồ sơ công nhận đủ tín chỉ CSDL201, nếu người học không có yêu cầu học cải thiện được duyệt, lần đăng ký CSDL201 phải được rút trước khi tính sĩ số.

Không được lấy một học phần tương đương của K24 để tự động miễn tiên quyết cho K25. Quyết định công nhận phải áp dụng cho đúng người học và đúng nghĩa vụ trong chương trình của người đó.

## 6. Xác định sĩ số đủ điều kiện tại mốc chốt

### 6.1. Tách nhu cầu, chỗ đã giữ và người được tính

Ba số này có thể khác nhau:

- **Nhu cầu ghi nhận:** số người bày tỏ muốn học, có thể gồm người chưa nộp đăng ký.
- **Chỗ đang được giữ:** số vị trí tạm giữ còn hiệu lực trong sức chứa lớp.
- **Sĩ số đủ điều kiện:** số người duy nhất có lần đăng ký thuộc tập được tính theo chính sách tại mốc chốt.

Cách xác định trong tình huống:

```text
Sĩ số quyết định = số người học duy nhất có ít nhất một lần đăng ký:
  - đúng lớp CSDL-A01 và đúng kỳ HK1-2027;
  - được ghi nhận giữ chỗ trước mốc chốt;
  - chưa rút, chưa bị từ chối và chưa hết hạn tại mốc chốt;
  - đủ điều kiện theo chương trình áp dụng cho khóa;
  - không còn xung đột lịch thuộc diện ngăn xác nhận;
  - không chỉ nằm trong danh sách chờ.
```

Nếu một người có hai hồ sơ do gửi lại yêu cầu, phải xác định hồ sơ nào có hiệu lực, không tăng sĩ số thành hai. Người học được tính bằng bằng chứng học vụ tại thời điểm đánh giá, không chỉ bằng trạng thái hiển thị trên một màn hình.

### 6.2. Ví dụ đếm có kiểm soát

Ngay trước mốc chốt, lớp có dữ liệu như sau. Các nhóm là những người khác nhau, không chồng lặp:

| Nhóm | Số người | Tình trạng | Được tính |
|---|---:|---|---:|
| A | 23 | Giữ chỗ hợp lệ, đủ tiên quyết và không trùng lịch | 23 |
| B | 1 | Học lại; đủ tiên quyết và đáp ứng quy định học lại | 1 |
| C | 1 | Giữ chỗ, đang chờ phúc khảo CTDL101, chưa có kết quả đạt | 0 |
| D | 1 | Giữ chỗ nhưng công nhận đủ tín chỉ CSDL201 đã có hiệu lực trước mốc chốt; không được duyệt học cải thiện | 0 |
| E | 3 | Chỉ trong danh sách chờ | 0 |

Tổng nhu cầu trong bảng là 29 người. Có 26 người đang mang nhãn giữ chỗ nhưng sĩ số đủ điều kiện chỉ là **24 = 23 + 1**. Nhóm C phải được xử lý theo điều kiện học vụ; nhóm D phải rút đăng ký theo quy định giả định. Hai hồ sơ chưa được cập nhật trạng thái không trở thành căn cứ hợp lệ chỉ vì còn hiện trong danh sách.

Với 24 người, lớp chưa đạt ngưỡng tự đáp ứng 25 người. Lớp chỉ có thể mở theo diện ngoại lệ nếu được duyệt đúng thẩm quyền, đúng hạn và các điều kiện nguồn lực đều đạt. Ba người trong danh sách chờ không được cộng thêm để làm đẹp số liệu.

Nếu trước mốc chốt có người trong danh sách chờ được mời, chấp nhận, hoàn tất kiểm tra và được cấp chỗ, người đó có thể chuyển sang tập được tính. Chỉ gửi lời mời hoặc chỉ có phản hồi đồng ý mà chưa được cấp chỗ chưa đủ.

## 7. Phân biệt ba thời điểm quyết định

### 7.1. Thời điểm chốt dữ liệu

Đây là ranh giới xác định hồ sơ và bằng chứng nào được dùng để ra quyết định. Cần phân biệt:

- Thời điểm người học bấm gửi.
- Thời điểm hệ thống tiếp nhận yêu cầu.
- Thời điểm quyết định giữ chỗ được ghi nhận có hiệu lực.
- Thời điểm hồ sơ được đưa vào tập dữ liệu chốt.

Theo `AM-ML/2027.1`, tiêu chí là kết quả giữ chỗ đã ghi nhận **trước** 17:00, không phải thời điểm bấm gửi. Yêu cầu gửi lúc 16:59 nhưng chỉ được chấp nhận lúc 17:01 không thuộc tập quyết định ban đầu. Ngược lại, lượt giữ chỗ đã ghi nhận lúc 16:59:59 không bị loại chỉ vì báo cáo được đọc lúc 17:05.

Quy tắc này phải được nêu trước đợt đăng ký. Nếu cơ sở muốn bảo vệ các yêu cầu đã tiếp nhận trước hạn nhưng còn trong hàng xử lý, chính sách phải định nghĩa cơ chế xử lý hàng tồn trước khi chốt. Không được tự chọn quy tắc thuận tiện sau khi đã thấy sĩ số.

### 7.2. Thời điểm ban hành và có hiệu lực

Mốc chốt số liệu không tự làm lớp thành chính thức. Trong tình huống, sau 17:00 lớp chuyển sang bước đánh giá và phê duyệt. Chỉ khi có quyết định hợp lệ mới chuyển trạng thái.

Hồ sơ cần tách:

- **Ban hành:** thời điểm người có thẩm quyền ký hoặc phê duyệt quyết định.
- **Có hiệu lực:** thời điểm quyết định bắt đầu áp dụng, được quyết định nêu rõ.
- **Ghi nhận trên hệ thống:** thời điểm thông tin được lưu, có thể muộn hơn do sự cố.

Nếu ba thời điểm khác nhau, phải giữ nguyên cả ba và giải thích căn cứ. Không chỉnh lùi dấu thời gian kỹ thuật để tạo cảm giác quyết định đã được ghi nhận trước đó. Việc sửa số liệu sai cần theo thủ tục điều chỉnh có dấu vết, không phải sửa âm thầm tập chốt cũ.

### 7.3. Thời điểm người học được thông báo

Thông báo cho người học là bước bắt buộc để họ điều chỉnh kế hoạch, nhưng việc gửi thông báo không tự tạo thẩm quyền mở lớp. Trong tình huống, hiệu lực lớp dựa trên quyết định; nếu thông báo bị lỗi, phải gửi lại và hiển thị trạng thái đúng ở kênh tra cứu.

Nếu cơ sở quy định cam kết chỉ hoàn tất sau khi người học đồng ý lịch hoặc mức thu được điều chỉnh, phải mô hình hóa thêm điều kiện đó cho **lần đăng ký**, không giả định tất cả người học đã chấp thuận chỉ vì lớp được mở.

## 8. Quy trình chốt và xác nhận chính thức

### Bước 1. Công bố điều kiện và nhận đăng ký

Đơn vị đào tạo công bố lớp, căn cứ chính sách, lịch dự kiến, ngưỡng sĩ số, mốc quyết định và hệ quả học phí. Khi tiếp nhận mỗi lần đăng ký, kiểm tra chương trình theo khóa, tiên quyết, phạm vi học lại, lịch và chỗ trống.

Kết quả phải thuộc một loại rõ ràng: giữ chỗ có điều kiện, chờ xử lý, danh sách chờ hoặc từ chối có lý do. Không để cùng một lượt vừa giữ chỗ vừa chiếm thứ tự chờ như hai quyền độc lập.

### Bước 2. Chốt tập dữ liệu

Tại mốc chốt:

- Khóa tập dữ liệu quyết định theo quy tắc thời gian đã công bố.
- Xác định các lần đăng ký có hiệu lực và loại trùng theo người học.
- Ghi nhận nguồn dữ liệu tiên quyết, công nhận tín chỉ, lịch và giữ chỗ được dùng.
- Tạo danh sách được tính và không được tính, với lý do kiểm tra được.

Khóa tập quyết định không có nghĩa cấm mọi cập nhật học vụ. Các cập nhật sau đó vẫn được ghi nhận, nhưng chỉ được đưa vào quyết định bổ sung hoặc điều chỉnh theo quy trình được cho phép.

### Bước 3. Kiểm tra điều kiện và ngoại lệ

| Sĩ số đủ điều kiện | Nguồn lực | Ngoại lệ | Kết quả trong tình huống |
|---|---|---|---|
| Từ 25 đến 30 | Đủ | Không cần ngoại lệ sĩ số | Trình xác nhận mở chính thức |
| Từ 22 đến 24 | Đủ | Được duyệt đúng hạn | Trình mở chính thức kèm căn cứ ngoại lệ |
| Từ 22 đến 24 | Đủ | Không được duyệt hoặc quá hạn | Không mở |
| Dưới 22 | Đủ | Không thuộc phạm vi cho phép | Không mở |
| Bất kỳ | Thiếu giảng viên hoặc phòng đáp ứng yêu cầu | Không được miễn | Không mở ở cấu hình hiện tại |
| Trên 30 | Bất kỳ | Không cho phép vượt sức chứa | Dừng chốt để xử lý sai lệch, không xác nhận toàn bộ |

“Trình xác nhận” vẫn chưa phải “đã chính thức”. Người được giao thẩm quyền phải ban hành quyết định. Nếu thiếu nguồn lực nhưng có phương án khác, chẳng hạn đổi phòng, phải kiểm tra phương án đó trước hạn quyết định; không chỉ đổi trạng thái sang đủ.

### Bước 4. Ban hành quyết định

Quyết định ghi rõ lớp, kỳ, thời điểm hiệu lực, căn cứ chính sách, sĩ số chốt, điều kiện nguồn lực và ngoại lệ nếu có. Với ví dụ 24 người, quyết định mở phải tham chiếu đúng ngoại lệ sĩ số đã được duyệt.

Không có quyết định hợp lệ trước 12:00 ngày 04/08/2027 thì quy trình của tình huống kết thúc theo nhánh không mở. Muốn gia hạn phải có căn cứ thay đổi mốc hợp lệ trước hạn, kèm thông báo; không ngầm kéo dài do chưa có người bấm duyệt.

### Bước 5. Xác nhận từng lượt đăng ký và nghĩa vụ liên quan

Khi lớp được mở:

- Xác nhận các lượt giữ chỗ đủ điều kiện thuộc danh sách quyết định.
- Không tự nâng người chờ phúc khảo hoặc người trong danh sách chờ thành đã xác nhận.
- Lập nghĩa vụ học phí cho đúng lượt đăng ký được xác nhận theo chính sách học phí áp dụng.
- Công bố lịch, hướng dẫn học và thời hạn xử lý thay đổi nếu có.

Cần kiểm soát việc hoàn tất đồng bộ giữa trạng thái lớp, danh sách học và nghĩa vụ học phí. Nếu một bước lỗi, hồ sơ phải thể hiện việc đang đối soát, không được gửi kết quả thành công cho người chưa được cấp quyền học. Thực hiện lại một quyết định không được tạo hai lần đăng ký chính thức hay hai khoản phải thu cho cùng nghĩa vụ.

Khi lớp không mở, kết thúc các lượt giữ chỗ theo lý do lớp không được tổ chức. Người học không bị ghi là tự ý bỏ học hay không đạt học phần. Phương án thay thế được xử lý riêng theo quyền lựa chọn của họ và quy định chuyển lớp.

## 9. Tranh suất cuối và danh sách chờ

Giả sử lớp đã có 29 chỗ hợp lệ trên sức chứa 30. Hai người P và Q cùng gửi yêu cầu cho chỗ cuối:

1. Chỉ một người được cấp chỗ cuối theo thứ tự xét hợp lệ đã được công bố.
2. Người còn lại chỉ nhận trạng thái danh sách chờ hoặc kết quả hết chỗ.
3. Sau hai yêu cầu, số chỗ đã cấp tối đa vẫn là 30.
4. Nếu có lỗi gửi phản hồi và P thử lại, yêu cầu lặp không được chiếm thêm một chỗ.

Quy định thứ tự có thể dựa trên nhóm ưu tiên rồi đến thời điểm ghi nhận hợp lệ; bài học không mặc định mọi cơ sở dùng “ai bấm trước”. Trường hợp sức chứa dành riêng cho một khóa, một người thuộc nhóm khác không được lấy suất cuối của nhóm được bảo lưu chỉ vì tổng số người còn dưới 30.

### Lời mời từ danh sách chờ không phải suất học chính thức

Một chính sách danh sách chờ cần nêu:

- Ai được nhận lời mời tiếp theo và tiêu chí thứ tự.
- Lời mời có tạm khóa một chỗ hay chỉ là hỏi nhu cầu.
- Hạn chấp nhận và điều kiện học vụ phải kiểm tra lại.
- Mốc cuối mà người mới được tính vào sĩ số quyết định.
- Xử lý lời mời hết hạn, từ chối hoặc gửi chậm.

Trong ví dụ, nếu một lượt giữ chỗ bị giải phóng trước 17:00, có thể mời người đầu hàng chờ. Chỉ khi người đó được kiểm tra và được cấp chỗ trước mốc chốt, họ mới có thể được tính vào sĩ số. Nếu hoàn tất sau mốc chốt, không đưa ngược vào tập ban đầu. Việc đăng ký bổ sung chỉ tiến hành nếu chính sách cho phép và lớp đã được quyết định mở trên căn cứ hợp lệ khác, hoặc có quy trình quyết định bổ sung được duyệt.

Khi lớp không mở, danh sách chờ cũng kết thúc theo lớp đó. Không được chuyển cả hàng chờ sang một lớp khác rồi giữ nguyên quyền ưu tiên mà chưa có quy tắc và lựa chọn phù hợp.

## 10. Kiểm tra lại các biến động học vụ

### 10.1. Kết quả phúc khảo

Người học khóa K25 đang chờ phúc khảo CTDL101 chưa có bằng chứng đạt tiên quyết. Theo tình huống, hồ sơ đó không được tính vào sĩ số chốt. Nếu kết quả đạt được ghi nhận sau 17:00, đây là dữ kiện mới để xét đăng ký bổ sung theo quy định, không phải lý do sửa lùi sĩ số từ 24 thành 25.

Nếu cơ sở có chính sách cho phép nhập học phần trong khi chờ phúc khảo, cần nêu rõ trạng thái, người chịu trách nhiệm, hạn bổ sung và hậu quả khi kết quả không đạt. Không tự giả định ngoại lệ đó tồn tại.

### 10.2. Học lại

Người học đã không đạt CSDL201 và đăng ký học lại không bị loại chỉ vì đã có lần học trước. Cần kiểm tra đúng quy định học lại của cơ sở, điều kiện tiên quyết, lịch, giới hạn khối lượng và khả năng nhận chỗ.

Lần đăng ký học lại được ghi nhận riêng. Điểm của lần học trước vẫn giữ lịch sử và cách tính tích lũy thực hiện theo chính sách tương ứng, không thuộc quyết định mở lớp. Lần thi cũ không được tính là một người đăng ký mới.

### 10.3. Công nhận tín chỉ

Cần phân biệt hai tác động:

- Công nhận một học phần tương đương **tiên quyết** có thể làm người học đủ điều kiện đăng ký CSDL201.
- Công nhận đủ tín chỉ **CSDL201** có thể làm thay đổi nhu cầu phải học CSDL201, tùy quy định học cải thiện hoặc học bổ sung.

Phải đọc đúng phạm vi quyết định công nhận: ai được công nhận, cho chương trình nào, học phần nào và từ khi nào. Không thể dùng một quyết định công nhận tiên quyết để kết luận người học đã hoàn thành CSDL201.

### 10.4. Trùng lịch và thay đổi lịch

Lịch dự kiến vẫn cần được sử dụng theo cơ chế đã công bố. Nếu trường chỉ chặn trùng lịch ở lớp chính thức nhưng bỏ qua toàn bộ lớp có điều kiện, người học có thể được giữ chỗ ở hai lớp cùng giờ rồi không thể xác nhận cả hai.

Với tình huống An Minh, lượt giữ chỗ đã tham gia kiểm tra xung đột từ lúc tiếp nhận. Khi đổi lịch CSDL-A01, phải đánh giá lại những người đã giữ chỗ và cho họ biết phương án. Nếu sau điều chỉnh chỉ còn 23 người đủ điều kiện theo tập quyết định mới được phép sử dụng, lớp phải quay lại bước đánh giá và phê duyệt thích hợp. Không giữ con số 25 cũ nhưng xác nhận một lịch khác làm hai người không thể học.

Việc cho phép dùng tập dữ liệu điều chỉnh sau mốc chốt phải có căn cứ. Không tự xây một tập mới ngoài quy trình chỉ để đạt ngưỡng.

## 11. Không mở lớp và hủy sau xác nhận là hai tình huống khác nhau

| Nội dung | Không mở sau giai đoạn có điều kiện | Hủy sau khi đã xác nhận chính thức |
|---|---|---|
| Cam kết trước đó | Chưa cam kết tổ chức chính thức | Đã có quyết định cam kết tổ chức |
| Hồ sơ cần lưu | Kết quả đánh giá điều kiện và lý do không mở | Quyết định hủy, lý do và tác động sau cam kết |
| Người học | Giải phóng lượt giữ chỗ; hướng dẫn lựa chọn khác | Xử lý đăng ký đã xác nhận và kế hoạch học đã dựa vào lớp |
| Học phí trong tình huống | Chưa lập nghĩa vụ học phí | Kiểm tra và điều chỉnh nghĩa vụ đã lập |
| Chuyển lớp | Không tự chuyển nếu chưa có sự lựa chọn hoặc căn cứ cho phép | Phải kiểm tra lớp đích, chỗ trống, lịch, học phí và quyền lựa chọn |
| Lịch sử học tập | Không tạo kết quả không đạt | Không quy việc hủy của cơ sở thành lỗi học tập của người học |

Với cơ sở có thu tiền trước khi lớp chính thức, phải quản lý riêng khoản đã thu, điều kiện khấu trừ hoặc hoàn trả và thời hạn xử lý theo chính sách của cơ sở. Không suy ra “chưa mở chính thức thì chưa có giao dịch tiền”. Tình huống An Minh chủ động chọn không thu ở bước có điều kiện nên không có khoản tiền thu trước để hoàn tại nhánh không mở.

Nếu mở lớp ít người do hỗ trợ kế hoạch tốt nghiệp, cần nhận diện đúng người có nhu cầu và căn cứ chương trình của họ. Không được hứa rằng cứ cần tốt nghiệp là được miễn mọi điều kiện. Thiếu học phần trong kế hoạch tốt nghiệp cũng không tự tạo quyền dự thi, đạt điểm hoặc công nhận tốt nghiệp.

## 12. Hồ sơ để giải thích được quyết định

Một hồ sơ quyết định hữu ích phải trả lời được: **“Vì sao lớp này được mở hoặc không mở, dựa trên dữ kiện nào tại thời điểm đó?”**

Tối thiểu gồm:

- Mã lớp, mã học phần, kỳ, đơn vị phụ trách và phạm vi người học.
- Phiên bản chính sách mở lớp, quy định đăng ký và các căn cứ học vụ được dùng.
- Mốc chốt, múi giờ, quy tắc bao gồm hoặc loại trừ sự kiện đúng hạn.
- Danh sách lần đăng ký được tính, danh sách bị loại và lý do của từng trường hợp.
- Tham chiếu chương trình theo khóa và quyết định công nhận có liên quan.
- Bằng chứng giảng viên, phòng, lịch và tình trạng chấp thuận nguồn lực.
- Quyết định ngoại lệ: điều kiện được miễn, người duyệt, lý do và thời hạn.
- Kết quả cuối, người có thẩm quyền, thời điểm ban hành và có hiệu lực.
- Các bước xác nhận đăng ký, lập hoặc điều chỉnh học phí, gửi thông báo và kết quả đối soát.
- Các quyết định điều chỉnh sau đó, liên kết với hồ sơ cũ thay vì xóa lịch sử.

Người học chỉ cần thấy trạng thái và căn cứ liên quan đến hồ sơ của mình. Danh sách đầy đủ của lớp, kết quả phúc khảo cá nhân hoặc quyết định công nhận của người khác không phải nội dung được công khai mặc định trong thông báo mở lớp.

## Sản phẩm mẫu: hồ sơ xác nhận CSDL-A01 đầu-cuối

### Đầu vào và diễn biến

Dùng nguyên chính sách An Minh ở mục 5 và năm nhóm không chồng lặp ở mục 6: 29 người có nhu cầu, 26 nhãn giữ chỗ, nhưng chỉ 24 người đủ điều kiện. Giảng viên và phòng cho 30 người đã được xác nhận, lịch không đổi. Đây là một nhánh minh họa độc lập: Trưởng phòng Đào tạo duyệt ngoại lệ sĩ số lúc 10:00 ngày 04/08/2027; người được giao thẩm quyền ban hành quyết định mở lúc 10:45, có hiệu lực lúc 11:00 cùng ngày. Các mốc đều theo Asia/Ho_Chi_Minh.

Từ công bố có điều kiện, đơn vị nhận đăng ký và kiểm tra chương trình theo khóa. Đến 17:00 ngày 03/08, đơn vị khóa tập quyết định, đối soát 24 người, xác nhận nguồn lực rồi trình ngoại lệ. Ngoại lệ được duyệt là căn cứ trình quyết định mở, không thay thế quyết định mở. Từ 11:00 ngày 04/08, lớp chính thức; các lần đăng ký hợp lệ được xác nhận, nghĩa vụ học phí được lập và kết quả được thông báo, đối soát.

### Đầu ra hoàn chỉnh: bản ghi quyết định và kết quả xử lý

Các mã hồ sơ dưới đây là mã minh họa, không phải văn bản có thật.

| Thành phần hồ sơ | Giá trị phải lưu trong nhánh này |
|---|---|
| Đối tượng quyết định | Học viện An Minh; CSDL-A01; CSDL201; HK1-2027; 3 tín chỉ |
| Căn cứ mở và đăng ký | `AM-ML/2027.1`; `AM-DK/2027.1`; chương trình `CT-CNTT-K25/v1` hoặc `CT-CNTT-K24/v2` gắn với từng người học |
| Tập quyết định | `CHOT-CSDL-A01-20270803`; kết quả giữ chỗ ghi nhận trước 17:00 ngày 03/08/2027; không tính sự kiện đúng 17:00:00 |
| Đối soát | A: 23; B học lại: 1; C chờ phúc khảo: 0; D đã công nhận CSDL201: 0; E danh sách chờ: 0; tổng hợp lệ: 24 |
| Nguồn lực | Giảng viên được phân công; phòng đáp ứng 30 người; lịch đã được kiểm tra cho tập đăng ký hợp lệ |
| Ngoại lệ | `NL-CSDL-A01-01`; Trưởng phòng Đào tạo duyệt lúc 10:00 ngày 04/08/2027; chỉ miễn ngưỡng 25 cho tập 24 người, không miễn nguồn lực hoặc học vụ |
| Quyết định mở | `MO-CSDL-A01-01`; người có thẩm quyền theo hồ sơ phân quyền ban hành lúc 10:45 ngày 04/08/2027; hiệu lực từ 11:00 cùng ngày |
| Lớp và danh sách học | Lớp mở chính thức từ 11:00; xác nhận 24 lần đăng ký hợp lệ của 24 người thuộc A và B |
| Những hồ sơ chưa được học | C: chuyển sang chờ xử lý học vụ, không còn chỗ được bảo đảm; D: rút theo căn cứ công nhận tín chỉ, giải phóng chỗ; E: giữ danh sách chờ, không tự xác nhận |
| Học phí | Không có khoản thu trước; lập đúng một nghĩa vụ cho mỗi lần đăng ký được xác nhận, theo chính sách học phí áp dụng; hồ sơ C, D, E không phát sinh nghĩa vụ chỉ vì lớp được mở |
| Thông báo và đối soát | A, B nhận kết quả xác nhận cùng lịch; C, D, E nhận kết quả riêng của mình; lưu kết quả gửi và đối soát đủ 24 đăng ký cùng 24 nghĩa vụ, không công khai hồ sơ cá nhân của người khác |

Hồ sơ thực thi phải thay mô tả vai trò bằng định danh người phê duyệt, kèm bằng chứng nguồn lực và danh sách chi tiết theo quyền truy cập. Không cần tự đặt mức học phí khi đề bài chưa cung cấp đơn giá: sản phẩm ở đây kiểm chứng đúng đối tượng và thời điểm phát sinh nghĩa vụ, không tính số tiền.

### Bộ tiêu chí chấp nhận dùng để nghiệm thu hồ sơ

| Mã | Given – Khi đã có | When – Khi xử lý | Then – Kết quả phải quan sát được |
|---|---|---|---|
| AC01 | Tập chốt có 24 người hợp lệ, đủ phòng và giảng viên | Duyệt ngoại lệ đúng thẩm quyền, đúng hạn | Hồ sơ có căn cứ ngoại lệ riêng; lớp chưa chính thức nếu chưa có quyết định mở có hiệu lực |
| AC02 | Quyết định mở hợp lệ ban hành 10:45, hiệu lực 11:00 | Tra cứu lúc 10:50 rồi lúc 11:00 | Trước 11:00 chưa xác nhận chính thức theo quyết định; từ 11:00 hiển thị hiệu lực mở, không dùng giờ gửi thông báo làm giờ hiệu lực |
| AC03 | Lớp đã có hiệu lực, A và B vẫn đủ điều kiện theo tập quyết định | Hoàn tất xác nhận và học phí | Có 24 đăng ký chính thức, không thêm C, D, E; số nghĩa vụ đúng 24, chưa khẳng định số tiền |
| AC04 | Một lần xác nhận hoặc gửi thông báo bị lỗi | Thực hiện lại quyết định | Không tạo đăng ký hay nghĩa vụ trùng; hiển thị đang đối soát với hồ sơ chưa hoàn tất, gửi lại thông báo còn thiếu |
| AC05 | Chỉ có 24 người, không có ngoại lệ hay gia hạn hợp lệ | Đến hạn quyết định mà chưa đủ căn cứ mở | Ghi nhận không mở, kết thúc giữ chỗ và hàng chờ theo lớp; không ghi người học tự rút hoặc không đạt |

**Ba điểm thiết kế cần giữ:** (1) Lưu tập chốt và lý do loại C, D, E để kết quả 24 kiểm tra lại được, thay vì đếm nhãn giữ chỗ. (2) Tách phê duyệt ngoại lệ, quyết định mở và xác nhận từng lần đăng ký để một quyền miễn sĩ số không vô tình miễn tiên quyết. (3) Liên kết đăng ký với nghĩa vụ học phí và kết quả gửi, cho phép làm lại phần lỗi mà không nhân đôi quyền học hoặc khoản phải thu.

**Nhánh biên:** Nếu ngoại lệ sĩ số đã được duyệt nhưng phòng mất khả năng đáp ứng trước khi ban hành quyết định, phải kiểm tra phương án thay thế hợp lệ. Nếu đến hạn vẫn không có phòng phù hợp, không mở ở cấu hình đó; không dùng hồ sơ ngoại lệ sĩ số làm bằng chứng miễn điều kiện phòng. Đây là nhánh độc lập với đầu ra mở thành công ở trên.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đếm 29 nhu cầu hoặc 26 nhãn giữ chỗ thành sĩ số mở lớp | Bỏ qua học vụ và quyền giữ chỗ; mở trên dữ liệu không đủ căn cứ | Sai: cộng cả hàng chờ. Đúng: đối soát A–E, chỉ tính 24 người duy nhất đủ điều kiện tại mốc chốt |
| Dùng chương trình mới nhất cho mọi khóa | Miễn hoặc áp tiên quyết sai, đặc biệt khi K24 và K25 có quy tắc khác nhau | Sai: lấy tương đương của K24 áp cho K25. Đúng: gắn từng lần đăng ký với phiên bản chương trình của người học và quyết định công nhận đúng phạm vi |
| Tự chuyển lớp chính thức khi đủ 25 người hoặc khi ngoại lệ được duyệt | Nhầm điều kiện cần với quyết định có thẩm quyền; người học nhận cam kết chưa hợp lệ | Sai: đủ số là mở. Đúng: kiểm tra cả nguồn lực, thẩm quyền và hiệu lực quyết định trước khi đổi trạng thái |
| Đưa kết quả phúc khảo hoặc chỗ cấp lúc 17:01 vào tập chốt cũ | Thay quy tắc thời gian sau khi biết sĩ số, làm mất khả năng giải trình | Sai: sửa 24 thành 25. Đúng: giữ tập chốt, ghi dữ kiện mới và xét bổ sung chỉ theo thủ tục được chính sách cho phép |
| Cấp chỗ cuối cho cả P và Q hoặc cấp thêm khi P gửi lại | Kiểm tra sức chứa rời rạc, đếm yêu cầu thay cho quyền giữ chỗ | Sai: tổng chỗ thành 31. Đúng: chỉ ghi một kết quả cấp suất cuối hợp lệ, người còn lại chờ; yêu cầu lặp trả lại kết quả cũ, không tăng số chỗ |
| Ngoại lệ sĩ số được dùng để bỏ qua phòng hoặc tự xác nhận người chờ phúc khảo | Không lưu phạm vi miễn; tổ chức lớp thiếu điều kiện hoặc nhận người chưa đạt học vụ | Sai: ngoại lệ là miễn mọi điều kiện. Đúng: quyết định ngoại lệ ghi rõ chỉ miễn ngưỡng sĩ số; các điều kiện khác được kiểm chứng riêng |
| Hủy lớp đã chính thức bằng cách đổi về dự kiến, ghi người học tự rút | Xóa dấu vết cam kết, gây sai lịch sử học và nghĩa vụ học phí | Sai: xóa quyết định mở. Đúng: lưu quyết định hủy liên kết quyết định mở, xử lý đăng ký, học phí, thông báo và phương án thay thế có kiểm tra |

## Bài thực hành

Sử dụng đúng chính sách giả định An Minh ở mục 5 và dữ liệu không chồng lặp ở mục 6. Tại mốc chốt có 24 người đủ điều kiện. Giảng viên và phòng đều đã được xác nhận, trừ thay đổi được nêu trong từng bài. Không có việc gia hạn mốc chốt. Các bài độc lập, không cộng dồn dữ kiện; bài 1–2 kiểm tra nền tảng, bài 3–4 xử lý ngoại lệ, bài 5 tổng hợp hồ sơ.

1. **Đếm đúng người:** Một người trong nhóm A gửi hai yêu cầu nhưng chỉ có một lượt giữ chỗ hiệu lực. Báo cáo thô đếm số yêu cầu thành 25. Hãy tính sĩ số quyết định và viết một quy tắc đối soát loại trùng để sửa báo cáo.
2. **Ranh giới thời gian:** Không có ngoại lệ sĩ số. Người đầu danh sách chờ được cấp chỗ lúc 17:01 ngày 03/08/2027. Nhân viên muốn đổi báo cáo chốt thành 25 để mở lớp. Hãy kết luận về đề xuất và ghi rõ kết quả mở lớp nếu không có căn cứ bổ sung hợp lệ khác trước hạn quyết định.
3. **Miễn ngưỡng đúng phạm vi:** Lúc 10:00 ngày 04/08/2027, Trưởng phòng Đào tạo duyệt ngoại lệ sĩ số cho 24 người. Người có thẩm quyền ban hành quyết định mở có hiệu lực lúc 11:00 cùng ngày. Có thể mở lớp không? Hãy lập bảng kết quả cho lớp, nhóm A–B, nhóm C và nhóm E; nêu thời điểm chính thức và nguyên nhân không tự xác nhận người chờ phúc khảo.
4. **Điều kiện không được miễn:** Có ngoại lệ sĩ số hợp lệ nhưng phòng thực hành chưa đáp ứng yêu cầu. Đơn vị đề nghị ghi mở chính thức rồi tìm phòng sau. Hãy quyết định tại hạn cuối nếu không bổ sung được phòng, đồng thời soạn hai dòng kết quả gửi người giữ chỗ: trạng thái và hệ quả học phí theo tình huống.
5. **Hủy sau cam kết:** Sau khi lớp đã được xác nhận hợp lệ và nghĩa vụ học phí đã được lập, cơ sở hủy vì không còn giảng viên. Có được đổi ngược lớp về dự kiến và đánh dấu người học tự rút không? Hãy liệt kê các nhóm hồ sơ phải xử lý, liên kết lịch sử quyết định và điều kiện để chuyển sang lớp khác; không tự giả định chính sách hoàn tiền chưa được cung cấp.

<details>
<summary>Đáp án gợi ý bài thực hành 1–5</summary>

1. Vẫn là **24 người duy nhất**, không phải 25 yêu cầu. Nhóm A chỉ có 23 người; người gửi lại không tạo thêm người học. Báo cáo phải chọn lần đăng ký còn hiệu lực theo từng người, đúng lớp và kỳ, kiểm tra điều kiện rồi đếm người duy nhất; vẫn lưu yêu cầu lặp để giải trình.
2. **Không được sửa tập chốt.** Chỗ cấp lúc 17:01 không làm sĩ số ban đầu thành 25 vì chính sách chỉ nhận kết quả ghi trước 17:00. Không có ngoại lệ hay thủ tục quyết định bổ sung hợp lệ khác thì 24 chưa đủ ngưỡng thông thường; đến hạn quyết định phải kết thúc theo nhánh không mở. Dữ kiện mới được lưu riêng, không sửa lùi thời gian cấp chỗ.
3. **Có thể mở theo ngoại lệ** nếu quyết định và toàn bộ điều kiện khác hợp lệ. Bảng kết quả cần có:

   | Đối tượng | Kết quả và căn cứ |
   |---|---|
   | Lớp CSDL-A01 | Chính thức từ 11:00 theo quyết định có hiệu lực, không phải từ 10:00 khi duyệt ngoại lệ |
   | A–B | Xác nhận 24 lần đăng ký hợp lệ của 24 người |
   | C | Chờ xử lý học vụ, không tự xác nhận vì chưa có bằng chứng đạt tiên quyết |
   | E | Vẫn là danh sách chờ, không tự có chỗ |

   Phê duyệt sĩ số không miễn điều kiện chương trình và không thay việc xử lý từng lần đăng ký.
4. **Không mở ở cấu hình thiếu phòng** nếu đến hạn vẫn không có phương án hợp lệ. Ngoại lệ chỉ miễn ngưỡng sĩ số, không miễn phòng. Hai dòng thông báo có thể là: “CSDL-A01 không được mở do chưa có phòng đáp ứng yêu cầu; lượt giữ chỗ của bạn kết thúc vì lớp không tổ chức.” và “Theo chính sách tình huống, chưa có khoản thu trước hay nghĩa vụ học phí từ lượt giữ chỗ này; phương án khác cần được kiểm tra và lựa chọn riêng.”
5. **Không được xóa cam kết hoặc gán tự rút.** Giữ quyết định mở, thêm quyết định hủy liên kết nó; xử lý trạng thái lớp, các lần đăng ký đã xác nhận, danh sách chờ, nghĩa vụ học phí đã lập, thông báo và phương án thay thế. Nếu đã thu tiền, đối chiếu khoản thu với chính sách điều chỉnh/hoàn trả của cơ sở thay vì tự chọn mức hoàn. Chuyển lớp phải kiểm tra lớp đích, chỗ trống, lịch, học phí và quyền lựa chọn; không tự chuyển cả danh sách. Cách này giữ nguyên nguyên nhân hủy thuộc cơ sở, không tạo kết quả học không đạt cho người học.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao học phần CSDL201 tồn tại trong chương trình nhưng CSDL-A01 vẫn có thể không mở trong HK1-2027?
2. Lớp đã chính thức có đồng nghĩa mọi lần đăng ký trong hàng chờ đã chính thức và được dự thi không?
3. Quyết định mở đã có hiệu lực nhưng thông báo gửi thất bại thì thời điểm chính thức có tự chuyển sang giờ gửi lại không?
4. Công nhận học phần tương đương tiên quyết khác công nhận đủ tín chỉ CSDL201 ở điểm nào khi đếm người đủ điều kiện?
5. Vì sao mở lớp ít người để hỗ trợ kế hoạch tốt nghiệp không tự cho phép vượt sức chứa hoặc bỏ qua tiên quyết?
6. Khi đổi lịch sau mốc chốt, có được giữ nguyên sĩ số cũ dù hai người không thể học lịch mới không? Cần kiểm chứng gì trước khi quyết định điều chỉnh?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Học phần là đơn vị trong chương trình; lớp học phần là lần tổ chức cụ thể trong một kỳ. Nhu cầu, nguồn lực, điều kiện tổ chức và phê duyệt có thể không đủ cho lớp đó, dù người học vẫn cần hoàn thành học phần.
2. Không. Quyết định của lớp chỉ cam kết tổ chức; mỗi lần đăng ký còn phải có chỗ và đủ học vụ. Lần thi có lịch, điều kiện dự thi riêng, nên cả hai trạng thái trên đều không tự cấp quyền dự mọi lần thi.
3. Không trong chính sách tình huống. Phải giữ thời điểm hiệu lực trong quyết định, ghi riêng lỗi gửi và gửi lại. Nếu đổi hiệu lực theo giờ gửi lại sẽ nhầm hành vi truyền đạt với hành vi ban hành quyết định.
4. Công nhận tương đương tiên quyết có thể giúp đạt điều kiện vào CSDL201. Công nhận chính CSDL201 có thể loại nhu cầu học ở lần đăng ký hiện tại; tại An Minh phải rút nếu không có học cải thiện được duyệt. Cả hai đều phải đúng người, chương trình và hiệu lực.
5. Mục đích hỗ trợ không thay phạm vi ngoại lệ. Sức chứa bảo vệ khả năng tổ chức, tiên quyết theo chương trình bảo vệ điều kiện học; chỉ điều khoản được miễn đúng thẩm quyền mới thay đổi được, không phải cứ gần tốt nghiệp là miễn mọi điều kiện.
6. Không được giữ con số cũ một cách máy móc. Phải kiểm tra lại xung đột của từng lần đăng ký, phạm vi nguồn lực và quyền sử dụng tập dữ liệu điều chỉnh theo chính sách. Nếu tập hợp lệ giảm thì phải đánh giá lại ngưỡng và phê duyệt phù hợp; không tự tạo tập mới sau hạn để hợp thức hóa mở lớp.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hồ sơ chỉ rõ cơ sở, kỳ, lớp và học phần; không dùng mã học phần thay cho mã lớp khi ra quyết định.
- [ ] Mỗi lần đăng ký truy được chương trình theo khóa và chính sách đăng ký có hiệu lực, không mặc định dùng phiên bản mới nhất.
- [ ] Ngưỡng tối thiểu, tối đa, phần chỗ bảo lưu và quyền miễn được nêu riêng, có căn cứ chính sách.
- [ ] Mốc chốt ghi đủ múi giờ và quy tắc trước/đúng/sau mốc; yêu cầu gửi và kết quả cấp chỗ được phân biệt.
- [ ] Báo cáo đếm người duy nhất từ lần đăng ký hợp lệ; hàng chờ, phúc khảo chưa đạt và công nhận tín chỉ được đối soát bằng lý do.
- [ ] Thử hai yêu cầu tranh suất cuối và một yêu cầu gửi lại: không vượt sức chứa, không cấp thêm chỗ do lặp.
- [ ] Giảng viên, phòng và lịch đều có bằng chứng; ngoại lệ sĩ số không vô tình miễn nguồn lực hoặc tiên quyết.
- [ ] Quyết định có người đúng thẩm quyền, giờ ban hành và giờ hiệu lực; giờ thông báo được lưu riêng.
- [ ] Khi lớp chính thức, danh sách xác nhận khớp tập được duyệt và mỗi nghĩa vụ học phí chỉ được lập một lần cho đúng đăng ký.
- [ ] Đổi lịch, dữ kiện học vụ sau hạn hoặc gia hạn đều có quy trình điều chỉnh hợp lệ, không sửa âm thầm tập chốt cũ.
- [ ] Không mở và hủy sau xác nhận được thử riêng, giữ lịch sử, xử lý chờ/đăng ký/học phí và không ghi người học tự rút hay không đạt sai nguyên nhân.
- [ ] Thông báo chỉ lộ dữ kiện người học được phép thấy; lỗi gửi hoặc xác nhận có dấu vết đối soát và cách làm lại không tạo trùng.

## Các điểm cần nhớ

- Mở có điều kiện phải chỉ rõ điều kiện còn thiếu và hạn quyết định, không chỉ là một nhãn giao diện.
- Lớp chính thức, đăng ký chính thức và quyền dự thi là các quyết định khác nhau.
- Sĩ số dùng để mở lớp phải là số người đủ điều kiện theo tập dữ liệu chốt, không phải số yêu cầu hay tổng nhu cầu.
- Ngưỡng tối thiểu phục vụ quyết định tổ chức; sức chứa tối đa kiểm soát việc cấp chỗ. Đạt ngưỡng tối thiểu không cho phép vượt tối đa.
- Chương trình theo khóa, học lại, phúc khảo và công nhận tín chỉ có thể làm thay đổi việc một người được tính hay không.
- Mốc chốt dữ liệu, thời điểm quyết định có hiệu lực và thời điểm gửi thông báo phải được tách biệt.
- Ngoại lệ chỉ có giá trị trong phạm vi, thẩm quyền và thời hạn được cho phép. Mọi quy tắc đều phải truy được về cơ sở đào tạo và phiên bản chính sách cụ thể.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học**. Tra cứu phần kế hoạch giảng dạy, tổ chức đăng ký học tập, công nhận kết quả và trách nhiệm ban hành quy chế của cơ sở đào tạo; khi áp dụng phải kiểm tra văn bản sửa đổi và quy chế cơ sở đang có hiệu lực tại [cổng Bộ GDĐT](https://moet.gov.vn/).
2. **European Commission – ECTS Users’ Guide 2015**. Tra cứu mục Course Catalogue, thông tin học phần, điều kiện tiên quyết và công nhận tín chỉ để xác định thông tin cần công bố cho người học trước đăng ký và khi thay đổi kế hoạch tại [cổng giáo dục của Ủy ban châu Âu](https://education.ec.europa.eu/).
3. **1EdTech Consortium – Edu-API specification**. Tra cứu cách mô tả thông tin đào tạo và quan hệ ghi danh để đối chiếu ranh giới lớp được tổ chức, kỳ học và lần đăng ký khi trao đổi dữ liệu; xem đặc tả chính thức tại [1EdTech](https://www.1edtech.org/).

Các nguồn trên hỗ trợ kiểm chứng căn cứ đào tạo, thông tin công bố và ranh giới dữ liệu; không nguồn nào được dùng ở đây để suy ra ngưỡng 25/30, hạn quyết định hay quyền ngoại lệ của An Minh. Những giá trị đó chỉ là chính sách giả định đã khai báo trong bài.
