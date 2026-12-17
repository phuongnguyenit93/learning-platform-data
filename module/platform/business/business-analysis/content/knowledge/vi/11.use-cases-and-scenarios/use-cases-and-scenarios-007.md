# Mô tả tương tác giữa người dùng, hệ thống và bên ngoài

Một câu như “người dùng tra cứu đơn, hệ thống cập nhật kết quả từ đối tác” chưa nói ai khởi tạo, dữ liệu đến từ đâu, phản hồi xác nhận điều gì hoặc làm sao biết thông báo nào thuộc cùng một giao dịch. Những chỗ thiếu này dễ dẫn đến việc coi đã nhận là đã hoàn tất, đếm bản gửi lại như giao dịch mới hoặc để hai bên cùng nghĩ bên kia sẽ xử lý sai lệch.

Mô tả tương tác giúp BA thể hiện trách nhiệm và trao đổi qua ranh giới. Nó nối hành động của người dùng với hành vi hệ thống cùng nguồn bên ngoài, đồng thời giữ rõ mã, trạng thái, thời điểm và cách xử lý khi thông tin chưa đủ. Có thể dùng bảng, luồng chữ hoặc sơ đồ tuần tự; cách trình bày phải phục vụ cùng một ý nghĩa nghiệp vụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định người dùng, hệ thống trong phạm vi và các bên ngoài có trao đổi liên quan.
- Mô tả một thông điệp bằng bên gửi/nhận, điều kiện, dữ liệu, kết quả và mã liên kết.
- Phân biệt trao đổi chờ phản hồi với thông báo phát sinh độc lập hoặc đến sau.
- Tách đã tiếp nhận, đã xử lý và kết quả nghiệp vụ được xác nhận.
- Mô tả các nhánh gửi trùng, sai thứ tự, thiếu hoặc kết quả chưa rõ mà không tự tạo dữ kiện.

## 1. Đặt ranh giới và mục tiêu tương tác

Trước khi vẽ mũi tên, cần nêu rõ đối tượng đang được phân tích và mục tiêu người dùng. “Bên ngoài” nghĩa là ngoài ranh giới đã chọn, không nhất thiết ngoài công ty.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Người dùng/tác nhân | Ai cần hoàn thành việc gì? | Nhân viên vận hành muốn biết trạng thái vận đơn và các sai lệch cần xử lý. |
| Hệ thống trong phạm vi | Phần giải pháp chịu trách nhiệm gì? | Tiếp nhận sự kiện, đối soát và cung cấp trạng thái theo nguồn đã xác nhận. |
| Bên ngoài | Ai cung cấp đầu vào hoặc nhận đầu ra qua ranh giới? | Đơn vị vận chuyển gửi thông báo, cung cấp kết quả tra cứu. |
| Nguồn quyết định nghiệp vụ | Ai xác nhận ý nghĩa trạng thái hoặc cách giải quyết mâu thuẫn? | Chủ nghiệp vụ theo phân công, không mặc định người vận hành có mọi quyền. |
| Điểm kết thúc | Kết quả nào đủ để coi mục tiêu trong phạm vi đã đạt? | Hiển thị trạng thái có nguồn và phần chưa xác minh; chưa có nghĩa mọi hoạt động giao hàng đã hoàn tất. |

Một sơ đồ có “người dùng → hệ thống → đối tác” không tự quy định hệ thống phải gọi đối tác mỗi lần mở màn hình. Có thể dữ liệu đã được nhận trước, cần tra cứu bổ sung hoặc đang được xử lý nền. Chọn mô hình theo bằng chứng hoặc ghi rõ là phương án đề xuất.

Cũng không suy từ quan hệ nghiệp vụ thành tích hợp. Một quản lý xác nhận chính sách không nhất thiết gửi chính sách qua API. Cần phân biệt tương tác con người, trao đổi hệ thống và quyền quyết định.

## 2. Mô tả mỗi trao đổi bằng nội dung có nghĩa

Một thông điệp không chỉ có tên kỹ thuật. Nó mang ý nghĩa nghiệp vụ và có điều kiện sử dụng.

