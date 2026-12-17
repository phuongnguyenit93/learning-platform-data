# Thực hành đối soát API giao hàng khi sự kiện đến sai thứ tự

*Tình huống giả lập — mã thực hành: api-giao-hang. Hãy làm phần đề bài và chuẩn bị bằng chứng trước khi xem phần tự đối chiếu.*

Một bản tin “Đã giao” có thể tới trước sự kiện “Đang vận chuyển”. Nếu hệ thống gửi thông báo ngay khi nhận bản tin đó, người dùng có thể được thông báo khi lịch sử còn khuyết. Nếu lấy bản tin nhận cuối để cập nhật trạng thái, sự kiện cũ tới sau lại có thể làm kiện hàng quay về trạng thái trước đó.

Bài thực hành yêu cầu nối ba việc: **giữ lịch sử đúng, xác định tính đầy đủ của chuỗi theo từng vận đơn và chỉ tạo một thông báo đã giao khi đủ điều kiện**. Kết quả không chỉ là sơ đồ đẹp hoặc API trả phản hồi thành công; cần truy vết được từ bản tin nguồn tới dữ liệu, quyết định và bằng chứng thông báo.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Dùng mã vận đơn + mã sự kiện để đối soát truyền lặp.
- Dùng số thứ tự riêng của vận đơn để phát hiện khoảng trống và sự kiện cũ tới sau.
- Phân biệt trạng thái mới nhất đã quan sát với việc chuỗi đã đầy đủ.
- Dựng sơ đồ tuần tự giữa nguồn vận chuyển, hệ thống bán hàng và dịch vụ thông báo.
- Lập bảng đối soát tại một mốc chốt, rồi cập nhật khi nhận sự kiện gửi bù.
- Chứng minh mỗi vận đơn chỉ có một thông báo nghiệp vụ dù một sự kiện được phát lại.
- Ghi bằng chứng về phát hiện trùng, yêu cầu gửi bù, kết quả xử lý và giới hạn còn lại.

Các dữ kiện dưới đây là nguồn của bài tập. Những phương án kỹ thuật ở phần hướng dẫn chỉ minh họa cách đáp ứng, không khẳng định hệ thống thật đã có cơ chế đó.

## 2. Đề bài và dữ liệu

### 2.1. Quy tắc được xác nhận trong tình huống

1. **Đơn vị vận chuyển là nguồn chuẩn về trạng thái kiện hàng.**
2. **Mỗi vận đơn có dãy số thứ tự riêng, bắt đầu từ 1.**
3. **Một sự kiện gửi lại giữ nguyên mã sự kiện.**
4. Hệ thống nhận phải **giữ lịch sử** và **phát hiện số thứ tự bị khuyết**.
5. Sự kiện cũ đến muộn **không được làm lùi trạng thái**.
6. Chỉ phát thông báo “Đã giao” khi **đủ chuỗi sự kiện**.
7. **Mỗi vận đơn chỉ được thông báo đã giao một lần.**

Đối soát theo **mã vận đơn + mã sự kiện**. Số thứ tự là căn cứ kiểm tra chuỗi trong từng vận đơn, không thay vai trò nhận diện của cặp mã.

### 2.2. Lịch sử tiếp nhận ban đầu

| Lúc nhận | Vận đơn | Mã sự kiện | Thứ tự tại nguồn | Trạng thái |
|---|---|---|---:|---|
| 09h00 | VD-10 | E01 | 1 | Đã nhận hàng |
| 09h03 | VD-10 | E03 | 3 | Đã giao |
| 09h04 | VD-10 | E03 | 3 | Đã giao |
| 09h05 | VD-10 | E02 | 2 | Đang vận chuyển |
| 09h06 | VD-11 | E11 | 1 | Đã nhận hàng |
| 09h07 | VD-11 | E13 | 3 | Đã giao |

“Lúc nhận” là thời điểm hệ thống nhận quan sát bản tin. Bảng không cho thời điểm sự kiện thực sự xảy ra hoặc thời điểm nguồn bắt đầu gửi. Không dùng nó để tính độ trễ từ lúc phát sinh nghiệp vụ.

Mã E01/E02/E03 và E11/E13 giúp nhận diện sự kiện. Thứ tự nghiệp vụ trong bài được cung cấp ở cột **Thứ tự tại nguồn**, không suy từ việc tên mã có các chữ số.

### 2.3. Nhiệm vụ

1. Dựng sơ đồ tuần tự giữa:
   - Đơn vị vận chuyển.
   - Hệ thống bán hàng.
   - Dịch vụ thông báo.
2. Lập bảng đối soát tại **09h08**.
3. Nêu cách xử lý khi truy vấn lại nguồn xác nhận:
   - VD-11 có **E12**.
   - Thứ tự tại nguồn là **2**.
   - Trạng thái là **Đang vận chuyển**.
4. Xử lý tiếp với dữ kiện:
   - E12 được gửi bù lúc **09h10**.
   - E13 được phát lại lúc **09h11**.
5. Chứng minh dữ liệu và số thông báo sau xử lý, kèm lịch sử và các quyết định có căn cứ.

Bài không cho thời điểm chính xác của yêu cầu truy vấn/gửi bù. Trong bằng chứng thực hành, phải ghi thời điểm đã thực hiện; không dùng một mốc tự chọn rồi trình bày như dữ kiện nguồn.

### 2.4. Ranh giới của bài

Phạm vi từ tiếp nhận sự kiện tới đối soát và phát thông báo nghiệp vụ “Đã giao”. Chưa có dữ liệu để xác nhận người nhận cuối đã đọc tin, kênh SMS/email cụ thể hoặc kết quả giao tin qua một nhà cung cấp bên ngoài.

Không tự thêm SLA, tần suất truy vấn lại, số lần thử, thời hạn lưu lịch sử, chính sách hiệu chỉnh sự kiện hay quyền thao tác của một chức danh. Nếu phương án triển khai cần những nội dung đó, ghi thành câu hỏi cần xác nhận.

Các ca hoàn tiền, phê duyệt chi phí, CRM và nhà cung cấp là các tình huống độc lập trong chương trình. Bài này sử dụng dữ liệu giao hàng, không áp ngưỡng tiền hoặc quy tắc của các ca khác vào xử lý vận đơn.

## 3. Bằng chứng cần chuẩn bị trước khi xem lời giải

### 3.1. Bảng ánh xạ dữ liệu nguồn và dữ liệu nhận

Mỗi sự kiện nghiệp vụ duy nhất cần một dòng; các lần truyền có thể được ghi ở nhật ký riêng.

| Vận đơn nguồn | Sự kiện nguồn | Thứ tự nguồn | Trạng thái nguồn | Vận đơn nhận | Sự kiện nhận | Thứ tự nhận lưu | Trạng thái nhận lưu | Kết quả đối chiếu |
|---|---|---:|---|---|---|---:|---|---|
| Điền theo dữ liệu | | | | | | | | |

Không chỉ so số lượng. Cần biết có ghép đúng vận đơn, đúng sự kiện, giữ đúng thứ tự và trạng thái hay không.

### 3.2. Bảng đối soát tại mốc chốt

| Mốc chốt | Vận đơn | Số lần nhận | Sự kiện duy nhất | Tập thứ tự đã có | Khoảng trống | Trạng thái theo thứ tự nguồn | Đủ chuỗi tới đã giao? | Thông báo nghiệp vụ đã phát |
|---|---|---:|---:|---|---|---|---|---:|
| 09h08 | VD-10 | | | | | | | |
| 09h08 | VD-11 | | | | | | | |
| 09h11 | VD-10 | | | | | | | |
| 09h11 | VD-11 | | | | | | | |

