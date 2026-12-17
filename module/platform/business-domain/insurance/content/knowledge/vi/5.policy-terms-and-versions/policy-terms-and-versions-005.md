# Lưu ngày ghi nhận thay đổi và ngày thay đổi có hiệu lực

> Một thay đổi được nhập hôm nay có thể áp dụng từ một ngày khác, nhưng không được phép làm hệ thống quên rằng hôm qua nó chưa biết thay đổi ấy. Khi phân tích nghiệp vụ bảo hiểm, phải lưu riêng thời điểm ghi nhận, khoảng hiệu lực và căn cứ chấp thuận để vừa chọn đúng điều khoản cho sự kiện, vừa giải thích được một quyết định đã đưa ra trước đó.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt ngày yêu cầu, ngày chấp thuận, ngày có hiệu lực và thời điểm hệ thống ghi nhận một thay đổi bảo hiểm.
- Mô tả hai trục thời gian để trả lời riêng câu hỏi “điều gì áp dụng cho sự kiện?” và “tại lần quyết định đó, hệ thống biết điều gì?”.
- Đặc tả cách ghi thay đổi tương lai, nhập muộn và sửa ngày hiệu lực mà không ghi đè lịch sử.
- Chọn phiên bản theo người, quyền lợi, ngày sự kiện và mốc tri thức của lần xét; không dùng ngày nộp bổ sung làm ngày phát sinh quyền lợi.
- Tính và đối chiếu phần chi thêm khi sửa đổi ảnh hưởng hồ sơ cũ, đồng thời kiểm soát yêu cầu trùng, khoản đã chi và hạn mức dùng chung.
- Xây dựng dữ liệu kiểm thử cho biên thời gian, thay đổi chồng lấn, phê duyệt chưa hoàn tất và tái xét quyết định.

Bài học dành cho phân tích nghiệp vụ bảo hiểm, không phải hướng dẫn triển khai một cơ sở dữ liệu cụ thể. Các mã hợp đồng, con người, điều khoản, ngày tháng và số tiền trong tình huống đều là **giả định học tập**. Không từ ví dụ suy ra quyền hồi tố, nghĩa vụ trả tiền hoặc cách giải quyết tranh chấp của một hợp đồng thật.

## 1. Vì sao một trường “ngày cập nhật” không đủ?

Giả sử nhân viên nhập ngày 03/07 một xác nhận sửa đổi có hiệu lực từ 01/07. Một trường như “ngày cập nhật gần nhất: 03/07” chỉ cho biết đã có thao tác vào ngày đó. Nó không trả lời được:

- Quyền lợi mới áp dụng cho sự kiện ngày 02/07 hay chỉ từ 03/07?
- Bản sửa đổi có được chấp thuận hay mới là yêu cầu của bên mua?
- Hệ thống đã biết nội dung đó khi xét hồ sơ ngày 02/07 chưa?
- Sau này sửa lại ngày hiệu lực, làm sao dựng lại căn cứ của quyết định ban đầu?
- Thay đổi áp dụng cho cả hợp đồng hay chỉ một người và một quyền lợi?
- Hạn mức được tăng là trần của cùng kỳ hay là một quỹ mới?

Vấn đề không chỉ là có bao nhiêu cột ngày. Vấn đề là **mỗi mốc có ý nghĩa nghiệp vụ khác nhau**, và hệ thống phải giữ được quan hệ giữa chúng.

| Câu hỏi | Trục hoặc bằng chứng cần dùng | Cách làm sai thường gặp |
|---|---|---|
| Quyền lợi nào áp dụng cho sự kiện ngày 15/06? | Hiệu lực của điều khoản, đối tượng và quyền lợi tại mốc nghiệp vụ phù hợp | Lấy bản đang hiển thị hôm nay |
| Hôm 10/08 đã căn cứ vào bản nào để duyệt? | Lịch sử ghi nhận cùng ảnh chụp hoặc phiên bản của lần quyết định | Chạy lại bằng dữ liệu mới rồi coi đó là quyết định cũ |
| Tại sao thay đổi áp dụng từ 01/06 nhưng nhập ngày 20/08? | Hồ sơ sửa đổi, chấp thuận, lý do nhập muộn hoặc sửa sai | Sửa ngày ghi nhận về 01/06 để hai ngày trông giống nhau |
| Ai đã phê duyệt một thay đổi? | Lịch sử trạng thái và thẩm quyền | Suy từ người nhập dữ liệu |
| Có phải trả thêm tiền cho hồ sơ cũ không? | Quy tắc tái xét, quyền lợi được tính lại, đã chi và sổ hạn mức | Tăng hạn mức rồi tự phát lệnh chi |