```text
Mã tương tác, kịch bản và phiên bản:
Bên gửi, bên nhận, mục đích:
Điều kiện/sự kiện khởi tạo:
Dữ liệu và ý nghĩa, đơn vị, trạng thái liên quan:
Mã đối tượng, mã yêu cầu hoặc mã sự kiện để liên kết:
Thời điểm xảy ra, gửi, nhận hoặc xử lý nếu có:
Kết quả/phản hồi và ý nghĩa của nó:
Điều gì được phép thay đổi, điều gì phải giữ:
Ngoại lệ, nguồn xác minh và người xử lý:
Bằng chứng/đặc tả liên quan, câu hỏi còn mở:
```

Không phải mọi thông điệp cần mọi trường. Cần đủ để các bên thực hiện cùng một hành vi và đối chiếu khi có sai lệch.

### Các mã có thể nhận diện những đối tượng khác nhau

| Loại mã | Câu hỏi trả lời | Điểm cần tránh |
|---|---|---|
| Mã đối tượng nghiệp vụ | Đang nói về đơn hàng, phiếu hoặc vận đơn nào? | Dùng mã đối tượng làm mã duy nhất cho mọi yêu cầu trên đối tượng đó. |
| Mã yêu cầu nghiệp vụ | Đây là cùng một yêu cầu hay một yêu cầu độc lập? | Tạo yêu cầu mới chỉ vì gửi lại thông điệp. |
| Mã sự kiện | Hoạt động/sự kiện nào đã được nguồn ghi nhận? | Đếm mỗi lần nhận lại cùng sự kiện thành một hoạt động mới. |
| Mã lần gửi/lần nhận | Bản truyền nào đã đi qua kênh? | Dùng số lần truyền thay số giao dịch nghiệp vụ. |
| Mã tra cứu hoặc liên kết kỹ thuật | Ghép yêu cầu, phản hồi, nhật ký và lỗi nào với nhau? | Mặc định nó thay được mọi mã nghiệp vụ. |

Phạm vi duy nhất của mã cần được xác nhận. Trong bài đối soát giao hàng, dùng **mã vận đơn và mã sự kiện**. Không tự bỏ một thành phần hoặc áp nguyên cách đó cho một luồng khác chưa có cùng mô hình định danh.

### Dữ liệu cùng tên chưa chắc cùng nghĩa

“Thời điểm cập nhật” có thể là lúc sự kiện xảy ra, lúc nhận thông báo hoặc lúc màn hình được làm mới. “Thành công” có thể là truyền nhận thành công hoặc xử lý nghiệp vụ thành công. Phải ghi định nghĩa cùng nguồn, không chỉ ánh xạ tên trường.

Thông tin nhạy cảm chỉ được trao đổi trong phạm vi mục đích cùng quyền phù hợp. Mô tả dữ liệu cần có không có nghĩa được đưa mọi trường của hồ sơ thật vào nhật ký, ảnh chụp hoặc tài liệu chia sẻ rộng.

## 3. Phân biệt chờ phản hồi với thông báo độc lập

### Trao đổi có phản hồi trong cùng lượt

Người dùng yêu cầu xem trạng thái, hệ thống trả dữ liệu hoặc kết quả chưa thể cung cấp. Nếu hệ thống gọi nguồn ngoài trong lượt đó, cần nói rõ phản hồi nào được chờ và điều gì xảy ra khi chưa có phản hồi.

Điều này không tự quyết thời gian chờ tối đa hoặc cơ chế gửi lại. Các mức cùng trách nhiệm cần được phân tích theo nhu cầu và khả năng của các bên.

### Thông báo phát sinh theo sự kiện

Đối tác có thể gửi sự kiện khi hoạt động xảy ra, độc lập với việc người dùng đang mở màn hình. Thông báo có thể đến muộn, gửi lại hoặc không đến trong kỳ đang xét. Nhận một phản hồi xác nhận đã tiếp nhận thông báo chưa chứng minh mọi xử lý phía sau đã hoàn tất.

### Tra cứu và đối soát