Cột trạng thái và cột đầy đủ chuỗi không được gộp. Có thể đã quan sát sự kiện “Đã giao” mà vẫn chưa đủ điều kiện phát thông báo.

### 3.3. Nhật ký phát hiện và xử lý

| Mốc/quan sát | Vận đơn, sự kiện | Phát hiện | Quyết định/hành động | Bằng chứng/kết quả |
|---|---|---|---|---|
| Điền từ lần nhận | | | | |

Nhật ký cần thể hiện:

- Những lần phát hiện trùng.
- Số thứ tự khuyết và khi khoảng trống được lấp.
- Thời điểm thực tế yêu cầu truy vấn/gửi bù.
- Kết quả nguồn trả lời.
- Lần nhận bù và kết quả sau xử lý.
- Nhận diện thông báo, số thông báo nghiệp vụ và bằng chứng phía dịch vụ thông báo.
- Phần nào mới được API tiếp nhận, phần nào đã hoàn tất xử lý.

### 3.4. Truy vết quy tắc tới ca nghiệm thu

Tạo mã tự chọn cho các quy tắc ở mục 2.1, rồi nối từng mã tới:

- Bước trong sơ đồ tuần tự.
- Cột/bản ghi làm bằng chứng.
- Tình huống kiểm chứng.
- Kết quả đạt/chưa đạt và điểm cần sửa.

Không ghi “đạt” chỉ vì đã có một đường nối. Bằng chứng phải cho người khác kiểm tra lại được.

## 4. Cách phân tích trước khi tính số liệu

### 4.1. Ba loại đối tượng cần đếm riêng

| Đối tượng | Ý nghĩa | Định danh trong bài |
|---|---|---|
| Lần nhận | Một lần hệ thống tiếp nhận bản tin | Dòng lịch sử nhận, mốc nhận và nhận diện kỹ thuật nếu có |
| Sự kiện nghiệp vụ | Sự kiện nguồn được nhận diện trong vận đơn | Mã vận đơn + mã sự kiện |
| Thông báo đã giao | Một thông báo nghiệp vụ cho một vận đơn khi đủ điều kiện | Vận đơn và loại thông báo “Đã giao” |

Gửi lại cùng sự kiện tạo thêm lần nhận, không tự tạo sự kiện mới. Một sự kiện duy nhất cũng không mặc nhiên tương ứng một thông báo, vì còn điều kiện chuỗi và giới hạn một lần theo vận đơn.

### 4.2. Hai khóa có nhiệm vụ khác nhau

- **Mã vận đơn + mã sự kiện:** xác định bản tin đang nói cùng sự kiện nào.
- **Mã vận đơn + số thứ tự tại nguồn:** xác định vị trí của sự kiện trong chuỗi.

Chỉ dùng mã sự kiện sẽ không thể hiện đầy đủ phạm vi vận đơn. Chỉ đếm số dòng sẽ không phát hiện một sự kiện lặp đang che một vị trí bị khuyết.

Trong dữ liệu bài, một vị trí có một sự kiện nhất quán. Nếu cùng vị trí có mã khác hoặc cùng cặp mã có nội dung khác, đó là ca xung đột bổ sung cần xác minh với nguồn, không tự gộp hay ghi đè.

### 4.3. Theo dõi số lớn nhất và đoạn liên tục từ 1

Với mỗi vận đơn, lấy tập số thứ tự của **các sự kiện duy nhất đã được kiểm tra hợp lệ trong phạm vi**.

Có hai giá trị cần phân biệt:

- **h:** số thứ tự lớn nhất đã quan sát.
- **c:** điểm cuối của đoạn liên tục từ 1 mà không khuyết vị trí nào.

Nếu tập là {1, 3}, h = 3 nhưng c = 1; số 2 còn thiếu. Nếu tập là {1, 2, 3}, h = c = 3.

Khoảng trống tới h có thể diễn đạt:

**Các số cần có từ 1 đến h − các số đã có.**

Không chỉ kiểm tra số dòng bằng h. Ba lần nhận có thể chỉ chứa hai sự kiện duy nhất. Cũng không mặc định sự kiện đầu tiên nhận được là điểm đầu chuỗi, vì đề xác nhận chuỗi bắt đầu từ 1.

### 4.4. Trạng thái nguồn mới nhất khác tính đầy đủ của chuỗi

Một cách biểu diễn phù hợp với bài:

- Giữ lịch sử mọi sự kiện duy nhất theo số thứ tự nguồn.
- Tách lịch sử các lần nhận, kể cả lần trùng.
- Trạng thái nguồn mới nhất đã quan sát được lấy theo số thứ tự nguồn lớn nhất đã xác minh, không theo lần nhận cuối.
- Tính đầy đủ và quyền phát thông báo là thông tin riêng.

Vì vậy, có thể biểu diễn “Đã quan sát trạng thái Đã giao; chuỗi còn khuyết”. Không nên gọi toàn bộ xử lý đã hoàn tất hoặc phát thông báo chỉ từ nhãn “Đã giao”.

Cách bố trí thông tin trên màn hình là lựa chọn thiết kế. Một hệ thống có thể trình bày trạng thái đã đủ chuỗi ở một vùng riêng; nếu vậy phải đặt nhãn rõ. Trong mọi cách biểu diễn, không được để một sự kiện cũ đến sau làm thay kết quả mới hơn bằng trạng thái cũ, hoặc để thiếu chuỗi bị che.

### 4.5. Điều kiện thông báo

Gọi d là số thứ tự của sự kiện “Đã giao” đang xét trong tình huống. Chỉ đủ điều kiện khi:

1. Có sự kiện “Đã giao” từ nguồn chuẩn.
2. Mọi vị trí từ **1 đến d** đã được nhận, kiểm tra và đối chiếu nhất quán.
3. Chưa có thông báo nghiệp vụ “Đã giao” cho vận đơn đó.
4. Không có xung đột chưa được giải quyết làm mất căn cứ của chuỗi.

Trong tập dữ liệu đã cho, “Đã giao” ở số 3. Bài không yêu cầu suy ra toàn bộ sự kiện có thể phát sinh sau mốc giao hàng hoặc đặt chính sách cho chuỗi hiệu chỉnh tương lai.

Điều kiện 4 là kiểm soát thiết kế bổ sung cho ca có dữ liệu xung đột, không phải một lỗi được quan sát trong đề. Với dữ liệu đề, các lần gửi lại giữ nguyên mã, thứ tự và trạng thái.

### 4.6. Không đợi bản “Đã giao” tới lần nữa mới xét đủ chuỗi

Khi một sự kiện cũ lấp vị trí thiếu, phải đánh giá lại chuỗi đã nhận. Nếu lúc đó đã có sự kiện “Đã giao”, chuỗi có thể vừa trở nên đầy đủ.

Không thiết kế việc xét thông báo chỉ chạy khi bản tin hiện tại mang trạng thái “Đã giao”. Cách đó có thể bỏ lỡ thời điểm đủ điều kiện khi bản tin lấp lỗ mang trạng thái “Đang vận chuyển”.

Đây là điểm nối quan trọng giữa giữ lịch sử và quyết định phát thông báo.

## 5. Phân rã dữ liệu và trách nhiệm

### 5.1. Bốn nhóm dữ liệu phân tích

| Nhóm | Nội dung cần giữ | Câu hỏi trả lời |
|---|---|---|
| Lịch sử tiếp nhận | Vận đơn, sự kiện, mốc nhận, nội dung/đối chiếu và phân loại lần nhận | Đã nhận những lần nào, đâu là lần trùng? |
| Lịch sử sự kiện duy nhất | Cặp mã, số thứ tự và trạng thái nguồn | Chuỗi nghiệp vụ hiện có gì? |
| Kết quả theo vận đơn | h, c, khoảng trống, trạng thái quan sát mới nhất và điều kiện thông báo | Còn thiếu gì và được phép làm gì? |
| Sổ thông báo | Nhận diện thông báo, vận đơn, loại, tình trạng và bằng chứng kết quả | Đã có thông báo nghiệp vụ chưa? |