Một bản thay đổi cần gắn với **nội dung đã được chấp thuận**, không chỉ với thời điểm lưu tập tin. NAIC giải thích endorsement/rider là một sửa đổi của hợp đồng và khuyến nghị giữ văn bản thể hiện sửa đổi. Nguồn này thuộc bối cảnh Hoa Kỳ; bài học chỉ dùng để nhấn mạnh việc giữ căn cứ của thay đổi, không áp đặt điều kiện hiệu lực cho hợp đồng tại Việt Nam. [NAIC — Adding an Endorsement or Rider](https://content.naic.org/article/what-you-need-know-about-adding-endorsement-or-rider-existing-insurance-policy).

## 2. Đặt tên đúng cho từng mốc

### 2.1. Các mốc thường cần trong một yêu cầu thay đổi

| Mốc | Ý nghĩa cần chốt trong đặc tả | Không được dùng thay cho |
|---|---|---|
| Ngày khách hàng gửi yêu cầu | Lúc bên mua hoặc người có tư cách đề nghị thay đổi | Ngày thay đổi được chấp thuận |
| Ngày tổ chức tiếp nhận | Lúc tổ chức nhận yêu cầu qua một kênh | Ngày hệ thống đích đã ghi dữ liệu |
| Thời điểm chấp thuận | Lúc chủ thể có thẩm quyền quyết định chấp nhận nội dung | Ngày hiệu lực, nếu điều kiện chưa xác định như vậy |
| Ngày hoặc thời điểm hiệu lực | Lúc nội dung thay đổi bắt đầu áp dụng trong phạm vi được xác định | Ngày nhập máy hoặc ngày ký mặc định |
| Thời điểm ghi nhận | Lúc bản ghi hoặc sự kiện được hệ thống có thẩm quyền lưu nhận | Ngày khách hàng nói rằng thay đổi đã xảy ra |
| Ngày phát hành hoặc gửi xác nhận | Lúc tài liệu được phát hành hoặc thông báo | Bằng chứng rằng mọi điều kiện hiệu lực đã đủ |
| Ngày xảy ra sự kiện bảo hiểm | Mốc dùng để chọn phạm vi, điều khoản và phiên bản theo quy tắc sản phẩm | Ngày tiếp nhận hồ sơ yêu cầu chi trả |
| Thời điểm quyết định hồ sơ | Lúc một lần xét đưa ra kết quả dựa trên dữ kiện cụ thể | Ngày thanh toán thành công |

Đừng thêm tất cả các trường vào mọi màn hình theo thói quen. Người phân tích phải xác định trường nào cần cho quy trình, ai tạo, ai xác nhận và sự khác biệt đó có làm thay đổi quyết định hay không.

Ví dụ, một yêu cầu đổi địa chỉ liên hệ không nhất thiết được mô hình như sửa đổi hạn mức. Nhưng nếu địa chỉ là dữ kiện xác định địa điểm tài sản được bảo hiểm, việc đổi địa chỉ có thể liên quan phạm vi rủi ro. Cần phân loại **nội dung thay đổi**, không suy hiệu lực chỉ từ nhãn “thông tin khách hàng”.

### 2.2. Ngày nghiệp vụ và dấu thời gian kỹ thuật

“Hiệu lực từ ngày 01/07” có thể là một quy tắc theo ngày địa phương. “Hệ thống ghi nhận lúc 2027-07-03T02:15:00Z” là một thời điểm cụ thể.

Đặc tả phải làm rõ:

1. Mốc hiệu lực có giờ hay chỉ có ngày?
2. Nếu chỉ có ngày, ngày đó được hiểu theo lịch và múi giờ nào?
3. Sự kiện vào đúng biên đầu hoặc cuối được chọn thế nào?
4. Hệ thống nguồn và hệ thống nhận có đồng hồ, độ chính xác và độ trễ ra sao?
5. Dữ liệu được nhập lại sau sự cố có giữ thời gian nguồn riêng không?

Không tự đổi một ngày hiệu lực thành nửa đêm UTC nếu nghiệp vụ định nghĩa theo ngày tại Việt Nam. Cũng không dùng thời gian do trình duyệt người dùng gửi lên làm bằng chứng duy nhất cho thời điểm hệ thống chấp nhận dữ liệu.

Nếu một hồ sơ chỉ biết “sự kiện xảy ra trong ngày”, còn thay đổi hiệu lực giữa ngày, phải ghi nhận thiếu độ chính xác và xác minh theo quy trình. Không tự gán 00:00 chỉ để truy vấn luôn trả về một kết quả.

### 2.3. “Ghi nhận” ở hệ thống nào?

Một tổ chức có thể nhận cùng thay đổi tại nhiều nơi:

```
03/07 09:15: hệ thống quản lý hợp đồng nhận thay đổi đã chấp thuận
03/07 09:17: dịch vụ xử lý quyền lợi nhận bản sao đồng bộ
03/07 23:00: kho báo cáo nạp dữ liệu
```

Ba thời điểm này không đồng nghĩa. Một quyết định tại hệ thống xử lý quyền lợi lúc 09:16 không thể được mô tả như đã nhìn thấy bản sao đến lúc 09:17, trừ khi nó thực sự tra được nguồn trực tiếp bằng một cơ chế khác đã lưu bằng chứng.

Cần chỉ rõ:

- Thời điểm ghi nhận ở nguồn có thẩm quyền.
- Thời điểm nhận tại hệ thống sử dụng.
- Phiên bản hoặc mã sự kiện nguồn.
- Điểm chốt dữ liệu thực sự dùng trong lần quyết định.
- Cách phát hiện và xử lý đồng bộ chậm.

Một dấu thời gian nhận ở kho báo cáo không chứng minh thời điểm doanh nghiệp lần đầu biết sự việc. Vì vậy, trong báo cáo nên dùng nhãn cụ thể như “đã được hệ thống nguồn ghi nhận”, không viết quá rộng thành “doanh nghiệp đã biết” nếu chưa có căn cứ.

## 3. Hai trục thời gian cho cùng một sự thật nghiệp vụ

### 3.1. Trục hiệu lực

Trục này mô tả **khoảng thời gian nội dung áp dụng trong nghiệp vụ**.

Ví dụ giả định:

```
V1 áp dụng cho sự kiện từ 01/01/2027 đến trước 01/07/2027
V2 áp dụng cho sự kiện từ 01/07/2027 đến trước 01/01/2028
```

Khoảng hiệu lực cần có **phạm vi đối tượng**: hợp đồng nào, người nào, quyền lợi nào, điều khoản nào. Một bản bổ sung chỉ sửa mức MED của Lan không tự sửa quyền lợi HOSP của cả gia đình.

Trong mô hình này, điều kiện lựa chọn được viết bằng khoảng nửa kín:

```
effective_from <= ngày_sự_kiện < effective_to
```

Đây là **quy ước của mô hình học tập**, không phải quy định rằng hợp đồng thật luôn dùng cách ghi cuối kỳ giống nhau. Nếu tài liệu ghi “đến hết ngày 31/12”, việc chuyển thành mốc loại trừ 01/01 cần được mô tả và kiểm thử, không âm thầm thay nội dung hợp đồng.

### 3.2. Trục ghi nhận

Trục này mô tả **khoảng mà hệ thống lưu giữ một nhận định cụ thể như bản đang có giá trị để truy vấn**.

Ví dụ:

```
Từ lúc ghi nhận ngày 03/07 đến trước lúc sửa ngày 20/08:
  hệ thống lưu rằng V2 bắt đầu từ 01/07

Từ lúc sửa ngày 20/08 trở đi:
  hệ thống lưu rằng V2 bắt đầu từ 01/06
```

Cả hai nhận định đều cần được truy nguyên. Nhận định cũ không còn là dữ liệu hiện hành, nhưng vẫn giải thích được một quyết định trước 20/08.

Khoảng ghi nhận trong mô hình có thể được biểu diễn:

```
recorded_from <= mốc_tri_thức < recorded_to
```

Cần định nghĩa chính xác recorded_from là lúc nào theo thiết kế thực tế: thời điểm nhận sự kiện, thời điểm giao dịch bắt đầu, thời điểm cam kết dữ liệu hay mốc do cơ sở dữ liệu quản lý. Không coi những cơ chế khác nhau là tương đương.

### 3.3. Hai câu hỏi phải luôn được tách

| Câu hỏi | Mốc hiệu lực | Mốc ghi nhận |
|---|---|---|
| Dựng lại quyết định ngày 10/08 cho sự kiện 15/06 | 15/06 | Mốc dữ liệu thực sự dùng ngày 10/08 |
| Tái xét hôm 20/08 cho cùng sự kiện 15/06 | Vẫn 15/06 | Mốc dữ liệu mới sau sửa đổi |
| Đối chiếu một sự kiện 15/05 sau ngày sửa | 15/05 | Sau sửa, nhưng không bỏ điều kiện hiệu lực |
| Xem cấu hình tương lai đã được chấp thuận | Ngày tương lai cần xem | Mốc ghi nhận hiện tại |

Một ngày sự kiện không đủ cho câu hỏi tái dựng lịch sử; một ngày nhập không đủ để chọn phạm vi bảo hiểm.

MariaDB mô tả bảng hai trục thời gian bằng việc kết hợp quản lý phiên bản hệ thống với khoảng thời gian do ứng dụng xác định. Bài học vận dụng sự phân tách này vào điều khoản bảo hiểm; không yêu cầu phải sử dụng MariaDB hoặc một tính năng cụ thể. [MariaDB — Bitemporal Tables](https://mariadb.com/docs/server/reference/sql-structure/temporal-tables/bitemporal-tables).

### 3.4. Đừng nhầm tên cột của công nghệ với ý nghĩa nghiệp vụ

Một sản phẩm cơ sở dữ liệu có thể đặt tên cột là ValidFrom/ValidTo nhưng dùng chúng cho **thời gian hệ thống**, không phải hiệu lực hợp đồng. Microsoft nêu SQL Server temporal tables lưu phiên bản cũ và quản lý mốc thời gian dựa trên giao dịch; tài liệu của sản phẩm mô tả mốc bắt đầu giao dịch theo UTC. Vì vậy, bật lưu lịch sử tự động không tự tạo ra ngày hiệu lực nghiệp vụ hoặc thẩm quyền sửa đổi. [Microsoft Learn — Temporal tables](https://learn.microsoft.com/en-us/sql/relational-databases/tables/temporal/overview?view=sql-server-ver17).

Đầu ra BA nên có từ điển ý nghĩa độc lập với tên cột cuối cùng. Nhóm phát triển sau đó ánh xạ sang công nghệ được chọn, ghi rõ khác biệt và giới hạn.

## 4. Phân biệt các loại thay đổi trước khi lưu

### 4.1. Thay đổi có hiệu lực trong tương lai

Ngày 10/06 đã chấp thuận tăng quyền lợi từ 01/07. Trước 01/07, hệ thống có thể biết nội dung mới nhưng chưa áp dụng nó cho sự kiện 20/06.

Hai điều đồng thời đúng:

- Thay đổi đã được ghi nhận.
- Hiệu lực nghiệp vụ chưa bắt đầu.

Màn hình “hiện tại” cần nói rõ đang xem **điều khoản có hiệu lực hôm nay** hay **thay đổi mới nhất đã ghi nhận**. Nếu gom cả hai thành một nhãn “mới nhất”, nhân viên có thể chọn nhầm bản.

### 4.2. Nhập muộn một thay đổi có căn cứ

Một xác nhận được phê duyệt và áp dụng từ 01/07 nhưng nhập ngày 03/07. Đặc tả cần lưu ngày hiệu lực 01/07 và thời điểm nhập thực tế 03/07, kèm căn cứ.

Nhập muộn không tự cho phép sửa ngày ghi nhận về 01/07. Độ trễ cần được giải thích, không bị che đi.

Không từ khái niệm nhập muộn suy rằng mọi giấy tờ khách hàng nộp đều được hồi tố. Trước hết phải xác minh tính xác thực, phạm vi chấp thuận và quy tắc sản phẩm.

### 4.3. Sửa sai dữ liệu đã nhập

Giả sử nhân viên nhập nhầm ngày 01/07 trong khi văn bản đã chấp thuận ghi 01/06. Việc sửa phải:

1. Giữ được nhận định cũ và thời gian nó được dùng.
2. Lưu bản sửa với thời điểm sửa thực tế.
3. Dẫn đến văn bản và lý do xác minh.
4. Xác định những quyết định có thể chịu ảnh hưởng.
5. Không tự động coi quyết định cũ là gian lận hoặc bất hợp lệ.

Sửa sai dữ liệu khác với tạo một thỏa thuận mới cho quá khứ. Cả hai có thể làm trục hiệu lực nhìn giống nhau sau sửa, nhưng căn cứ, thẩm quyền và hệ quả không giống nhau.

### 4.4. Đề nghị hồi tố hoặc sửa đổi hồi tố đã được chấp thuận

Nếu yêu cầu mới đề nghị áp dụng từ ngày trước, cần một trạng thái chờ xác minh hoặc chờ quyết định. Không đưa nó vào tập điều khoản được dùng để tự động chi trả chỉ vì ngày đề nghị đã được nhập.

Khi được chấp thuận, phải lưu đúng phạm vi và thời điểm chấp thuận thực tế. Hiệu lực lùi về trước là **nội dung của quyết định**, không phải lý do để làm giả thời điểm ghi nhận.

Bài học không đặt ra ai có quyền cho hồi tố hoặc trường hợp nào được chấp nhận. Những điều đó phải lấy từ pháp luật, hợp đồng và cơ chế thẩm quyền đã được xác nhận cho sản phẩm.

### 4.5. Hủy thay đổi và thay đổi chưa có hiệu lực

Cần phân biệt:

- Rút một yêu cầu đang chờ.
- Hủy một thay đổi đã chấp thuận nhưng chưa đến ngày hiệu lực.
- Chấm dứt một thay đổi đã có hiệu lực từ một mốc mới.
- Xác nhận thay đổi trước đó không hợp lệ và mở quy trình xử lý hệ quả.
- Sửa lỗi nhập dữ liệu mà không sửa nội dung thỏa thuận.

Không dùng một thao tác “xóa dòng” để biểu diễn tất cả. Đặc tả trạng thái phải chỉ ra điều khoản nào được dùng sau hành động và lịch sử nào vẫn tồn tại.

## 5. Bản ghi thay đổi phải trả lời được điều gì?

Một mẫu thông tin nghiệp vụ, chưa phải thiết kế vật lý:

| Nhóm | Trường minh họa | Quy tắc cần đặc tả |
|---|---|---|
| Định danh | Mã thay đổi, mã phiên bản, mã yêu cầu nguồn | Phân biệt lần gửi lại với thay đổi mới |
| Phạm vi | Hợp đồng, kỳ, người, đối tượng, quyền lợi, điều khoản | Không áp thay đổi của một người cho cả nhóm |
| Nội dung | Giá trị trước, giá trị sau hoặc bộ điều khoản tham chiếu | Biết chính xác phần thay đổi và phần được giữ |
| Hiệu lực | Bắt đầu, kết thúc, độ chính xác, múi giờ hoặc lịch áp dụng | Không mặc định từ ngày ghi nhận |
| Ghi nhận | Mốc nguồn, mốc nhận, khoảng lịch sử hệ thống | Không cho ghi lùi tùy ý |
| Thẩm quyền | Người hoặc vai trò chấp thuận, mốc chấp thuận, trạng thái | Người nhập không tự là người có quyền duyệt |
| Bằng chứng | Xác nhận sửa đổi, phiên bản văn bản, vị trí điều khoản | Truy lại được bản đã dùng |
| Quan hệ sửa | Sửa cho thay đổi nào, thay thế phần nào, lý do | Không mất chuỗi sửa đổi |
| Ảnh hưởng | Quyền lợi, hồ sơ, quyết định, phí, hạn mức liên quan | Là danh sách cần đánh giá, chưa phải lệnh chi |
| Kiểm soát | Xung đột, kết quả xác minh, người xử lý | Chặn chọn bản tùy tiện khi dữ liệu mâu thuẫn |

Một mã phiên bản tăng dần không thay thế khoảng hiệu lực. Phiên bản được ghi sau có thể chỉ bổ sung thông tin cho quá khứ; nó không tự áp dụng cho mọi sự kiện.

### 5.1. Không chồng lấn chỉ trong đúng phạm vi so sánh

Ở cùng một mốc tri thức, cùng hợp đồng, người, quyền lợi và loại thuộc tính, hai giá trị mâu thuẫn không nên đồng thời được chọn cho cùng một sự kiện nếu chưa có quy tắc giải quyết.

Tuy nhiên:

- MED và HOSP có thể có hai mức khác nhau mà không xung đột.
- Hai người trong hợp đồng nhóm có thể có lịch sử khác nhau.
- Hai lớp quyền lợi có thể cùng tồn tại nếu hợp đồng cho phép.
- Hai bản ghi hiệu lực trùng nhau ở **hai khoảng ghi nhận khác nhau** có thể chính là lịch sử sửa sai cần giữ.

Vì vậy, quy tắc “cấm mọi khoảng ngày chồng nhau” quá rộng. Cần nêu khóa so sánh và trục thời gian được kiểm tra.

### 5.2. Khoảng trống không mặc nhiên có nghĩa là không được bảo hiểm

Nếu truy vấn không tìm được bản áp dụng, có thể:

- Thực sự không có quyền lợi tại mốc đó.
- Bản sao đồng bộ đang thiếu.
- Phạm vi ánh xạ người hoặc quyền lợi sai.
- Lịch sử bị nhập thiếu.
- Thay đổi đang chờ xác minh.

Kết quả nên ghi rõ “chưa đủ căn cứ chọn phiên bản” khi chưa phân biệt được các khả năng này. Không biến lỗi dữ liệu thành một quyết định từ chối bảo hiểm.

### 5.3. Cùng thời điểm nhưng khác thứ tự

Hai thay đổi có thể mang cùng dấu thời gian nếu hệ thống chỉ lưu đến giây, hoặc được xử lý trong cùng một giao dịch. Không dùng mã tăng dần hoặc thứ tự tập tin như một quy tắc ưu tiên bảo hiểm ngầm.

Cần có cơ chế xác định bản được chấp thuận, phạm vi thay thế và thứ tự nghiệp vụ. Nếu vẫn xung đột, chuyển xác minh. Độ chính xác kỹ thuật cao hơn giúp phân biệt thao tác nhưng không tự tạo thẩm quyền cho nội dung cuối cùng.

## 6. Ví dụ hoàn chỉnh: ngày hiệu lực được sửa sau khi đã chi trả

### 6.1. Hợp đồng và quy tắc giả định

Đơn vị tiền trong toàn bộ ca này là **triệu đồng**. Tất cả dữ kiện đều đã được xác minh theo giả định, trừ những nhánh được ghi rõ đang chờ xác minh.

Hợp đồng HD-T05 có năm bảo hiểm từ 01/01/2027 đến trước 01/01/2028:

- Minh là bên mua.
- Lan là người được bảo hiểm của quyền lợi MED.
- Lan là người nhận khoản hoàn trả MED theo quy tắc giả định.
- Thu được chỉ định cho quyền lợi tử vong riêng, không mặc nhiên nhận tiền MED.
- Chứng từ mới cho cùng sự kiện được cộng vào chi phí hợp lệ lũy kế; khấu trừ chỉ áp dụng một lần cho sự kiện.
- Mức trần năm của MED và SURG là một giới hạn dùng chung theo Lan và cùng kỳ.
- Nâng trần trong cùng kỳ **không xóa khoản đã sử dụng** và không tạo một quỹ kỳ mới.
- Không có đồng chi trả, không có điều kiện hoặc loại trừ khác làm thay đổi kết quả của ca chính.
- Việc sửa ngày hiệu lực trong ca được thẩm quyền giả định xác nhận là sửa sai dữ liệu theo văn bản đã chấp thuận; không phải suy luận của người nhập.

| Phiên bản | Khấu trừ MED cho một sự kiện | Trần MED cho một sự kiện | Trần MED + SURG trong cùng năm |
|---|---:|---:|---:|
| V1 | 2 | 30 | 100 |
| V2 | 1 | 40 | 150 |

Công thức của sản phẩm giả định:

```text
Tổng quyền lợi của một sự kiện
= min(
    max(tổng chi phí hợp lệ của sự kiện - khấu trừ một lần, 0),
    trần MED của sự kiện,
    phần hạn mức năm dành được cho toàn bộ sự kiện
  )

Khoản còn cần chi
= max(tổng quyền lợi được duyệt hiện tại - đã chi cho chính sự kiện, 0)
```

Công thức không thay thế bước xác minh phạm vi, người nhận, thẩm quyền hoặc thanh toán. Cần kiểm tra sổ hạn mức trước khi phê duyệt và ngay tại bước phân bổ theo cơ chế nhất quán đã chốt.

### 6.2. Dòng thời gian đầu vào

| Mốc | Dữ kiện |
|---|---|
| 01/01/2027 lúc 09:00 | Hệ thống ghi nhận V1 cho toàn bộ kỳ |
| 03/07/2027 lúc 09:15 | Ghi nhận xác nhận E1, trên dữ liệu lúc này V2 có hiệu lực từ 01/07 |
| 15/06/2027 | Sự kiện S-A của Lan xảy ra |
| 10/08/2027 lúc 10:00 | Lần xét Q1 dùng dữ liệu đã ghi nhận đến lúc này; chi phí hợp lệ 28 |
| Sau Q1 | Đã thanh toán cho Lan đúng số được duyệt ở Q1 |
| 20/08/2027 lúc 14:00 | Thẩm quyền xác nhận dữ liệu ngày hiệu lực E1 bị nhập sai: văn bản áp dụng từ 01/06, không phải 01/07; hệ thống ghi bản sửa tại 14:00 |
| 25/08/2027 | Chứng từ độc lập mới được xác minh thuộc cùng S-A, làm chi phí hợp lệ tăng thêm 10 |

Ở các bước của **ca chính**, các hồ sơ khác của Lan đã sử dụng 80 trong cùng giới hạn năm và con số này không đổi. Không có giữ chỗ khác. Khoản 80 **không gồm** khoản chi cho S-A.

Mốc ghi nhận trong bảng là giờ tại Việt Nam. Để bảng dễ đọc, các bảng sau chỉ ghi ngày hoặc giờ rút gọn; khi triển khai phải giữ độ chính xác đã thống nhất.

### 6.3. Lịch sử hai trục được giữ như thế nào?

Bảng dưới đây là **kết quả nhìn logic** sau lần sửa ngày 20/08, không phải lệnh cập nhật cơ sở dữ liệu:

| Mã dòng lịch sử | Khoảng hiệu lực nghiệp vụ | Khoảng được hệ thống ghi nhận là nhận định đang dùng | Phiên bản |
|---|---|---|---|
| R1 | [01/01/2027, 01/01/2028) | [01/01 09:00, 03/07 09:15) | V1 |
| R2 | [01/01/2027, 01/07/2027) | [03/07 09:15, 20/08 14:00) | V1 |
| R3 | [01/07/2027, 01/01/2028) | [03/07 09:15, 20/08 14:00) | V2 |
| R4 | [01/01/2027, 01/06/2027) | [20/08 14:00, chưa kết thúc) | V1 |
| R5 | [01/06/2027, 01/01/2028) | [20/08 14:00, chưa kết thúc) | V2 |

Các ký hiệu [a, b) nghĩa là lấy a nhưng không lấy b. “Chưa kết thúc” chỉ nói nhận định đang mở trên trục ghi nhận, không phải hợp đồng có hiệu lực vô thời hạn.

Đặc biệt:

- R2 và R4 không cùng là bản hiện hành tại một mốc ghi nhận; chúng lưu hai cách hệ thống từng mô tả V1.
- R3 không bị xóa khi sửa thành R5.
- Không đổi thời điểm ghi nhận R5 thành 01/06.
- Nếu trước đây chỉ lưu một dòng E1 và ghi đè ngày 01/07 thành 01/06, sẽ không dựng lại được Q1 chỉ bằng dữ liệu hiện hành.

### 6.4. Chọn bản cho ba câu hỏi

| Câu hỏi | Bộ mốc | Kết quả theo bảng |
|---|---|---|
| Q1 ngày 10/08 đã chọn gì cho S-A ngày 15/06? | Hiệu lực 15/06; tri thức tại 10/08 10:00 | R2, V1 |
| Sau sửa ngày 20/08, S-A được tái xét theo gì? | Hiệu lực vẫn 15/06; tri thức sau 20/08 14:00 | R5, V2 |
| Sau sửa, sự kiện ngày 15/05 có đổi sang V2 không? | Hiệu lực 15/05; tri thức sau sửa | R4, vẫn V1 |

Hai lần xét cùng ngày sự kiện có thể dùng hai ảnh chụp tri thức khác nhau. Đó là lý do cần giữ Q1, tạo Q2 và ghi quan hệ tái xét; không viết lại Q1 như thể nó đã sử dụng V2 từ đầu.

Nếu dữ liệu đúng đến hệ thống nhưng nhân viên chọn sai, đó là một loại lỗi khác với dữ liệu nhập muộn hoặc sửa ngày. Lịch sử giúp phân biệt nguyên nhân, nhưng không tự xác định trách nhiệm cá nhân.

### 6.5. Q1: tính theo dữ liệu được ghi nhận ngày 10/08

Ngày 15/06 nằm trước 01/07 trong nhận định lúc Q1, vì vậy Q1 chọn V1:

```text
Chi phí hợp lệ S-A:                          28
Sau khấu trừ V1:                   28 - 2 = 26
Trần MED của sự kiện:                        30
Phần hạn mức năm dành cho S-A:     100 - 80 = 20
Tổng được duyệt Q1:            min(26,30,20) = 20
Đã chi sau Q1:                                20
Tổng sử dụng năm lúc này:          80 + 20 = 100
```

Lưu Q1 cùng V1, mốc sự kiện, mốc dữ liệu dùng để xét, chi phí đã xác minh, sổ hạn mức và người nhận. Không chỉ lưu “đã trả 20” rồi xóa phép tính.

### 6.6. Q2: tái xét sau khi sửa ngày hiệu lực

Theo giả định, bản sửa được xác minh và quy trình đã cho phép mở tái xét S-A. Không phải cứ ghi nhận E1 là tự phát lệnh thanh toán.

V2 nay được xác định áp dụng cho S-A:

```text
Chi phí hợp lệ vẫn:                          28
Sau khấu trừ V2:                   28 - 1 = 27
Trần MED của sự kiện:                        40
Phần hạn mức năm dành cho toàn bộ S-A:
                                   150 - 80 = 70
Tổng quyền lợi S-A theo Q2:     min(27,40,70) = 27
Đã chi cho S-A theo Q1:                       20
Khoản chi thêm sau tái xét:          27 - 20 = 7
```

Trần năm tăng từ 100 lên 150 nhưng khoản 80 của hồ sơ khác và 20 đã chi S-A không biến mất. Sau khi khoản 7 thanh toán thành công, sử dụng năm là:

```text
80 + 20 + 7 = 107
Còn khả dụng: 150 - 107 = 43
```

Sai lầm cần tránh là trả thêm toàn bộ 27 hoặc cấp một quỹ mới 150. Một sai lầm khác là lấy số dư 50 sau Q1 làm trần tổng quyền lợi S-A rồi trừ Q1 lần nữa trong mọi tình huống. Khi tính **tổng lũy kế** cho S-A, phải tách sử dụng của hồ sơ khác khỏi phần đã chi cho chính S-A.

Nếu việc tính lại làm tổng quyền lợi nhỏ hơn đã chi, không xuất lệnh thanh toán âm hoặc tự thu hồi tiền. Ghi chênh lệch và chuyển quy trình xử lý phù hợp; bài này không đặt ra quy tắc thu hồi.

### 6.7. Q3: bổ sung chứng từ không tạo hiệu lực mới

Ngày 25/08 có thêm 10 chi phí hợp lệ cho **cùng sự kiện S-A**. Ca chính giả định khoản thêm 7 ở Q2 đã được thanh toán; không có thay đổi sổ khác:

```text
Chi phí lũy kế:                    28 + 10 = 38
Sau khấu trừ V2 một lần:           38 - 1 = 37
Trần MED:                                    40
Phần hạn mức cho toàn bộ S-A:       150 - 80 = 70
Tổng quyền lợi S-A theo Q3:     min(37,40,70) = 37
Đã chi cho S-A:                    20 + 7 = 27
Khoản chi thêm sau bổ sung:         37 - 27 = 10
Sử dụng năm sau khi trả thêm:      80 + 37 = 117
Còn khả dụng:                     150 - 117 = 33
```

Ngày 25/08 là ngày bổ sung dữ kiện, không thay ngày sự kiện 15/06. Khấu trừ cũng không bị áp lại cho mỗi đợt giấy tờ.

Nếu lần nộp ngày 25/08 chỉ là bản gửi lại của chứng từ đã tính trong 28, không cộng thêm 10. Phải kiểm tra nội dung chứng từ, số chứng từ, người, sự kiện và lịch sử sử dụng, không chỉ kiểm tên tệp.

### 6.8. Nhánh độc lập: hồ sơ B giữ chỗ trong cùng hạn mức

Nhánh này **thay thế điều kiện không có giữ chỗ của ca chính tại thời điểm Q2**; không cộng kết quả hai nhánh.

Giả sử ngoài 80 đã sử dụng và 20 đã chi S-A, hồ sơ độc lập B đang có phân bổ giữ chỗ 50 theo quy tắc đã được chấp thuận cho cùng giới hạn năm 150.

```text
Tổng trần năm V2:                            150
Hồ sơ khác đã sử dụng:                        80
B đang giữ chỗ:                               50
Phần dành cho tổng quyền lợi S-A: 150-80-50 = 20
Tổng S-A có thể duyệt ở thời điểm này:
                                min(27,40,20) = 20
Đã chi S-A:                                   20
Chi thêm hiện tại:                              0
```

Kết quả tính trước giới hạn của S-A là 27 không biến thành khoản được cấp ngay nếu cùng một phần hạn mức đang có phân bổ khác.

Nếu sau đó B được xác minh giải phóng 20 giữ chỗ, B còn giữ 30:

```text
Phần dành cho tổng S-A:           150-80-30 = 40
Tổng S-A duyệt sau xét lại:    min(27,40,40) = 27
Chi thêm so với 20 đã chi:             27-20 = 7
Khả dụng sau khi cấp/chi thêm:
                         150-80-30-27 = 13
```

Thứ tự giữ chỗ và căn cứ giải phóng là giả định của sản phẩm, không được tự suy từ thứ tự nhân viên mở màn hình. Kiểm tra và ghi phân bổ phải nhất quán để hai hồ sơ không cùng cấp một số dư. Chuyển từ giữ chỗ sang đã chi không được tính hai lần.

### 6.9. Dữ liệu phải đi cùng quyết định và thanh toán

Một hồ sơ có thể có chuỗi:

```text
S-A
  Q1: xét theo V1 / dữ liệu tại 10/08 / tổng duyệt 20
  Q2: tái xét theo V2 / dữ liệu sau sửa 20/08 / tổng duyệt 27
  Q3: bổ sung chứng từ / vẫn sự kiện 15/06 / tổng duyệt 37

Thanh toán thực tế:
  P1 = 20 theo Q1
  P2 = 7 theo Q2
  P3 = 10 theo Q3
Tổng đã chi = 37
```

Mỗi lệnh chi cần mã riêng để kiểm soát gửi lại. Nhận cùng thông báo sửa đổi hoặc cùng yêu cầu bổ sung hai lần không được tạo hai Q2 độc lập cùng trả 7 mà không phát hiện quan hệ.

Quyền nhận tiền cũng cần được kiểm chứng theo thời điểm hành động liên quan:

- Chọn điều khoản MED theo sự kiện và phiên bản được xác minh.
- Không trả MED cho Thu chỉ vì Thu có tên ở quyền lợi tử vong.
- Nếu Huy được Lan ủy quyền nhận thay từ 30/08 trong một nhánh khác, phải kiểm tra phạm vi và hiệu lực ủy quyền lúc chi.
- Không dùng việc sửa hiệu lực quyền lợi để tự hợp thức hóa một ủy quyền chưa tồn tại.

Trục thời gian của điều khoản, tư cách chủ thể, chứng từ và thanh toán liên quan nhau nhưng không phải một trường ngày dùng chung.

### 6.10. Sản phẩm bàn giao: bộ tiêu chí nghiệm thu hai trục thời gian

Bộ tiêu chí dưới đây sử dụng đúng HD-T05, S-A và các giả định đã nêu. Mỗi dòng là một ca kiểm thử có thể chạy riêng; dòng thuộc nhánh B không được cộng vào sổ của ca chính. Đầu ra không chỉ là số tiền mà còn gồm căn cứ phiên bản, dấu vết quyết định và trạng thái giao dịch.

| Mã | Cho trước | Khi | Thì: kết quả và bằng chứng phải có |
|---|---|---|---|
| TG-01 | E1 được ghi nhận 03/07 09:15, dữ liệu lúc đó xác định V2 từ 01/07 | Dựng lại Q1 tại 10/08 10:00 cho sự kiện 15/06 | Chọn R2/V1; lưu riêng hiệu lực, mốc tri thức và phiên bản dùng ở Q1, không sửa thời điểm ghi nhận E1 về 01/07 |
| TG-02 | Văn bản đã chấp thuận được xác minh ngày 20/08 14:00 là có hiệu lực từ 01/06 | Ghi bản sửa ngày hiệu lực E1 | Giữ lịch sử R2/R3 và Q1; mở R4/R5 từ mốc ghi nhận thực tế, không xóa dấu vết nhận định trước hoặc coi đây mặc nhiên là một thỏa thuận hồi tố mới |
| TG-03 | Đã có bản sửa và được phép tái xét; chi phí 28, hồ sơ khác dùng 80, không có giữ chỗ | Xét Q2 cho S-A ngày 15/06 | Chọn R5/V2; tổng quyền lợi 27, đối chiếu 20 đã trả để duyệt thêm 7; Q2 liên kết Q1 bằng lý do tái xét và căn cứ sửa |
| TG-04 | Dữ liệu sau sửa vẫn chọn V1 cho sự kiện trước 01/06 | Xét sự kiện 15/05 hoặc đúng biên đầu 01/06 | Sự kiện 15/05 chọn R4/V1, đúng 01/06 chọn R5/V2 theo khoảng nửa kín; ghi đủ độ chính xác và múi giờ, không chọn chỉ theo số phiên bản lớn nhất |
| TG-05 | Ca chính đã trả 20 rồi 7; chứng từ mới hợp lệ tăng chi phí S-A thêm 10 | Tính Q3 theo cùng sự kiện và quy tắc V2 | Tổng chi phí 38, tổng quyền lợi 37, chỉ trả thêm 10; sử dụng năm 117 và khả dụng 33, không tạo khấu trừ hoặc quỹ năm mới |
| TG-06 | Một chứng từ hoặc thông báo sửa E1 đã được xử lý | Nhận lại cùng thông báo hay bản chụp khác của cùng chứng từ | Đối chiếu định danh nguồn, nội dung và quan hệ S-A; lưu lần tiếp nhận nhưng không cộng lại chi phí hoặc tạo hai khoản chi thêm 7 từ cùng một căn cứ |
| TG-07 | Nhánh B độc lập: khác đã dùng 80, B giữ 50, S-A đã trả 20; trần V2 là 150 | Đánh giá lại S-A ở Q2 | Tổng S-A hiện được cấp tối đa 20, chưa chi thêm; giữ kết quả trước giới hạn 27 và lý do chưa cấp đủ, không tự bỏ phân bổ B hoặc áp kết quả ca chính |
| TG-08 | Trong riêng nhánh B, căn cứ hợp lệ giải phóng 20 làm B còn giữ 30 | Tái kiểm tra và phân bổ phần thêm cho S-A | Tổng S-A được cấp 27, thêm 7; sau phân bổ/chi khả dụng là 13. Kiểm tra và ghi nhận nhất quán để hồ sơ khác không cùng cấp phần số dư đó |
| TG-09 | Lan là người nhận MED, Minh là bên mua, Thu chỉ được chỉ định cho quyền lợi tử vong | Phê duyệt và thực hiện P2 hoặc P3 | Kiểm chứng đúng người nhận MED; không tự chuyển cho Minh/Thu. Nếu nhận thay, xác minh phạm vi và hiệu lực ủy quyền tại hành động thanh toán, không lùi hiệu lực ủy quyền theo E1 |
| TG-10 | P2 có mã lệnh cố định, giá trị 7 và đã được bên thanh toán xác nhận thành công | Thử gửi lại hoặc nhận lại thông báo kết quả cùng lệnh | Chỉ ghi một khoản thanh toán thành công 7; liên kết lần thử, đối soát trước khi đổi trạng thái, không cộng thêm một khoản đã chi và không tính giữ chỗ cùng đã chi hai lần |

Thiết kế này giữ ba lớp kiểm chứng khác nhau: lịch sử giải thích vì sao Q1 từng chọn V1; quyết định tái xét giải thích vì sao Q2 được tính theo V2; sổ phân bổ và thanh toán giải thích vì sao khoản thực trả chỉ là chênh lệch được duyệt. Khi chưa đủ bằng chứng sửa đổi hoặc chưa có quyền tái xét, phải giữ bước xác minh tương ứng, không dùng một bảng lịch sử đầy đủ để thay thế thẩm quyền nghiệp vụ.

## 7. Luồng xử lý thay đổi có ảnh hưởng quá khứ

```mermaid
flowchart TD
    A["Nhận thay đổi và mã nguồn"] --> B["Phân loại yêu cầu mới, nhập muộn hay sửa sai"]
    B --> C["Xác minh phạm vi và căn cứ chấp thuận"]
    C --> D{"Đủ căn cứ áp dụng?"}
    D -->|"Chưa"| E["Giữ trạng thái cần xác minh"]
    D -->|"Có"| F["Lưu hiệu lực và thời điểm ghi nhận riêng"]
    F --> G["Bảo toàn lịch sử nhận định trước"]
    G --> H["Xác định hồ sơ và quyết định bị ảnh hưởng"]
    H --> I["Chọn bản bằng ngày sự kiện và mốc tri thức"]
    I --> J["Tính lại tổng quyền lợi và phần chênh lệch"]
    J --> K["Kiểm tra sổ hạn mức và người nhận"]
    K --> L["Phê duyệt tái xét, phân bổ và thanh toán có kiểm soát"]
    L --> M["Đối soát và lưu chuỗi quyết định"]
```

Danh sách “bị ảnh hưởng” cần được khoanh theo điều khoản thay đổi. Không quét mọi hồ sơ rồi tự trả lại tiền; cũng không chỉ tìm hồ sơ đang mở mà bỏ qua hồ sơ đã đóng có thể cần tái xét.

### 7.1. Một thay đổi ảnh hưởng nhiều đầu ra

| Đầu ra | Câu hỏi đánh giá tác động |
|---|---|
| Quyền lợi | Những sự kiện nào thuộc khoảng hiệu lực được sửa? |
| Hồ sơ | Hồ sơ nào đã xét, đang chờ, đang bổ sung hoặc đã đóng? |
| Hạn mức | Có thay đổi trần, đơn vị, kỳ hoặc khóa dùng chung không? |
| Phí | Có phần phí phải điều chỉnh theo quy tắc đã được xác nhận không? |
| Thanh toán | Khoản nào đã chuyển thành công, đang thử lại hoặc chưa đối soát? |
| Thông báo | Ai cần nhận kết quả sửa đổi hoặc tái xét theo quy trình? |
| Báo cáo | Báo cáo cần phản ánh lại nghiệp vụ hay giữ ảnh chụp đã phát hành? |

Không tự tính phí, thu hồi hoặc gửi thông báo từ ví dụ này. Mục tiêu là không bỏ sót đầu ra trong đặc tả, đồng thời phân biệt **xác định tác động** với **thực hiện tác động**.

### 7.2. Tái chạy có kiểm soát

Một lần tái xét nên có:

- Mã lần xét mới và tham chiếu lần trước.
- Lý do: sửa dữ liệu, sửa điều khoản được chấp thuận hay bổ sung chứng cứ.
- Bộ mốc ngày sự kiện, dữ liệu và thời gian quyết định.
- Phiên bản điều khoản cùng nguồn chứng minh.
- Kết quả cũ, kết quả mới, khoản đã chi và phần còn phải xử lý.
- Cơ chế tránh trùng khi nhận lại cùng thay đổi.
- Bằng chứng người có thẩm quyền phê duyệt.
- Trạng thái thanh toán và đối soát thực tế.

“Đã tính lại” không đồng nghĩa “đã trả thêm”. “Đã tạo lệnh” cũng không đồng nghĩa “đã thanh toán thành công”.

## 8. Các điểm thiết kế cần chốt với chủ sở hữu nghiệp vụ

1. **Chọn mốc nào cho từng quyền lợi?** Ngày xảy ra sự kiện là trọng tâm để chọn phiên bản trong bài; sản phẩm thật còn phải làm rõ định nghĩa sự kiện, kỳ, thời gian điều trị, thông báo và điều kiện liên quan.
2. **Ai được xác nhận ngày hiệu lực?** Người nhập, người thẩm định và người phê duyệt có thể khác nhau.
3. **Khi nào thay đổi có thể dùng để xét?** Bản nháp, đề nghị và bản đã chấp thuận không được gộp.
4. **Tái xét tự động đến đâu?** Có thể tự khoanh hồ sơ nhưng cần chốt điều kiện phê duyệt và hành động tiếp theo.
5. **Tăng trần là tăng khả năng chi hay tạo quỹ mới?** Không suy từ việc có mã phiên bản mới.
6. **Nếu phải giải phóng hoặc phân bổ lại thì theo thứ tự nào?** Phải có quy tắc sản phẩm, không ưu tiên theo thao tác tùy tiện.
7. **Báo cáo nhìn quá khứ theo góc nào?** Ảnh chụp đã biết tại thời điểm cũ khác báo cáo được điều chỉnh theo dữ kiện mới.
8. **Giữ lịch sử bao lâu và ai được xem?** Chốt theo yêu cầu áp dụng; không tự đặt một thời hạn lưu chung cho mọi loại dữ liệu.
9. **Dữ kiện nào nhạy cảm?** Chỉ những người được phân quyền mới xem lịch sử chủ thể, chứng cứ và thông tin liên quan; lịch sử không phải lý do để mở toàn bộ dữ liệu cho mọi vai trò.

Bản chốt nên có ví dụ đầu vào/đầu ra cụ thể. Câu “lưu lịch sử đầy đủ” quá mơ hồ để kiểm thử.

## 9. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả nghiệp vụ | Cách sửa |
|---|---|---|
| Dùng một cột updated_at cho mọi thời gian | Không chọn được điều khoản theo sự kiện và không tái dựng quyết định cũ | Tách hiệu lực, ghi nhận, chấp thuận và mốc quyết định theo ý nghĩa |
| Sửa thời điểm ghi nhận về quá khứ để khớp hiệu lực | Che nhập muộn hoặc sửa sai, làm lịch sử tri thức không đúng | Giữ thời điểm ghi nhận thực tế; lưu hiệu lực và căn cứ riêng |
| Luôn chọn phiên bản có số lớn nhất | Áp bản mới cho sự kiện trước hiệu lực hoặc sai người | Lọc đúng phạm vi và cả hai trục thời gian |
| Ghi đè ngày hiệu lực cũ rồi mất lịch sử | Không giải thích được Q1 đã dựa vào gì | Bảo toàn nhận định cũ, liên kết bản sửa và thời điểm thay thế |
| Đưa yêu cầu chưa chấp thuận vào tập bản áp dụng | Cấp quyền lợi từ một đề nghị chưa có quyết định | Tách trạng thái, thẩm quyền và điều kiện được dùng để xét |
| Gộp ngày ghi nhận nguồn và ngày nhận bản sao | Báo cáo sai về dữ liệu mà hệ thống xử lý đã nhìn thấy | Lưu từng mốc có nhãn rõ và phiên bản nguồn |
| Dùng ngày bổ sung làm ngày sự kiện | Chọn sai phiên bản, áp khấu trừ lại hoặc mở hạn mức mới | Liên kết cùng sự kiện và tính lũy kế sau xác minh |
| Coi tăng hạn mức là xóa sổ sử dụng | Tái cấp khoản đã dùng, có thể vượt trần | Giữ khoản đã chi/giữ chỗ và xác định quy tắc chuyển tiếp |
| Tính đúng tổng mới nhưng trả lại toàn bộ | Trả trùng với phần đã chi ở lần trước | Đối chiếu tổng duyệt mới, đã chi thực tế và khoản còn xử lý |
| Dùng lịch sử điều khoản để suy người nhận hiện tại | Chuyển tiền cho sai chủ thể hoặc người không còn tư cách | Kiểm tra đúng vai trò, phạm vi và thời điểm của hành động nhận tiền |
| Mặc định không có bản truy vấn được là không được bảo hiểm | Biến thiếu dữ liệu thành từ chối | Phân loại khoảng trống, đồng bộ chậm và thiếu căn cứ trước quyết định |
| Chạy lại mọi hồ sơ ngay khi nhập bản sửa | Tạo nhiều quyết định/lệnh chi không kiểm soát | Khoanh tác động, áp quy trình tái xét và chống trùng |
| Dùng số dư từ hai màn hình độc lập để cấp hai hồ sơ | Hai hồ sơ cùng tiêu một phần hạn mức | Kiểm tra và ghi nhận phân bổ nhất quán theo cùng khóa |
| Gọi lịch sử kỹ thuật là bằng chứng pháp lý hoàn chỉnh | Bỏ sót văn bản, thẩm quyền và điều kiện hiệu lực | Giữ riêng nội dung, nguồn, chấp thuận và dấu vết xử lý |

Nếu đã có quyết định và thanh toán, sửa dữ liệu phải đi cùng đánh giá hệ quả. Không chỉ làm cho màn hình “đúng hôm nay” rồi bỏ mặc các lần quyết định trước.

## 10. Bài thực hành

Các bài là **những ca độc lập**, không cộng các sổ tiền giữa các bài. Tiền trong bài 2 tính bằng triệu đồng. Các thời điểm trong bài 1, 3, 4 là giờ tại Việt Nam theo giả định.

### Bài 1: Chọn bản với hai mốc

Ca độc lập cho cùng một người và quyền lợi, chỉ có năm dòng lịch sử dưới đây. Các mốc là năm 2027, giờ Việt Nam; khoảng lấy biên đầu và không lấy biên cuối. “Mở” nghĩa là chưa kết thúc trên trục ghi nhận, không phải hiệu lực nghiệp vụ vô hạn. Không có thay đổi khác hoặc điều kiện loại trừ làm đổi kết quả chọn phiên bản.

| Dòng | Khoảng hiệu lực nghiệp vụ | Khoảng ghi nhận | Phiên bản |
|---|---|---|---|
| R1 | [01/01/2027, 01/01/2028) | [01/01 09:00, 03/07 09:15) | V1 |
| R2 | [01/01/2027, 01/07/2027) | [03/07 09:15, 20/08 14:00) | V1 |
| R3 | [01/07/2027, 01/01/2028) | [03/07 09:15, 20/08 14:00) | V2 |
| R4 | [01/01/2027, 01/06/2027) | [20/08 14:00, mở) | V1 |
| R5 | [01/06/2027, 01/01/2028) | [20/08 14:00, mở) | V2 |

Q1 là lần quyết định tại 10/08 10:00; Q2 là lần tái xét sau 20/08 14:00. Giả định căn cứ sửa ngày hiệu lực đã được xác minh và cơ chế nghiệp vụ cho phép tái xét.

Điền bản áp dụng và lý do cho:

1. Sự kiện 15/06, dựng lại dữ liệu dùng để quyết định tại 10/08 10:00.
2. Cùng sự kiện 15/06, tái xét sau 20/08 14:00.
3. Sự kiện 15/05, tái xét sau 20/08 14:00.
4. Sự kiện đúng 01/06 lúc bắt đầu ngày, theo nhận định sau sửa.
5. Xem điều khoản cho ngày 20/07 theo tri thức tại 01/03. Đây là câu hỏi xem dữ liệu đã biết, không phải xác nhận trước rằng tương lai không có thay đổi.

Nêu vì sao câu 1 và 2 không mâu thuẫn, và vì sao không được thay bản lưu trong Q1 bằng bản của Q2.

### Bài 2: Sửa điều khoản và bổ sung cùng một hồ sơ

Ca độc lập HD-X, chỉ có quyền lợi MED và giới hạn năm dùng chung theo người:

- V1: khấu trừ 2 cho mỗi sự kiện; trần sự kiện 25; trần năm 80.
- V2: khấu trừ 1 cho mỗi sự kiện; trần sự kiện 35; trần năm 120.
- Hồ sơ A có sự kiện được xác minh thuộc V2 sau sửa dữ liệu, trước đó đã được duyệt theo V1.
- Chi phí hợp lệ lúc đầu là 24.
- Hồ sơ khác đã sử dụng 60, không gồm A; không có giữ chỗ khác.
- Lần tính V1 đã được thanh toán đúng.
- Sau khi sửa, quy trình đã cho phép tái xét theo V2.
- Sau khi khoản tái xét được trả, có chứng từ mới hợp lệ cho cùng sự kiện tăng chi phí thêm 10.
- Không có thay đổi khác trong sổ; tính lũy kế cùng sự kiện rồi trừ phần đã trả.

Tính: khoản trả ban đầu, tổng quyền lợi sau sửa, khoản trả thêm do sửa, tổng quyền lợi sau bổ sung, khoản trả thêm do bổ sung và tổng sử dụng năm sau cùng. Giải thích vì sao không áp khấu trừ ba lần.

### Bài 3: Sửa ngày nhưng chưa đủ thẩm quyền

Ngày 10/09 hệ thống nhận đề nghị đổi ngày hiệu lực tăng quyền lợi từ 01/09 thành 01/08. Hồ sơ có sự kiện ngày 20/08. Người nộp gửi ảnh chụp giấy đề nghị; chưa có xác nhận chấp thuận hoặc bằng chứng về quyền sửa. Hệ thống nguồn hiện vẫn lưu ngày hiệu lực 01/09.

Hãy ghi:

- Dữ kiện nào đã biết và mốc nào phải lưu nguyên thực tế?
- Có được chọn ngay quyền lợi tăng cho sự kiện 20/08 không?
- Cần xác minh gì trước khi tạo bản áp dụng?
- Nếu sau đó có chấp thuận hợp lệ, có được đổi thời điểm hệ thống ghi nhận ngày 10/09 thành 01/08 không?

### Bài 4: Ngày hiệu lực, bản sao đồng bộ và quyền nhận tiền

Ca độc lập:

- Hệ thống hợp đồng ghi nhận E2 lúc 09:00 ngày 15/10, hiệu lực cho sự kiện từ 01/10.
- Bản sao ở hệ thống quyền lợi chỉ nhận E2 lúc 09:10 ngày 15/10.
- Q-A được quyết định lúc 09:05 tại hệ thống quyền lợi, chỉ dùng bản sao, không tra nguồn trực tiếp.
- Sự kiện xảy ra ngày 05/10.
- Quyền lợi thuộc Lan; Minh là bên mua.
- Trong ca, ủy quyền hợp lệ cho Huy nhận thay chỉ bắt đầu từ 16/10; chưa có ủy quyền có hiệu lực trước đó.
- Q-B tái xét lúc 09:20 sau khi đã nhận E2; giả định cơ chế nghiệp vụ đã cho phép tái xét, chưa có thanh toán nào.

Mô tả hai ảnh chụp Q-A và Q-B. Không cần tính tiền. Chỉ ra ba việc không được suy ra: hệ thống quyền lợi đã thấy E2 lúc 09:05; Minh đương nhiên được nhận; Huy được nhận ngay ngày 15/10. Đề xuất những mốc và phiên bản phải ghi trong lần xét và lần thanh toán.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Mục | Kết quả | Lý do |
|---|---|---|
| 1 | R2, V1 | Mốc tri thức 10/08 còn mô tả V2 từ 01/07; sự kiện 15/06 nằm trong V1 |
| 2 | R5, V2 | Sau sửa, V2 được xác định từ 01/06 và bao phủ 15/06 |
| 3 | R4, V1 | 15/05 vẫn trước 01/06 |
| 4 | R5, V2 | Mô hình lấy biên đầu, không lấy biên cuối; 01/06 thuộc khoảng bắt đầu tại 01/06 |
| 5 | R1, V1 | Tại 01/03 hệ thống chưa ghi nhận E1; đây là ảnh chụp tri thức lúc đó cho ngày đang xem |

Hai kết quả đầu khác nhau vì khác mốc tri thức. Q1 phải giữ ảnh chụp cũ; Q2 là lần tái xét liên kết Q1 cùng căn cứ mới. Chạy lại hôm nay không được viết lại bằng chứng Q1.

**Bài 2**

```text
Theo V1:
  Sau khấu trừ = 24 - 2 = 22
  Phần năm cho A = 80 - 60 = 20
  Trả ban đầu = min(22,25,20) = 20

Tái xét V2, chưa có chứng từ mới:
  Sau khấu trừ = 24 - 1 = 23
  Phần năm cho toàn bộ A = 120 - 60 = 60
  Tổng quyền lợi mới = min(23,35,60) = 23
  Đã chi A = 20
  Chi thêm do sửa = 23 - 20 = 3

Sau bổ sung:
  Chi phí lũy kế = 24 + 10 = 34
  Sau khấu trừ một lần = 34 - 1 = 33
  Tổng quyền lợi = min(33,35,60) = 33
  Đã chi A = 20 + 3 = 23
  Chi thêm do bổ sung = 33 - 23 = 10

Sử dụng năm cuối = 60 + 33 = 93
Khả dụng cuối = 120 - 93 = 27
```

Đây vẫn là một sự kiện. Tái xét thay cách tính đang áp dụng; bổ sung thay chi phí lũy kế. Không tạo thêm sự kiện hoặc một lần khấu trừ cho mỗi thao tác. Phần trần dành cho **tổng A** phải tách khoản đã sử dụng của hồ sơ khác, còn đã chi A dùng khi tính chênh lệch.

**Bài 3**

Lưu thực tế nhận đề nghị ngày 10/09 và nội dung đề nghị hiệu lực 01/08, kèm người gửi, nguồn, trạng thái và hồ sơ liên quan. Hiện chưa có căn cứ dùng mức tăng cho 20/08 chỉ từ ảnh giấy đề nghị. Cần xác minh văn bản, chấp thuận, thẩm quyền, phạm vi quyền lợi, điều kiện hồi tố và tính xác thực theo quy trình sản phẩm.

Nếu được chấp thuận, lưu bản áp dụng và mốc chấp thuận/ghi nhận thực tế; không đổi lịch sử ghi nhận thành 01/08. Phân biệt ngày đề nghị, ngày chấp thuận, ngày hiệu lực và ngày nhập. Việc cần xác minh không tự cho phép kết luận hồ sơ bị từ chối toàn bộ.

**Bài 4**

Q-A phải lưu phiên bản bản sao thực sự có tại 09:05. Không thể ghi rằng Q-A đã dựa E2 chỉ vì nguồn có E2 từ 09:00. Q-B có thể dùng E2 sau khi bản sao nhận lúc 09:10, chọn hiệu lực cho sự kiện 05/10 và liên kết Q-A bằng lý do tái xét.

Mỗi lần xét cần ngày sự kiện, thời điểm quyết định, điểm chốt bản sao/phiên bản nguồn, thời gian nhận và điều khoản chọn. Tại thanh toán cần kiểm lại người có quyền, căn cứ nhận thay, phạm vi và hiệu lực ủy quyền theo thời điểm thanh toán. Minh không đương nhiên nhận thay Lan vì là bên mua. Huy chưa có ủy quyền hiệu lực ngày 15/10, nên không suy quyền nhận ngày đó. Việc E2 áp dụng từ 01/10 không làm ủy quyền Huy lùi về 01/10.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao ngày hiệu lực có thể trước thời điểm ghi nhận mà không được sửa thời điểm ghi nhận về quá khứ?
2. Một bảng lưu lịch sử cập nhật tự động đã đủ để chọn điều khoản bảo hiểm theo ngày sự kiện chưa?
3. Vì sao một hồ sơ có cùng ngày sự kiện nhưng Q1 và Q2 có thể chọn hai phiên bản khác nhau?
4. Khi bản sửa tăng hạn mức năm, có được xóa khoản đã chi trước đó để cấp lại từ đầu không?
5. Hồ sơ bổ sung làm thay đổi dữ kiện nào và không tự làm thay đổi những mốc nào?
6. Khi hai bản hiện hành cho cùng phạm vi có hiệu lực chồng lấn và nội dung mâu thuẫn, vì sao không nên tự chọn bản được nhập sau?
7. Hệ thống nguồn ghi nhận lúc 09:00 nhưng hệ thống chi trả nhận lúc 09:10; có thể ghi quyết định 09:05 là đã dùng dữ liệu mới không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Hiệu lực mô tả nội dung áp dụng trong nghiệp vụ, còn ghi nhận mô tả lịch sử dữ liệu của hệ thống. Có thể nhập muộn hoặc sửa sai có căn cứ, nhưng phải giữ thời điểm nhập/sửa thực tế cùng bằng chứng; không che độ trễ bằng cách ghi lùi.
2. Chưa đủ. Cần có hiệu lực nghiệp vụ, phạm vi hợp đồng/người/quyền lợi, căn cứ chấp thuận và điều kiện chọn. Tính năng lịch sử hệ thống không tự tạo các nội dung đó; tên cột ValidFrom cũng phải đọc theo công nghệ, không đoán.
3. Mốc hiệu lực giữ nguyên nhưng mốc tri thức của hai lần khác nhau. Nếu có bản sửa đã được xác minh và quy trình tái xét phù hợp, Q2 dùng căn cứ mới; Q1 vẫn phải giữ để giải thích quyết định đã xảy ra.
4. Không tự xóa. Cần giữ đã chi và giữ chỗ theo đúng kỳ/khóa, xác định tăng trần trong cùng kỳ hay quỹ mới theo điều khoản. Phiên bản mới không mặc nhiên làm mới sử dụng.
5. Bổ sung có thể thay tổng chứng cứ hoặc chi phí hợp lệ sau xác minh. Nó không tự đổi ngày sự kiện, khoảng hiệu lực hợp đồng, người được bảo hiểm, đơn vị khấu trừ hoặc kỳ hạn mức. Nếu chứng cứ thật sự làm thay đổi một dữ kiện như ngày sự kiện, phải xử lý như thay đổi dữ kiện có căn cứ, lưu lịch sử và đánh giá tác động.
6. Ngày nhập sau không chứng minh văn bản có thẩm quyền, thay thế đúng phạm vi hoặc được áp dụng ưu tiên. Cần xác minh quan hệ sửa đổi và quy tắc; nếu chưa đủ, giữ trạng thái cần làm rõ, không tạo một ưu tiên ngầm.
7. Không, theo giả định chỉ dùng bản sao thì chưa nhận được dữ liệu. Cần lưu mốc nguồn và mốc nhận riêng; chỉ khi có bằng chứng thực sự tra nguồn trực tiếp và dùng bản mới mới mô tả khác được. Không sửa lại lịch sử Q-A sau khi đồng bộ đến.

</details>

## 12. Checklist rà soát đặc tả thời gian

- [ ] Mỗi mốc có định nghĩa nghiệp vụ, nguồn tạo và chủ thể xác nhận.
- [ ] Đã tách yêu cầu, chấp thuận, hiệu lực, ghi nhận, sự kiện và quyết định.
- [ ] Đã nêu độ chính xác ngày/giờ, múi giờ hoặc lịch áp dụng và quy tắc tại biên.
- [ ] Đã xác định hệ thống nguồn có thẩm quyền và thời điểm nhận bản sao.
- [ ] Phạm vi thay đổi gồm đúng hợp đồng, kỳ, người, quyền lợi và điều khoản.
- [ ] Bản nháp hoặc yêu cầu chưa chấp thuận không bị coi là bản áp dụng.
- [ ] Lưu được nhận định cũ trước khi sửa và thời gian nó được dùng.
- [ ] Không cho sửa thời điểm ghi nhận chỉ để trùng với ngày hiệu lực.
- [ ] Truy vấn phục vụ lịch sử có cả mốc hiệu lực và mốc tri thức.
- [ ] Quy tắc khoảng trống/chồng lấn có khóa phạm vi và hành động xử lý rõ.
- [ ] Đã tách phiên bản điều khoản khỏi lịch sử chủ thể, ủy quyền và chứng từ.
- [ ] Tái xét tạo lần quyết định mới, liên kết kết quả trước và giữ căn cứ.
- [ ] Bổ sung/trùng được xác minh trước khi đổi dữ kiện và phát sinh khoản chi.
- [ ] Tính chênh lệch có đối chiếu đã chi thực tế và sổ hạn mức dùng chung.
- [ ] Không tự làm mới hạn mức, tự thu hồi hoặc tự chi thêm chỉ vì dữ liệu sửa.
- [ ] Thử lại thông báo, tái xét hoặc thanh toán không tạo khoản trùng.
- [ ] Người nhận được kiểm tra theo đúng quyền lợi và thời điểm hành động.
- [ ] Báo cáo phân biệt ảnh chụp đã phát hành với kết quả điều chỉnh theo dữ kiện mới.

## 13. Ghi nhớ

Ngày hiệu lực trả lời “nội dung này áp dụng từ khi nào”; thời điểm ghi nhận trả lời “hệ thống đã lưu nhận định này từ khi nào”. Cần cả hai để chọn điều khoản đúng cho sự kiện và giải thích một quyết định lịch sử.

Trong bảo hiểm, lịch sử không chỉ là bản sao của màn hình cũ. Nó phải nối được thay đổi đã chấp thuận với người, quyền lợi, sự kiện, quyết định, số tiền đã chi và hạn mức còn dùng. Khi dữ kiện thay đổi, tạo một chuỗi tái xét có căn cứ thay vì viết lại quá khứ.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu ngày 17/12/2026. Chúng hỗ trợ khái niệm sửa đổi hợp đồng và mô hình lưu thời gian; các quy tắc, phép tính, mã tài liệu và ngày trong ca học tập do bài tự giả định.

1. [NAIC — What You Need to Know About Adding an Endorsement or Rider to an Existing Insurance Policy](https://content.naic.org/article/what-you-need-know-about-adding-endorsement-or-rider-existing-insurance-policy). Đọc để nhận diện văn bản sửa đổi; bối cảnh Hoa Kỳ, không thay thế căn cứ pháp luật và hợp đồng áp dụng tại Việt Nam.
2. [MariaDB Documentation — Bitemporal Tables](https://mariadb.com/docs/server/reference/sql-structure/temporal-tables/bitemporal-tables). Ví dụ chính thức về sự kết hợp hai trục thời gian. Không bắt buộc chọn MariaDB hoặc sao chép một thiết kế vật lý.
3. [Microsoft Learn — Temporal tables](https://learn.microsoft.com/en-us/sql/relational-databases/tables/temporal/overview?view=sql-server-ver17). Đọc phần cơ chế ghi mốc hệ thống và truy vấn lịch sử để không nhầm với hiệu lực nghiệp vụ của hợp đồng.