Hệ thống hoặc người vận hành có thể yêu cầu nguồn tham chiếu để đối chiếu các sự kiện. Tra cứu có thể giúp xác định điều kênh thông báo chưa có, nhưng cần biết nguồn, phạm vi và ý nghĩa kết quả.

| Tình trạng | Cần nói rõ | Không được tự suy ra |
|---|---|---|
| Đã nhận thông điệp. | Bên nhận xác nhận điều gì, dữ liệu đã được lưu/xử lý đến đâu? | Kết quả nghiệp vụ đã hoàn tất. |
| Chưa nhận phản hồi. | Có thể tra cứu bằng mã nào, ai xử lý trạng thái chưa rõ? | Phía bên kia chưa thực hiện và được phép tạo mới tùy ý. |
| Có bản gửi lại. | Nó là cùng yêu cầu/sự kiện hay một đối tượng mới? | Mọi dòng nhận đều là giao dịch mới. |
| Có dữ liệu cũ đến sau. | Thời điểm xảy ra và quy tắc cập nhật trạng thái là gì? | Bản nhận cuối luôn là trạng thái đúng cuối cùng. |
| Một sự kiện chưa xuất hiện. | Có nguồn xác nhận sự kiện tồn tại/kỳ vọng không? | Được tự tạo sự kiện cho đủ chuỗi. |

Một mô tả tương tác đầy đủ cần cả những điều này, không chỉ đường đi thành công.

## 4. Dùng sơ đồ tuần tự cùng bảng trách nhiệm

Sơ đồ tuần tự giúp nhìn thứ tự các trao đổi trong một kịch bản. Người tham gia được đặt theo cột; các thông điệp đi từ trên xuống. Có thể dùng các khối điều kiện để thể hiện nhánh, nhưng không nên nhét mọi tình huống vào một sơ đồ quá dài.

Trong bài, sơ đồ dùng cú pháp Mermaid để minh họa. Cần đọc theo nhãn cùng ghi chú; kiểu nét không thay việc định nghĩa ý nghĩa phản hồi hoặc cam kết truyền nhận.

### Ví dụ đề xuất: thông báo và người dùng tra cứu là hai mạch

Giả định mô hình minh họa:

- Hệ thống A tiếp nhận sự kiện của đơn vị vận chuyển và cung cấp màn hình trạng thái cho người dùng.
- Đơn vị vận chuyển còn có nguồn tra cứu sự kiện theo vận đơn.
- Cách chủ động đối soát trong sơ đồ là một phương án cần xác nhận khi áp dụng thật, không phải toàn bộ hợp đồng API của mô-đun.

```mermaid
sequenceDiagram
    participant N as Người vận hành
    participant A as Hệ thống A
    participant D as Đơn vị vận chuyển
    D->>A: Thông báo sự kiện: mã vận đơn, mã sự kiện, nội dung, thời điểm
    A-->>D: Kết quả tiếp nhận theo giao tiếp được xác nhận
    Note over A,D: Ý nghĩa tiếp nhận và hoàn tất xử lý phải được phân biệt
    N->>A: Yêu cầu xem trạng thái vận đơn
    A-->>N: Trạng thái đã biết, nguồn và phần còn cần xác minh
    Note over N,A: Mở màn hình không tạo ra sự kiện giao hàng mới
    A->>D: Tra cứu sự kiện theo vận đơn khi có điều kiện đối soát
    D-->>A: Danh sách sự kiện trong phạm vi nguồn xác nhận
    A->>A: Đối chiếu theo mã vận đơn và mã sự kiện
    A-->>N: Kết quả đã đối chiếu hoặc sai lệch còn mở
```

Các thông điệp xảy ra theo thứ tự cụ thể của ví dụ, chưa khẳng định lúc nào hệ thống thật cũng xử lý như vậy. Nếu thông báo và yêu cầu xem có thể đến đồng thời, nhóm hệ thống cần phân tích trạng thái cùng tính nhất quán; không suy thuật toán chỉ từ bố cục sơ đồ.

### Bổ sung điều sơ đồ không nói hết