Bốn nhóm là phân biệt khái niệm, không bắt buộc bốn bảng cơ sở dữ liệu. Nhóm kỹ thuật chọn cấu trúc phù hợp nhưng phải cung cấp được bằng chứng tương đương.

### 5.2. Trách nhiệm ba bên

| Bên | Trách nhiệm theo đề và cách phân tích |
|---|---|
| Đơn vị vận chuyển | Nguồn chuẩn trạng thái, số thứ tự trong vận đơn và nhận diện sự kiện; xác nhận dữ kiện khi truy vấn lại |
| Hệ thống bán hàng | Ghi lần nhận/lịch sử sự kiện, phát hiện trùng và khuyết, không làm lùi trạng thái, kiểm tra điều kiện thông báo và quản lý tác vụ gửi |
| Dịch vụ thông báo | Thực hiện yêu cầu thông báo theo hợp đồng, cung cấp bằng chứng và phối hợp bảo đảm không phát thông báo nghiệp vụ lặp |

Dịch vụ thông báo không được tự quyết định lịch sử vận chuyển đã đủ chỉ từ một nhãn trạng thái. Hệ thống bán hàng không được tự bịa sự kiện còn thiếu để cho chuỗi kín.

Cách xác thực nguồn, quyền yêu cầu gửi bù và cơ chế chống lặp phía thông báo cần được xác nhận nếu triển khai thật. Không gán quyền đó cho một chức danh chỉ vì họ đang phân tích bài.

### 5.3. Hợp đồng gửi bù cần giữ ý nghĩa sự kiện

Với sự kiện nguồn đã xác nhận, yêu cầu gửi bù cần nhận diện vận đơn và vị trí/mã còn thiếu. Sự kiện gửi bù giữ mã của sự kiện đó; không tạo một sự kiện mới chỉ để làm tăng số bản ghi.

Phải phân biệt:

- Đã phát hiện thiếu.
- Đã yêu cầu nguồn xác minh/cung cấp lại.
- Nguồn xác nhận có dữ kiện.
- Hệ thống nhận đã thực sự tiếp nhận sự kiện bù.
- Chuỗi đã được đánh giá lại và kết quả đã cập nhật.

Một phản hồi truy vấn “có E12” chưa tự biến thành lần nhận sự kiện E12 trong lịch sử của bài. Nếu triển khai có cơ chế nhập dữ kiện từ kết quả truy vấn, cơ chế đó phải được xác nhận và ghi bằng chứng riêng. Bài này dùng lần gửi bù 09h10 làm mốc E12 được tiếp nhận để hoàn tất chuỗi.

## 6. Đảm bảo một thông báo nghiệp vụ cho mỗi vận đơn

### 6.1. Cờ trong bộ nhớ chưa đủ

Một cách đơn giản nhưng thiếu căn cứ là:

> Nếu chưa báo thì gửi; sau đó đặt đã báo.

Hai tác vụ có thể cùng thấy chưa báo rồi cùng gửi. Hoặc dịch vụ đã phát thông báo nhưng phản hồi bị mất, hệ thống gửi lại và phát thêm lần nữa.

AWS Builders' Library mô tả việc thử lại cần nhận diện cùng ý định và tránh tạo thêm tác động khi kết quả trước chưa rõ. Đây là lý do bài yêu cầu kiểm chứng tại ranh giới dịch vụ thông báo, không chỉ đếm số lần chương trình đi qua một nhánh if. [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

### 6.2. Phương án thiết kế để thảo luận

Một phương án đáp ứng yêu cầu của bài gồm:

1. Khi đủ điều kiện, tạo một **ý định thông báo bền vững** cho vận đơn và loại “Đã giao”.
2. Kiểm soát để không tạo hai ý định cho cùng vận đơn/loại này, kể cả xử lý đồng thời.
3. Liên kết việc đánh giá chuỗi và tạo ý định sao cho không mất tác vụ cần phát sau khi cập nhật dữ liệu.
4. Khi gửi lại cùng ý định, giữ cùng nhận diện thông báo.
5. Dịch vụ thông báo nhận biết nhận diện đó và không phát nghiệp vụ lần thứ hai.
6. Lưu bằng chứng kết quả thực tế, đồng thời phân biệt đang chờ, chưa xác minh và đã hoàn tất.

Đây là thiết kế gợi ý, không khẳng định hệ thống đã có hàng đợi, outbox hoặc ràng buộc dữ liệu cụ thể. Có thể chọn cơ chế khác nếu kiểm chứng được không bỏ sót và không phát lặp trong phạm vi yêu cầu.

Nhận diện thông báo có thể gắn với **mã vận đơn + loại thông báo** trong phạm vi bài, vì quy tắc là một lần trên mỗi vận đơn. Không dùng mã bản tin tới gần nhất làm một ý định thông báo mới mỗi khi nhận lại.

### 6.3. Bên nhận thông báo phải cùng thực hiện hợp đồng

Nếu dịch vụ thông báo không hỗ trợ nhận diện ý định, hoặc không có cách tra kết quả khi mất phản hồi, chưa đủ căn cứ khẳng định mọi lần thử lại đều không tạo thêm thông báo.

Đó là khoảng trống thiết kế cần xử lý, không phải lý do được phép báo lặp. Cần chọn cơ chế và bằng chứng tương ứng trước khi kết luận giải pháp đáp ứng yêu cầu một lần.

Một lần gửi kỹ thuật khác với một thông báo nghiệp vụ. Có thể thử lại truyền cùng ý định mà số thông báo nghiệp vụ không tăng, nếu hợp đồng thực thi được điều đó.

### 6.4. “Đã tiếp nhận” không phải “đã phát thông báo”

Nếu API thông báo chỉ xác nhận nhận để xử lý sau, bằng chứng đó chưa chứng minh thông báo nghiệp vụ đã được phát. HTTP 202 biểu thị yêu cầu được chấp nhận để xử lý nhưng chưa hoàn tất; mã phản hồi phải được hiểu theo đúng phạm vi. [RFC 9110 — 202 Accepted](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3)

Trong bài, phần tự đối chiếu cung cấp số thông báo nghiệp vụ cần đạt. Khi người học xây mô phỏng/kiểm thử, phải có bản ghi phía dịch vụ chứng minh số đó; không lấy riêng ACK tiếp nhận để thay bằng chứng.

“Đã phát” trong phạm vi bài cũng chưa có nghĩa người nhận cuối đã đọc, hoặc nhà cung cấp SMS/email đã xác nhận giao tin. Không có dữ kiện về những kênh đó.

## 7. Mã giả xử lý để đối chiếu thiết kế

Mã giả sau mô tả ý định, không phải một thuật toán đã thực thi hoặc cam kết giao dịch cụ thể.

```text
Khi nhận một bản tin:
    Ghi bằng chứng lần nhận theo cặp mã và thời điểm nhận.

    Kiểm tra nguồn, định danh, số thứ tự và nội dung theo hợp đồng.
    Nếu có xung đột:
        Giữ bằng chứng và chuyển xác minh; không tự ghi đè.
    Nếu là sự kiện mới hợp lệ:
        Bổ sung vào lịch sử sự kiện duy nhất của đúng vận đơn.
    Nếu lặp cùng sự kiện/nội dung:
        Ghi phân loại trùng; không thêm sự kiện nghiệp vụ mới.

    Với tập sự kiện hợp lệ của vận đơn:
        Xác định số lớn nhất h và đoạn liên tục từ 1 tới c.
        Liệt kê các vị trí khuyết.
        Giữ trạng thái theo thứ tự nguồn; không lấy lần nhận cuối.

        Nếu đã có sự kiện Đã giao và đủ chuỗi tới sự kiện đó:
            Bảo đảm có đúng một ý định thông báo Đã giao.
        Nếu chưa đủ chuỗi:
            Chưa tạo quyền phát thông báo từ chuỗi còn khuyết.

    Theo dõi ý định đã có và kết quả phía thông báo.
    Nếu cần thử lại:
        Tiếp tục cùng ý định theo hợp đồng, không tạo ý định mới.
```

Không return ngay với mọi bản tin trùng rồi bỏ qua một tác vụ trước đó còn dang dở. Phần “không thêm sự kiện” và phần “đảm bảo tác vụ hợp lệ được hoàn tất” là hai trách nhiệm khác nhau.

Mã giả phải được hiện thực với kiểm soát phù hợp cho đồng thời, mất phản hồi và lỗi từng bước. Chỉ viết “bảo đảm đúng một” trong tài liệu chưa chứng minh điều đó đã xảy ra.

## 8. Tự đối chiếu: xử lý sáu lần nhận ban đầu

*Chỉ xem phần này sau khi đã tự lập sơ đồ và bảng đối soát.*

### 8.1. Diễn biến theo từng lần nhận

Bảng dưới dùng cách biểu diễn trạng thái theo sự kiện nguồn có số thứ tự lớn nhất đã quan sát, với tính đầy đủ ở cột riêng. “Thông báo” là số thông báo nghiệp vụ đã phát, không phải số ACK kỹ thuật.

| Lúc nhận | Bản tin | Tập thứ tự duy nhất của vận đơn sau xử lý | h | c | Khoảng trống tới h | Kết quả |
|---|---|---|---:|---:|---|---|
| 09h00 | VD-10/E01, số 1, Đã nhận hàng | {1} | 1 | 1 | Không | Giữ lịch sử; chưa có sự kiện Đã giao |
| 09h03 | VD-10/E03, số 3, Đã giao | {1, 3} | 3 | 1 | {2} | Đã quan sát Đã giao nhưng chưa đủ chuỗi; chưa thông báo |
| 09h04 | VD-10/E03 lặp | {1, 3} | 3 | 1 | {2} | Ghi một lần nhận trùng; không thêm sự kiện, không thông báo |
| 09h05 | VD-10/E02, số 2, Đang vận chuyển | {1, 2, 3} | 3 | 3 | Không | Lấp số 2; trạng thái vẫn Đã giao; đủ điều kiện thông báo một lần |
| 09h06 | VD-11/E11, số 1, Đã nhận hàng | {1} | 1 | 1 | Không | Giữ lịch sử riêng VD-11; chưa thông báo |
| 09h07 | VD-11/E13, số 3, Đã giao | {1, 3} | 3 | 1 | {2} | Chuỗi VD-11 khuyết số 2; chưa thông báo |

Số thứ tự xử lý độc lập theo vận đơn. VD-10 có số 2 không thể dùng để lấp số 2 cho VD-11.

09h03 là lúc hệ thống có thể phát hiện khoảng trống VD-10, không phải dữ kiện cho biết đã gửi yêu cầu bù ngay lúc đó. Tương tự, VD-11 phát hiện khuyết tại 09h07 nhưng đề không chỉ định thời điểm thực tế truy vấn lại nguồn.

### 8.2. Vì sao 09h05 vẫn là Đã giao?

E02 là sự kiện số 2, đến sau E03 số 3. Cần:

- Thêm E02 vào lịch sử duy nhất.
- Lấp khoảng trống số 2.
- Giữ kết quả trạng thái theo E03 số 3.
- Đánh giá lại chuỗi và thấy đã đủ 1, 2, 3.
- Tạo/hoàn tất đúng một thông báo nghiệp vụ cho VD-10.

Nếu thay trạng thái thành “Đang vận chuyển” chỉ vì E02 là bản nhận cuối lúc đó, giải pháp vi phạm yêu cầu không làm lùi trạng thái.

Nếu bỏ E02 vì “đã có số 3”, giải pháp giữ được nhãn trạng thái nhưng không giữ đủ lịch sử và không lấp được chuỗi. Đó cũng là kết quả sai.

### 8.3. Bảng đối soát tại 09h08

| Vận đơn | Lần nhận | Sự kiện duy nhất | Sự kiện/thứ tự | h | c | Khoảng trống | Trạng thái nguồn mới nhất đã quan sát | Đủ chuỗi tới Đã giao | Thông báo |
|---|---:|---:|---|---:|---:|---|---|---|---:|
| VD-10 | 4 | 3 | E01/1, E02/2, E03/3 | 3 | 3 | Không | Đã giao | Có | 1 |
| VD-11 | 2 | 2 | E11/1, E13/3 | 3 | 1 | Số 2 | Đã giao, chuỗi còn khuyết | Chưa | 0 |
| Tổng | **6** | **5** | | | | Một khoảng trống thuộc VD-11 | | | **1** |

Kết quả cần giữ đúng:

- **Sáu lần nhận, năm sự kiện duy nhất.**
- E03 ở VD-10 xuất hiện hai lần truyền nhưng một lần nghiệp vụ.
- VD-10 đủ ba vị trí, kết quả Đã giao và một thông báo.
- VD-11 đã có E13/3 nhưng còn thiếu 2, nên chưa được thông báo.

Một bảng có “Đã giao” cho VD-11 mà không có cột cảnh báo khuyết dễ gây hiểu nhầm. Nếu thiết kế chỉ trình bày trạng thái đã đủ chuỗi ở trường chính, phải kèm lịch sử/quan sát E13 và lý do chưa xác nhận hoàn tất; không được xóa E13 hoặc tự gọi chuỗi đã đủ.

### 8.4. Đếm đúng đối tượng

Tại 09h08:

- Lần nhận = 4 + 2 = 6.
- Sự kiện duy nhất = 3 + 2 = 5.
- Lần nhận lặp cùng sự kiện/nội dung = 6 − 5 = 1.
- Vận đơn đủ điều kiện thông báo đã giao = 1.
- Thông báo nghiệp vụ đã phát theo kết quả của tình huống = 1.

Không lấy 6 lần nhận để suy 6 sự kiện hoặc 2 bản tin “Đã giao” của E03 để suy 2 thông báo.

## 9. Tự đối chiếu: xác minh nguồn và gửi bù

### 9.1. Truy vấn lại đúng vận đơn và vị trí thiếu

Câu hỏi gửi tới nguồn cần chỉ rõ:

> VD-11 đã nhận các sự kiện số 1 và 3; xin xác nhận/cung cấp sự kiện ở số 2 của VD-11.

Kết quả nguồn trong đề xác nhận:

| Vận đơn | Mã sự kiện | Thứ tự | Trạng thái |
|---|---|---:|---|
| VD-11 | E12 | 2 | Đang vận chuyển |

Đơn vị vận chuyển là nguồn chuẩn nên kết quả này làm rõ dữ kiện cần gửi bù. Không tự tạo E12 từ suy đoán “chắc số giữa là đang vận chuyển”; ở đây mã, thứ tự và trạng thái đã được nguồn xác nhận trong đề.

Bằng chứng phải tách yêu cầu, phản hồi xác nhận và lần sự kiện được nhận bù. Giờ truy vấn chính xác cần ghi khi thực hiện; đề chỉ cho mốc nhận bù 09h10.

### 9.2. Trạng thái trước khi nhận bù

Sau khi biết nguồn có E12 nhưng chưa tiếp nhận E12 qua luồng bù của bài:

- Lịch sử nhận vẫn chưa có E12.
- Tập chuỗi nhận của VD-11 vẫn {1, 3}.
- Khoảng trống đã được xác định có sự kiện nguồn tương ứng.
- Thông báo đã giao vẫn chưa được phát theo luồng thực hành.
- Hồ sơ ghi đang chờ dữ kiện bù, không ghi hoàn tất chỉ từ việc đã yêu cầu.

Nếu có phương án nhập sự kiện từ phản hồi truy vấn, cần đặc tả riêng cùng bằng chứng tiếp nhận. Không âm thầm cộng lần truy vấn vào số lần nhận sự kiện của bài.

### 9.3. Nhận E12 lúc 09h10

Sau E12:

- VD-11 có E11/1, E12/2, E13/3.
- h = 3 và c = 3.
- Không còn số khuyết trong chuỗi tới E13.
- E12/2 được thêm vào lịch sử; trạng thái không lùi từ E13/3 xuống “Đang vận chuyển”.
- Hệ thống đánh giá lại cả tập sự kiện đã có và phát đúng một thông báo nghiệp vụ “Đã giao” cho VD-11.

Không chờ E13 phát lại mới nhận ra đủ chuỗi. Đến 09h10, sự kiện “Đã giao” đã nằm trong lịch sử từ 09h07; điều mới là số 2 đã được lấp.

### 9.4. E13 phát lại lúc 09h11

Bản tin có cùng VD-11/E13, số 3 và trạng thái Đã giao:

- Tăng số lần nhận.
- Ghi lần trùng để đối soát.
- Không thêm sự kiện duy nhất.
- Không thay chuỗi hoặc tạo trạng thái mới.
- Không tạo thông báo đã giao lần thứ hai cho VD-11.
- Nếu một bước gửi thông báo trước đó còn chưa xác minh trong thử nghiệm lỗi bổ sung, chỉ theo dõi/tiếp tục cùng ý định theo hợp đồng, không tạo ý định mới.

Trong luồng kết quả được đề cho, thông báo VD-11 đã được thực hiện sau nhận E12; E13 phát lại không làm tổng tăng.

### 9.5. Bảng đối soát đến 09h11

| Vận đơn | Lần nhận | Sự kiện duy nhất | Tập thứ tự | h | c | Khoảng trống | Trạng thái kết quả | Thông báo nghiệp vụ |
|---|---:|---:|---|---:|---:|---|---|---:|
| VD-10 | 4 | 3 | {1, 2, 3} | 3 | 3 | Không | Đã giao | 1 |
| VD-11 | 4 | 3 | {1, 2, 3} | 3 | 3 | Không | Đã giao | 1 |
| Tổng | **8** | **6** | | | | **Không còn** | | **2** |

Số tăng thêm từ 09h08:

| Đối tượng | Tại 09h08 | Đến 09h11 | Thay đổi |
|---|---:|---:|---:|
| Lần nhận | 6 | 8 | +2: E12 bù, E13 lặp |
| Sự kiện duy nhất | 5 | 6 | +1: E12 |
| Thông báo nghiệp vụ | 1 | 2 | +1: VD-11 |
| Vận đơn còn khuyết trong phạm vi | 1 | 0 | VD-11 đã lấp số 2 |

Hai lần trùng trong toàn luồng là E03 lúc 09h04 và E13 lúc 09h11. Chúng không tạo thêm hai sự kiện hoặc thông báo.

## 10. Sơ đồ tuần tự tham khảo

Sơ đồ thể hiện hành vi cần có, không chọn mã HTTP, cơ chế lưu trữ hoặc kênh thông báo cụ thể. Các mốc trên mũi tên sự kiện giữ đúng đề. Thời điểm truy vấn/gửi yêu cầu bù không được tự gắn một phút giả định.

```mermaid
sequenceDiagram
    participant VC as Đơn vị vận chuyển
    participant BH as Hệ thống bán hàng
    participant TB as Dịch vụ thông báo

    VC->>BH: 09h00 VD-10/E01, số 1, Đã nhận hàng
    BH->>BH: Ghi lần nhận và sự kiện; chuỗi {1}
    BH-->>VC: Phản hồi tiếp nhận theo hợp đồng

    VC->>BH: 09h03 VD-10/E03, số 3, Đã giao
    BH->>BH: Chuỗi {1,3}; thiếu 2; chưa thông báo

    VC->>BH: 09h04 VD-10/E03 gửi lại
    BH->>BH: Ghi trùng; không thêm sự kiện/thông báo

    VC->>BH: 09h05 VD-10/E02, số 2, Đang vận chuyển
    BH->>BH: Lấp số 2; giữ Đã giao theo số 3
    BH->>BH: Chuỗi đủ; bảo đảm một ý định thông báo VD-10
    BH->>TB: Cùng nhận diện thông báo đã giao cho VD-10
    TB->>TB: Thực hiện đúng một thông báo nghiệp vụ
    TB-->>BH: Bằng chứng kết quả theo hợp đồng

    VC->>BH: 09h06 VD-11/E11, số 1, Đã nhận hàng
    BH->>BH: Ghi lịch sử VD-11 riêng

    VC->>BH: 09h07 VD-11/E13, số 3, Đã giao
    BH->>BH: Thiếu số 2; chưa thông báo VD-11

    Note over VC,TB: Mốc đối soát 09h08; giờ truy vấn/bù phải ghi khi thực hiện
    BH->>VC: Xác minh/yêu cầu sự kiện số 2 của VD-11
    VC-->>BH: Xác nhận E12, số 2, Đang vận chuyển
    BH->>BH: Giữ thiếu cho tới khi tiếp nhận sự kiện bù

    VC->>BH: 09h10 VD-11/E12 gửi bù, số 2
    BH->>BH: Chuỗi đủ 1,2,3; giữ Đã giao theo E13/3
    BH->>BH: Bảo đảm một ý định thông báo VD-11
    BH->>TB: Cùng nhận diện thông báo đã giao cho VD-11
    TB->>TB: Thực hiện đúng một thông báo nghiệp vụ
    TB-->>BH: Bằng chứng kết quả theo hợp đồng

    VC->>BH: 09h11 VD-11/E13 phát lại
    BH->>BH: Ghi trùng; chuỗi giữ nguyên; không tạo tin mới
    BH-->>VC: Phản hồi cho sự kiện đã tiếp nhận theo hợp đồng
```

Sơ đồ đặt việc hoàn tất thông báo trong luồng minh họa để đạt số thông báo mà đề cung cấp. Nó không khẳng định chính xác giây/phút dịch vụ phát tin, thời gian chờ hoặc cách phản hồi ngoài dữ kiện. Bản chạy thực hành phải bổ sung bằng chứng của lần thực hiện.

Phản hồi tiếp nhận không nhất thiết phải vẽ lặp lại sau mọi mũi tên để giữ sơ đồ dễ đọc; hợp đồng thực tế vẫn phải nói rõ mỗi lần nhận được phản hồi thế nào.

## 11. Bằng chứng tham khảo để kiểm tra lại lời giải

### 11.1. Bảng ánh xạ sau khi nhận bù

Bảng dưới mô tả ánh xạ mong đợi theo dữ liệu bài. Khi chạy một hệ thống/mô phỏng, người học cần lấy các cột phía nhận từ bằng chứng thực tế, không chép lại nguồn rồi coi đã kiểm chứng.