| Trao đổi | Bên chịu trách nhiệm theo mô hình đề xuất | Phần cần làm rõ |
|---|---|---|
| Thông báo sự kiện. | Đối tác cung cấp mã, nội dung, thời điểm theo giao tiếp; A tiếp nhận và giữ dấu vết phù hợp. | Phạm vi mã, nội dung bắt buộc, gửi lại, quyền và ý nghĩa phản hồi. |
| Người dùng xem trạng thái. | A cung cấp kết quả trong quyền, không diễn đạt dữ liệu chưa rõ như đã xác nhận. | Độ mới, nguồn, trạng thái đang đối soát và cách thể hiện sai lệch. |
| Tra cứu nguồn. | Bên được giao thực hiện đối soát gửi yêu cầu; nguồn ngoài cung cấp kết quả trong khả năng đã xác nhận. | Quyền truy cập, phạm vi, giới hạn, khi không có kết quả hoặc lỗi. |
| Xử lý mâu thuẫn. | Vai trò được giao xác minh và quyết định trong phạm vi. | Không tự cấp quyền sửa trạng thái cho mọi người có thể mở màn hình. |

Một mũi tên không giao đầy đủ trách nhiệm vận hành. Cần tên vai trò, nguồn xác nhận và đầu mối xử lý sai lệch phù hợp tổ chức.

## 5. Mô tả tương tác duyệt phiếu mà không đổi chính sách

Đây là bối cảnh độc lập với giao hàng. Dữ liệu giả lập, số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự đổi 0 thành số dương hoặc làm tròn phần lẻ. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc; đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công duyệt không tự chấp thuận khoản chi.

| Tương tác | Điều kiện và nội dung | Kết quả/trách nhiệm cần giữ |
|---|---|---|
| Người đề nghị → giải pháp. | Gửi phiếu, số tiền và thông tin chứng từ trong phạm vi. | Giải pháp kiểm tra tiền trước; không giả định người dùng luôn nhập đúng. |
| Giải pháp → người đề nghị. | Tiền không nguyên dương. | Báo không hợp lệ, chưa chọn cấp, không tự sửa để cho qua. |
| Giải pháp → người đề nghị. | Tiền hợp lệ, thiếu chứng từ. | Trả bổ sung trước chọn cấp, chưa tạo phân công. |
| Giải pháp → cấp duyệt. | Phiếu đủ điều kiện. | Dưới 20 triệu đến trưởng bộ phận; từ 20 triệu đến giám đốc. |
| Giải pháp → người đề nghị. | Phân công đã được xác nhận theo cách xử lý. | Cho biết kết quả phân công, không gọi là đã chấp thuận chi. |
| Nguồn hành vi xem xét → dữ liệu theo dõi. | Người được phân bắt đầu xem xét theo sự kiện đúng nghĩa. | Ghi mốc cùng mã phiếu, phân biệt với mở danh sách hoặc có quyết định. |

Tên “nguồn hành vi xem xét” để mở việc xác định công cụ và sự kiện thật; không tự khẳng định cấp duyệt có một API hoặc nút bắt đầu nếu chưa khảo sát.

Trong bài có thể dùng:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu; sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc quyết định còn gồm xử lý; chuẩn bị/bổ sung nằm ngoài hàng đợi và cần nguồn riêng nếu muốn đo toàn hành trình.

Những định nghĩa này giúp tìm thông điệp hoặc nguồn còn thiếu. Nếu chỉ có “đã gửi công việc” và “đã quyết định”, chưa đủ tính đúng thời gian chờ đã chọn. Không thêm một đường trả “bắt đầu xem xét” vào sơ đồ rồi coi nguồn thật tự tồn tại; phải kiểm tra khả năng ghi nhận.

## 6. Gửi lại và kết quả chưa rõ trong luồng tiền

Một ví dụ độc lập: đơn hàng 900.000 đồng có hai yêu cầu hoàn 300.000 đồng và 200.000 đồng; yêu cầu thứ hai gửi trùng. Khi đặc tả tương tác, cần giữ mã đơn hàng, mã yêu cầu nghiệp vụ, các lần gửi và nguồn kết quả.