| Vận đơn nguồn | Mã nguồn | Thứ tự nguồn | Trạng thái nguồn | Vận đơn nhận | Mã nhận | Thứ tự lưu | Trạng thái lưu |
|---|---|---:|---|---|---|---:|---|
| VD-10 | E01 | 1 | Đã nhận hàng | VD-10 | E01 | 1 | Đã nhận hàng |
| VD-10 | E02 | 2 | Đang vận chuyển | VD-10 | E02 | 2 | Đang vận chuyển |
| VD-10 | E03 | 3 | Đã giao | VD-10 | E03 | 3 | Đã giao |
| VD-11 | E11 | 1 | Đã nhận hàng | VD-11 | E11 | 1 | Đã nhận hàng |
| VD-11 | E12 | 2 | Đang vận chuyển | VD-11 | E12 | 2 | Đang vận chuyển |
| VD-11 | E13 | 3 | Đã giao | VD-11 | E13 | 3 | Đã giao |

E11 là mã sự kiện nhưng số thứ tự của nó là 1 trong VD-11. Không lấy phần số của mã để dựng chuỗi 11, 12, 13.

Tại 09h08, E12 phải được ghi là chưa có ở lịch sử nhận, không được điền như đã nhận chỉ vì lời giải sau đó biết nó sẽ tới.

### 11.2. Tóm tắt lần nhận theo sự kiện

| Cặp khóa | Nhận đầu | Nhận lại trong dữ liệu | Lần nhận đến 09h11 | Sự kiện duy nhất |
|---|---|---|---:|---:|
| VD-10/E01 | 09h00 | Không | 1 | 1 |
| VD-10/E03 | 09h03 | 09h04 | 2 | 1 |
| VD-10/E02 | 09h05 | Không | 1 | 1 |
| VD-11/E11 | 09h06 | Không | 1 | 1 |
| VD-11/E13 | 09h07 | 09h11 | 2 | 1 |
| VD-11/E12 | 09h10 | Không | 1 | 1 |
| Tổng | | | **8** | **6** |

Giữ bảng sự kiện nguồn và nhật ký lần nhận khác nhau giúp vừa có sáu sự kiện nghiệp vụ vừa có tám quan sát truyền, thay vì xóa lần lặp để số lượng “đẹp”.

### 11.3. Nhật ký nghiệp vụ cần có

Các hàng có mốc từ đề là quan sát có thể kiểm tra. Hàng yêu cầu/truy vấn ghi chỗ cần bổ sung thời điểm thực hiện, không bịa ra một giờ chính xác.

| Mốc | Đối tượng | Loại ghi nhận | Nội dung cần chứng minh |
|---|---|---|---|
| 09h03 | VD-10/E03 | GAP_DETECTED | Có {1,3}, thiếu 2; không phát thông báo |
| 09h04 | VD-10/E03 | DUPLICATE_RECEIVED | Cùng cặp mã/nội dung; không thêm sự kiện hoặc thông báo |
| 09h05 | VD-10/E02 | GAP_RESOLVED | Tập đủ {1,2,3}; trạng thái không lùi; đủ điều kiện thông báo VD-10 |
| 09h07 | VD-11/E13 | GAP_DETECTED | Thiếu 2; chưa thông báo VD-11 |
| Cần ghi giờ thực hiện | VD-11/số 2 | SOURCE_QUERY / REQUEST_REPLAY | Mã yêu cầu, bên gửi/nhận, phạm vi và thời điểm thật |
| Cần ghi giờ phản hồi | VD-11/E12 | SOURCE_CONFIRMED | Nguồn xác nhận E12/2/Đang vận chuyển; chưa gọi đó là nhận bù |
| 09h10 | VD-11/E12 | BACKFILL_RECEIVED / GAP_RESOLVED | Nhận bù; đủ {1,2,3}; giữ Đã giao; đủ điều kiện thông báo VD-11 |
| 09h11 | VD-11/E13 | DUPLICATE_RECEIVED | Không thêm sự kiện, không thêm thông báo |

Tên mã log là minh họa, không bắt buộc dùng nguyên văn. Nội dung phải thể hiện được các quyết định và kết quả trong bảng.

09h08 là mốc đối soát, không tự là thời điểm yêu cầu gửi bù. Một lời giải điền 09h08 cho hàng yêu cầu chỉ hợp lệ nếu được trình bày rõ là lựa chọn của kịch bản mô phỏng và có bằng chứng hành động; không được xem là thông tin do đề đã cho.

### 11.4. Sổ thông báo và căn cứ

Có thể dùng hai nhận diện minh họa N-VD10-DELIVERED và N-VD11-DELIVERED. Đây là mã đề xuất để truy vết, không phải giá trị được đề chỉ định.

| Vận đơn | Điều kiện đủ sớm nhất từ dữ kiện nhận | Sự kiện làm đầy chuỗi | Căn cứ chuỗi | Kết quả cần chứng minh |
|---|---|---|---|---|
| VD-10 | Sau nhận E02 lúc 09h05 | E02/2 | E01/1, E02/2, E03/3 | Một thông báo; không phát thêm vì E03 lặp |
| VD-11 | Sau nhận E12 lúc 09h10 | E12/2 | E11/1, E12/2, E13/3 | Một thông báo; không phát thêm ở 09h11 |

Một hồ sơ chạy thực hành nên bổ sung:

- Nhận diện ý định gửi, vận đơn và loại thông báo.
- Mốc tạo yêu cầu và mốc dịch vụ thực hiện.
- Kết quả tiếp nhận khác với kết quả phát nghiệp vụ.
- Số tác vụ kỹ thuật/thử lại nếu có.
- Số thông báo nghiệp vụ duy nhất phía dịch vụ.
- Liên hệ tới tập sự kiện và phiên bản quy tắc dùng để cho phép gửi.

Nếu dịch vụ trả “đã nhận để xử lý”, chưa điền “đã phát” từ phản hồi đó. Cần bằng chứng tiếp theo theo hợp đồng. Hai thông báo trong kết quả đề là hai thông báo nghiệp vụ cần được chứng minh khi xây mô phỏng, không phải giả định rằng mọi API thành công đều tạo đúng một tin.

### 11.5. Truy vết yêu cầu tới nghiệm thu

| Mã quy tắc minh họa | Nội dung | Ca kiểm chứng | Bằng chứng chính |
|---|---|---|---|
| SH-R01 | Nguồn chuẩn là đơn vị vận chuyển | Truy vấn xác nhận E12 | Yêu cầu/đáp ứng nguồn, bản ánh xạ |
| SH-R02 | Chuỗi riêng từng vận đơn, bắt đầu 1 | VD-10 và VD-11 cùng có 1,3 | Hai tập độc lập và các khoảng trống |
| SH-R03 | Đối soát cặp mã; gửi lại giữ mã | E03 09h04, E13 09h11 | Nhật ký trùng, số sự kiện duy nhất |
| SH-R04 | Giữ lịch sử và phát hiện khuyết | E03 trước E02, E13 trước E12 | Lịch sử, h/c và danh sách khuyết |
| SH-R05 | Không làm lùi trạng thái | Nhận E02 và E12 sau số 3 | Trước/sau xử lý vẫn giữ Đã giao theo số 3 |
| SH-R06 | Đủ chuỗi mới thông báo | VD-11 tại 09h08 so với 09h10 | 0 trước bù, 1 sau đủ |
| SH-R07 | Mỗi vận đơn một thông báo | Phát lại E13 09h11 | Sổ ý định và bằng chứng phía thông báo |

Các mã là cách lập hồ sơ, không tạo thêm quy tắc khác với đề. Việc có một mã trong backlog chưa chứng minh đã đáp ứng; cần ca và kết quả có thể kiểm tra lại.

## 12. Bộ ca nghiệm thu cho lời giải

### 12.1. Các ca bắt buộc từ dữ liệu đề

| Mã ca | Cho trước/khi | Mong đợi |
|---|---|---|
| SH-C01 | VD-10 nhận E01/1 lúc 09h00 | Có một sự kiện lịch sử; chưa có thông báo đã giao |
| SH-C02 | Nhận E03/3 lúc 09h03, chưa có E02/2 | Phát hiện thiếu 2; chưa thông báo |
| SH-C03 | E03 phát lại 09h04 | Tăng lần nhận, không tăng sự kiện duy nhất hoặc thông báo |
| SH-C04 | E02/2 tới 09h05 | Giữ lịch sử đủ 1,2,3; không lùi; đủ điều kiện một thông báo |
| SH-C05 | VD-11 nhận E11/1 và E13/3 | Chỉ VD-11 thiếu 2; không lấy dữ liệu VD-10 bù |
| SH-C06 | Đối soát 09h08 | 6 lần nhận, 5 sự kiện, 1 thông báo; VD-11 chưa được thông báo |
| SH-C07 | Nguồn xác nhận E12 | Ghi đúng E12/2/Đang vận chuyển và yêu cầu bù; không tự ghi một lần nhận sự kiện chưa xảy ra |
| SH-C08 | Nhận E12 09h10 | Hoàn tất chuỗi VD-11, giữ Đã giao, gửi đúng một thông báo |
| SH-C09 | E13 phát lại 09h11 | Không có thông báo VD-11 lần thứ hai |
| SH-C10 | Đối soát cuối 09h11 | 8 lần nhận, 6 sự kiện duy nhất, 2 thông báo, không còn khuyết trong hai vận đơn |

C07 cần ghi thời điểm truy vấn/bù từ hành động thực tế của bài làm. Không thể dùng một timestamp tự điền làm bằng chứng truy vấn đã xảy ra.

### 12.2. Các ca bổ sung để thẩm định thiết kế

Các ca sau **giả lập bổ sung**, không thay đổi tập số liệu của đề và không cộng vào 8 lần nhận cuối.

| Ca bổ sung | Câu hỏi kiểm chứng | Điều phải bảo toàn |
|---|---|---|
| Hai lần xử lý E13 đồng thời khi chuỗi đã đủ | Hai tác vụ có cùng tạo ý định mới không? | Tối đa một thông báo nghiệp vụ cho VD-11 |
| Dịch vụ đã phát nhưng phản hồi mất | Gửi lại có giữ cùng ý định và được nhận diện không? | Không phát lần hai |
| Ý định đã tạo nhưng bước gửi chưa hoàn tất | Bản tin trùng có bị bỏ qua làm mất tác vụ không? | Tiếp tục theo dõi đúng ý định, không tạo mới |
| Hệ thống khởi động lại sau đã thông báo | Dấu vết chống lặp có còn dùng được trong phạm vi yêu cầu không? | Không coi chưa báo chỉ vì mất trạng thái trong bộ nhớ |
| Nhận số 3 trước mọi sự kiện khác của một vận đơn mới | Có kiểm tra chuỗi bắt đầu từ 1 không? | Thiếu {1,2}, chưa thông báo |
| Cùng cặp mã nhưng số thứ tự/trạng thái khác | Có âm thầm ghi đè không? | Giữ xung đột để xác minh nguồn |
| Hai mã khác nhau cùng vị trí của một vận đơn | Có làm chuỗi trông đủ dù dữ kiện mâu thuẫn không? | Xác minh vị trí/nội dung, chưa dùng làm căn cứ chắc chắn |
| Nhận lại đúng toàn bộ lịch sử đã xử lý | Có tăng số thông báo không? | Lần nhận tăng, sự kiện/thông báo nghiệp vụ không tự tăng |

Bài không quy định chính sách sửa sự kiện hoặc thời hạn nhớ thông báo. Nếu thiết kế chưa chứng minh các điều kiện liên quan, ghi rủi ro và việc phải xác nhận. Không tuyên bố “đúng một lần trong mọi trường hợp” từ một lần chạy không có lỗi.

## 13. Cách đo và diễn giải sau thay đổi

### 13.1. Phép đếm từ dữ liệu đề

| Phép đo | Tại 09h08 | Đến 09h11 | Ý nghĩa |
|---|---:|---:|---|
| Lần nhận | 6 | 8 | Khối lượng bản tin quan sát |
| Sự kiện duy nhất | 5 | 6 | Cặp mã nghiệp vụ khác nhau |
| Lần nhận lặp cùng nội dung | 1 | 2 | Chênh lệch lần nhận và sự kiện trong tập không có xung đột |
| Vận đơn còn khuyết | 1 | 0 | Chưa đủ chuỗi trong phạm vi hai vận đơn |
| Thông báo nghiệp vụ | 1 | 2 | Kết quả phía thông báo cần chứng minh |
| Vận đơn có hơn một thông báo đã giao | 0 | 0 | Điều kiện chống lặp phải giữ |

Công thức lần nhận trừ số sự kiện chỉ dùng trực tiếp cho tập đề không có xung đột nội dung hoặc bản tin lỗi. Nếu có các ca bổ sung, cần phân loại trước; không coi mọi dòng dư đều là lặp bình thường.

### 13.2. Thời gian tồn tại khoảng trống

Có thể đo từ **phát hiện khuyết tại bên nhận** tới **nhận sự kiện lấp khoảng trống**:

- VD-10: 09h03 → 09h05 = **2 phút**.
- VD-11: 09h07 → 09h10 = **3 phút**.

Đây là thời gian quan sát khoảng trống, không phải thời gian phản hồi của nguồn từ lúc yêu cầu gửi bù. Đề chưa cho chính xác lúc yêu cầu, nên không lấy 09h07 hoặc 09h08 tự thay cho mốc đó.

Cũng không gọi 2 hoặc 3 phút là độ trễ từ lúc sự kiện xảy ra; đề không có mốc phát sinh nghiệp vụ.

### 13.3. Đo thời gian thông báo cần thêm bằng chứng

Thời điểm đủ điều kiện có thể nhận diện sau E02 09h05 và E12 09h10. Muốn tính chờ phát thông báo, còn cần mốc thực hiện đã được xác minh phía dịch vụ.

Không tự báo thời gian chờ bằng 0 chỉ vì sơ đồ vẽ mũi tên ngay sau bước xử lý. Sơ đồ logic không phải đồng hồ thực thi.

Nếu chưa có bằng chứng phát, cần báo đang chờ/chưa xác minh theo nguồn thực tế, không gọi mọi yêu cầu đã tiếp nhận là đã thông báo. Khi đã xác nhận chưa hoàn tất, có thể theo dõi tuổi chờ; nếu chưa biết đã hoàn tất hay chưa, giữ nhóm chưa xác minh.

### 13.4. Không đặt mục tiêu ngoài đề

Dữ liệu đủ để kiểm tra không thông báo sớm, không lùi trạng thái và không thông báo lặp. Nó chưa cho SLA, mục tiêu thời gian, chi phí hoặc trải nghiệm người dùng để kết luận đạt các mục tiêu đó.

Có thể đề xuất thu thập thêm số liệu vận hành theo nhu cầu thật. Kết quả một tình huống giả lập chưa đại diện cho mọi vận đơn, khối lượng hay loại sự cố.

## 14. Các lời giải sai cần nhận ra