Nếu hai yêu cầu độc lập đã thành công một lần và bản gửi lại không tạo thêm khoản hoàn, tổng đúng là **500.000 đồng**, phần giá trị đơn hàng chưa hoàn **400.000 đồng**. Có ba lần gửi không có nghĩa có ba khoản hoàn độc lập.

Một mô tả “bên gọi không nhận phản hồi nên tạo yêu cầu mới” có thể làm sai ý nghĩa giao dịch. Cần làm rõ nguồn tra cứu, giữ hay tạo mã nào, xử lý đồng thời, cùng mã khác nội dung và ai xác minh khi kết quả mâu thuẫn. Không khử trùng chỉ theo số tiền vì hai yêu cầu độc lập có thể cùng giá trị.

Mô tả tương tác cần nêu hành vi phải bảo vệ mà chưa ép ngay cơ chế kỹ thuật. Nhóm hệ thống tiếp tục phân tích cách thực hiện; người có thẩm quyền nghiệp vụ xác nhận ý nghĩa kết quả và cách xử lý ngoại lệ thuộc phạm vi mình.

## 7. Rà mô tả bằng một trường hợp từ đầu đến cuối

Với một mã giao dịch cụ thể, lần theo:

1. Ai tạo yêu cầu hoặc sự kiện, dựa trên điều kiện nào?
2. Bên nhận biết nó thuộc đối tượng và hành động nào bằng mã gì?
3. Phản hồi đầu tiên xác nhận mức xử lý nào?
4. Kết quả nghiệp vụ được xác nhận từ đâu, lúc nào và theo quyền nào?
5. Nếu bản gửi lại, đến muộn hoặc thiếu, trạng thái cùng dữ liệu được bảo vệ thế nào?
6. Người dùng biết gì ở mỗi thời điểm, có thể thực hiện hành động gì?
7. Nguồn nào giúp đối soát và ai tiếp nhận phần chưa rõ?

So sánh bảng, use case, sơ đồ tuần tự, trạng thái và ví dụ dữ liệu. Cùng một nhãn phải cùng nghĩa hoặc được phân biệt rõ theo bối cảnh. Điểm bàn giao không nên để hai bên đều chờ bên kia xử lý.

Đầu ra nên giữ mã, phiên bản, nguồn, giả định và câu hỏi mở. Rà sơ đồ chỉ kiểm tra cách hiểu cùng dự kiến; kiểm tra giải pháp cần môi trường, bản, dữ liệu và kết quả thực tế. Sau dùng còn cần đo tác động, tải và các yếu tố ảnh hưởng, không coi sơ đồ đúng là bằng chứng giá trị đã đạt.

## 8. Bài thực hành: người dùng mở màn hình không tạo sự kiện giao hàng

### Đề bài và dữ liệu giả lập

Hệ thống A hiển thị trạng thái vận đơn W01 cho người vận hành. Đơn vị vận chuyển gửi thông báo độc lập với thao tác xem. Có API tra cứu sự kiện; nguồn tra cứu được xác nhận đầy đủ trong phạm vi bài tại 12:06. Mọi mốc cùng ngày D1, cùng múi giờ.

Nguồn tra cứu:

| Mã vận đơn | Mã sự kiện | Nội dung | Thời điểm xảy ra |
|---|---|---|---|
| W01 | E01 | Đã nhận hàng | 10:00 |
| W01 | E02 | Đang vận chuyển | 11:00 |
| W01 | E03 | Đã giao | 12:00 |

Trong phạm vi tình huống này, chủ nghiệp vụ đã xác nhận E03 là trạng thái cuối theo nguồn, không có sự kiện hoàn trả/đảo trạng thái khác. Bài không dùng giả định “mọi ngành luôn lấy thời điểm lớn nhất” để quyết định trạng thái.

Nhật ký kênh thông báo:

| Lần nhận | Mã vận đơn | Mã sự kiện | Thời điểm nhận |
|---|---|---|---|
| N01 | W01 | E03 | 12:01 |
| N02 | W01 | E02 | 12:02 |
| N03 | W01 | E03 | 12:03 |