| Lời giải | Sai ở đâu | Ca phải chạy lại sau sửa |
|---|---|---|
| Báo VD-10 lúc 09h03 vì đã có E03 | Chưa đủ chuỗi, thiếu số 2 | SH-C02 và SH-C04 |
| Ghi “Đang vận chuyển” cho VD-10 sau 09h05 | Dùng lần nhận cuối thay thứ tự nguồn | SH-C04 |
| Bỏ E02 vì là sự kiện cũ | Không giữ/lấp lịch sử, chuỗi không được hoàn tất | SH-C04 và bảng ánh xạ |
| Đếm E03 09h04 là sự kiện thứ ba | Nhầm lần truyền với sự kiện | SH-C03, SH-C06 |
| Dùng số 2 của VD-10 để lấp VD-11 | Chuỗi không theo đúng vận đơn | SH-C05 |
| Báo VD-11 lúc 09h07 | E13 có số 3 nhưng thiếu 2 | SH-C05, SH-C06 |
| Nguồn trả lời có E12 là tự ghi đã nhận bù | Gộp xác nhận nguồn với tiếp nhận sự kiện trong kịch bản | SH-C07, SH-C08 |
| E12 tới nhưng chờ E13 phát lại mới báo | Không đánh giá lại sự kiện đã có sau lấp chuỗi | SH-C08 |
| E13 phát lại 09h11 làm báo thêm lần nữa | Chống lặp chỉ ở dữ liệu, chưa ở tác động thông báo | SH-C09 |
| Một HTTP phản hồi thành công là đủ bằng chứng đã phát | Lẫn tiếp nhận với hoàn tất nghiệp vụ | SH-C06/10 và sổ thông báo |
| Chỉ có tổng 2 thông báo, không biết vận đơn nào | Có thể một vận đơn bị báo hai lần còn bên kia chưa báo | Kiểm tra sổ theo từng vận đơn |

Tổng khớp chưa thay thế đúng phân bố theo đối tượng. Hai thông báo cuối phải là **một cho VD-10 và một cho VD-11**, không phải hai cho một vận đơn.

## 15. Cách tự chấm và yêu cầu sửa

### 15.1. Bốn tiêu chí, mỗi tiêu chí 0–2 điểm

Giữ đúng thang chấm của tình huống:

- **0 điểm:** thiếu.
- **1 điểm:** có nhưng chưa đủ bằng chứng.
- **2 điểm:** kiểm tra lại được.

Người chấm ghi rõ **một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa**.

| Tiêu chí | Bằng chứng có thể đạt 2 điểm trong bài này |
|---|---|
| 1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định | Nêu nguồn chuẩn, ba bên, mục đích đối soát/thông báo, ranh giới API/nghiệp vụ; nhận diện câu hỏi cần đúng trách nhiệm xác nhận |
| 2. Quy tắc và mô hình nhất quán với dữ liệu, kể cả trường hợp biên | Chuỗi riêng từ 1, giữ lịch sử, chống lùi, chống trùng và điều kiện thông báo đúng tại các mốc |
| 3. Truy vết yêu cầu đến ca nghiệm thu và bằng chứng thực tế | Mã quy tắc nối bảng ánh xạ, nhật ký, ca và kết quả thực hiện/mô phỏng có phạm vi rõ |
| 4. Giải thích lựa chọn, rủi ro còn lại và cách đo sau thay đổi | Giải thích h/c, cùng ý định thông báo, giới hạn bằng chứng, mốc thời gian và rủi ro thử lại/đồng thời |

Tổng tối đa **8 điểm**. Đây là thang điểm của bài thực hành được cho, không phải một chính sách đánh giá nhân sự hoặc chuẩn kiểm định bên ngoài.

### 15.2. Lỗi nghiêm trọng không được bù bằng tổng điểm

Trong bài này, lời giải cho phép **thông báo giao hàng hai lần** hoặc phát thông báo khi còn thiếu chuỗi phải được sửa. Việc giữ đúng định dạng và có sơ đồ không bù cho hành vi sai.

Quy tắc chấm của bộ tình huống cũng không chấp nhận hoàn tiền trùng, gộp nhầm khách hoặc duyệt sai thẩm quyền trong các bài tương ứng. Những ca đó độc lập, không cần đưa dữ liệu của chúng vào bài giao hàng.

Sau sửa, người học phải chạy lại **đúng ca đã để lọt sai sót** và nộp bằng chứng mới. Không chỉ chỉnh câu mô tả hoặc thay kết quả trong bảng để đạt tổng mong muốn.

### 15.3. Một số phản hồi chấm có thể hành động được

| Nhận xét chưa đủ cụ thể | Nhận xét cần sửa rõ hơn |
|---|---|
| “Cần kiểm tra trùng tốt hơn” | “SH-C09 tạo thêm thông báo cho VD-11 ở 09h11; hãy giữ cùng ý định và bổ sung bằng chứng phía dịch vụ không phát lần hai.” |
| “Sơ đồ chưa đúng” | “Sau nhận E02 09h05 sơ đồ đang đổi trạng thái về Đang vận chuyển; hãy tách thêm lịch sử khỏi cập nhật trạng thái theo số nguồn.” |
| “Bằng chứng thiếu” | “Chưa có thời điểm yêu cầu gửi bù và mã yêu cầu/đáp ứng xác nhận E12; hãy ghi khi thực hiện thay vì dùng 09h08 như dữ kiện có sẵn.” |
| “Cần giải thích kỹ thuật” | “Chưa rõ sau mất phản hồi làm sao không phát lặp; hãy nêu nhận diện ý định, nguồn tra kết quả và giới hạn chưa được chứng minh.” |

Phản hồi tập trung vào quy tắc, ca và bằng chứng, giúp người học sửa và kiểm chứng lại được.

## 16. Bảng kiểm hoàn tất bài làm

- Dùng đúng mã tình huống api-giao-hang và dữ kiện nguồn.
- Giữ sáu lần nhận ban đầu, E12 bù 09h10 và E13 lặp 09h11.
- Dùng mã vận đơn + mã sự kiện để nhận diện.
- Dùng số thứ tự nguồn trong từng vận đơn, bắt đầu 1.
- Có lịch sử sự kiện và bằng chứng lần trùng.
- Có h, c hoặc cách tương đương để chứng minh khoảng trống.
- Tách trạng thái quan sát mới nhất với đủ chuỗi.
- E02/E12 bổ sung lịch sử mà không làm lùi trạng thái.
- Không thông báo khi thiếu chuỗi, đánh giá lại sau khi lấp.
- Mỗi vận đơn có một thông báo nghiệp vụ, không chỉ tổng chung bằng hai.
- Ghi thời điểm thực tế yêu cầu gửi bù; không bịa mốc đề chưa cho.
- Phân biệt nguồn xác nhận E12 với lần tiếp nhận E12.
- Phân biệt ACK kỹ thuật, ý định gửi và kết quả thông báo.
- Có bảng ánh xạ, sơ đồ tuần tự, bảng đối soát và nhật ký.
- Đúng 09h08: 6 lần nhận, 5 sự kiện, 1 thông báo.
- Đến 09h11: 8 lần nhận, 6 sự kiện, 2 thông báo, không còn khoảng trống.
- Giới hạn về kênh giao tin, SLA, hiệu chỉnh và quyền được nêu đúng.
- Nếu có lỗi nghiêm trọng, đã sửa và chạy lại ca bị lọt.

Kết quả tốt giữ được cùng một câu chuyện ở nguồn, lịch sử nhận, quyết định và tác động thông báo. Sự kiện có thể tới sai thứ tự hoặc được gửi lại; điều đó không được làm sai chuỗi, trạng thái và số lần thông báo cho từng vận đơn.

## Tài liệu tham khảo

- [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): tham chiếu về nhận diện cùng ý định và tránh tác động lặp khi thử lại.
- [RFC 9110 — 202 Accepted](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3): tham chiếu phân biệt chấp nhận để xử lý với xử lý hoàn tất.

Đề bài, dữ liệu và tiêu chí tự đối chiếu thuộc tình huống giả lập api-giao-hang được cung cấp cho bài. Nhận diện thông báo, tên log, phân rã dữ liệu và phương án xử lý lỗi bổ sung là minh họa thiết kế; chúng cần được xác nhận và kiểm chứng trước khi áp dụng vào hệ thống thật.