Hai bản E03 có cùng nội dung trong dữ liệu bài. Tại 12:05 chưa có thông báo nào khác; không có nguồn sự kiện khác đã nạp vào A. Bộ đếm trên màn hình phải thể hiện số sự kiện nghiệp vụ khác nhau A đã biết, không phải số lần nhận.

Các tương tác bổ sung:

- 12:04, người dùng U1 yêu cầu xem W01; A trả “đang vận chuyển, 3 sự kiện”. Chưa có bằng chứng cơ chế bên trong tạo hai giá trị này.
- 12:06, A gửi yêu cầu tra cứu Q01 cho W01. Q01 là mã liên kết yêu cầu/ phản hồi tra cứu, không thay cho cặp mã nhận diện sự kiện.
- Đối tác trả danh sách ba sự kiện đã nêu, gắn đúng Q01 và W01; kết quả được ghi nhận làm nguồn đối soát trong phạm vi bài.
- Một thành viên ghi: “U1 mở màn hình nên tạo N03. A phản hồi nhanh nghĩa là giao hàng thành công. N01 và N03 là hai lần giao độc lập. E01 chắc không xảy ra vì chưa nhận thông báo. Sau tra cứu số đếm vẫn 3 nên báo cáo trước đó không sai.”

Thực hiện:

1. Lập bảng bên gửi, bên nhận, mục đích, dữ liệu/mã và ý nghĩa kết quả cho thông báo, yêu cầu xem và tra cứu Q01.
2. Chỉ ra các mạch độc lập và phần nào cần phản hồi, không gán thao tác người dùng thành nguyên nhân sự kiện khi không có căn cứ.
3. Đối soát trước và sau Q01: số lần nhận, số sự kiện khác nhau đã biết qua thông báo, bản trùng, sai thứ tự và thông báo thiếu so với nguồn.
4. Đánh giá trạng thái cùng bộ đếm A trả 12:04 trong phạm vi đã cho; tách phát hiện với giả thuyết nguyên nhân.
5. Sửa từng câu của thành viên và giải thích vì sao giá trị số bằng nhau ở hai thời điểm chưa chứng minh cách tính trước đó đúng.
6. Viết câu hỏi mở cho trường hợp tra cứu không có kết quả hoặc hai bản cùng cặp mã khác nội dung; nêu nguồn/người cần phối hợp, không tự chọn bản đến sau luôn thắng.
7. Vẽ sơ đồ tuần tự rút gọn hoặc mô tả chữ, nêu dữ liệu phải giữ để người khác đối chiếu lại.

Hãy tự phân tích trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Mục đích và mã**

Thông báo từ đối tác đến A mang sự kiện, cặp mã W01/E01–E03 và thời điểm xảy ra; A ghi thêm lần nhận cùng thời điểm nhận. Yêu cầu xem từ U1 đến A nhận diện vận đơn cần xem và quyền/phạm vi liên quan; phản hồi là thông tin A cung cấp, không tạo sự kiện giao hàng mới.

Tra cứu Q01 từ A đến đối tác dùng W01 cùng mã liên kết Q01. Phản hồi gắn Q01 để ghép đúng lượt, chứa các cặp mã sự kiện cùng nội dung/thời điểm để đối soát. Q01 không biến E03 thành một sự kiện mới và không thay W01/E03 trong nhận diện trùng.

**2. Đối soát trước và sau tra cứu**

Trước Q01 có ba lần nhận, chỉ hai sự kiện khác nhau đã biết qua thông báo: `(W01,E03)` và `(W01,E02)`. N01/N03 là hai bản gửi của cùng E03. E02 xảy ra trước E03 nhưng nhận sau, nên thứ tự nhận khác thứ tự xảy ra.

Nguồn Q01 xác nhận E01 tồn tại nhưng thiếu ở kênh thông báo đến thời điểm chốt 12:05. Nó không chứng minh mọi kênh của đối tác đều thất lạc hoặc nguyên nhân cụ thể của thiếu. Sau khi đối soát danh sách được xác nhận, tập sự kiện đã biết trong phạm vi có ba phần tử E01, E02, E03; cần giữ nguồn cho E01 là tra cứu, không giả vờ đã có một thông báo N04.

**3. Trạng thái và bộ đếm**

Ở 12:04, A đã nhận E03, trong khi vẫn trả đang vận chuyển. Kết quả cần xem lại vì trái trạng thái cuối đã được chủ nghiệp vụ xác nhận cho tình huống. Chưa đủ dữ kiện để khẳng định mã nguồn dùng thứ tự nhận, bộ nhớ đệm hay một cơ chế nào khác; cần kiểm tra nguồn màn hình và nhật ký xử lý.

Bộ đếm 3 lúc đó sai so với định nghĩa số sự kiện khác nhau A đã biết: mới có hai. Sau Q01, số đúng có thể là 3 nhờ E01 từ nguồn tra cứu, nhưng đó là tập dữ liệu khác. Số bằng nhau không chứng minh cách tính hoặc căn cứ trước đó đúng.

**4. Sửa các suy luận**

U1 xem lúc 12:04 không tạo N03 đã đến 12:03; hơn nữa dữ kiện nói thông báo độc lập với thao tác xem. Phản hồi nhanh chỉ nói về một trao đổi, chưa chứng minh kết quả giao hàng. N01/N03 cùng W01/E03 là một sự kiện được nhận lại, không hai lần giao độc lập.

Chưa nhận thông báo E01 không chứng minh E01 không xảy ra; nguồn tra cứu cho bằng chứng nó tồn tại. Không dùng việc bộ đếm sau tra cứu trùng giá trị trước để bỏ phát hiện đếm sai. Cần báo đúng dữ liệu, thời điểm, nguồn và định nghĩa.

**5. Câu hỏi cho ngoại lệ còn mở**

Nếu tra cứu không có kết quả, cần biết đó là chưa có dữ liệu, không có vận đơn, không có quyền hay lỗi giao tiếp; A hiển thị điều gì, giữ trạng thái nào và ai xác minh tiếp. Không tự coi không có phản hồi là giao chưa thành công hoặc xóa hết sự kiện đã biết.

Nếu cùng cặp mã khác nội dung, cần hỏi đối tác và chủ nghiệp vụ về ý nghĩa sửa sự kiện, nguồn có quyền xác nhận, cách lưu lịch sử, quyền cập nhật trạng thái cùng trách nhiệm giải quyết. Nhóm hệ thống làm rõ cơ chế phát hiện/liên kết, chủ dữ liệu kiểm tra nguồn; không tự cho bản đến sau quyền thay mọi dữ kiện.

Các câu hỏi cần người phụ trách cùng mốc trước quyết định tương ứng. Chưa có câu trả lời thì giữ giới hạn, không bịa một chính sách để sơ đồ có nhánh kết thúc.

**6. Mô tả tuần tự rút gọn**

Có thể viết: đối tác thông báo E03 → A tiếp nhận; đối tác thông báo E02 → A tiếp nhận; đối tác gửi lại E03 → A nhận diện cùng sự kiện; U1 xem W01 → A cung cấp kết quả cùng nguồn/giới hạn; A tra cứu Q01 → đối tác trả tập sự kiện W01 → A đối chiếu E01 thiếu ở thông báo, giữ mã và thời điểm → cung cấp kết quả đã đối chiếu hoặc việc còn mở theo trách nhiệm được xác nhận.

Đây là kết quả đúng mong muốn cho việc nhận diện/đối soát, không khẳng định A hiện đã thực thi đúng mọi bước. Giữ bản thông điệp và lần nhận cần thiết trong quyền phù hợp, nguồn tra cứu Q01, cách biến đổi, kết quả hiển thị và phiên bản quy tắc để kiểm tra lại. Mô tả tương tác đạt mục đích khi người đọc biết ai trao đổi gì, điều gì đã được xác nhận và phần nào còn cần xử lý, thay vì chỉ thấy các mũi tên mang nhãn thành công.