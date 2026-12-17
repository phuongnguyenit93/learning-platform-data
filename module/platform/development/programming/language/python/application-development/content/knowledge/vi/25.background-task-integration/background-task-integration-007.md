# Giới hạn đồng thời, phân hàng đợi và đặt lịch tránh chồng lấn theo sức chứa của cơ sở dữ liệu cùng dịch vụ ngoài

> **Trọng tâm bài học:** Phân bổ ngân sách DB và API dùng chung trước khi chọn số worker, chia hàng đợi hoặc tăng tần suất lịch. **Nguyên tắc cốt lõi:** Giới hạn đồng thời, tốc độ gọi và quyền không chồng lấn phải được kiểm soát đúng phạm vi; tăng worker không tạo thêm sức chứa và khóa không tự bảo đảm hiệu ứng chỉ xảy ra một lần.

## Mục tiêu học tập

- Phân biệt giới hạn đồng thời, tốc độ gọi, sức chứa hàng đợi và khóa chống chồng lấn.
- Tính ngân sách kết nối DB cho tác vụ nền và kiểm tra cả nhu cầu tác vụ lẫn trần pool toàn cụm.
- Thiết kế cách chia hàng đợi, dành sức chứa và dùng chung hạn mức API mà không để retry đi đường riêng.
- Chọn chính sách bỏ, gộp hoặc giữ từng kỳ theo ý nghĩa nghiệp vụ khi thời gian chạy vượt chu kỳ lịch.
- Phân tích giới hạn của lease, fencing và idempotency qua trạng thái của mô hình Python ngoại tuyến hữu hạn.


Một tác vụ chạy nền không còn giữ kết nối HTTP của người dùng, nhưng vẫn tiêu thụ CPU, bộ nhớ, kết nối cơ sở dữ liệu và hạn mức của hệ thống khác. Chuyển công việc sang hàng đợi chỉ thay đổi nơi chờ; nó không tạo thêm sức chứa cho những tài nguyên đó. Nếu tăng số worker khi cơ sở dữ liệu đã bão hòa, ứng dụng web và tác vụ nền có thể cùng chậm đi.

Bài này trình bày cách thiết kế giới hạn cho một ứng dụng Python có web/API và tác vụ nền: tính ngân sách tài nguyên dùng chung, chia hàng đợi theo kiểu công việc, điều tiết lời gọi ra ngoài, và ngăn công việc định kỳ chạy chồng lấn. Các con số đều là dữ liệu giả lập để học thiết kế, không phải cấu hình triển khai sẵn. Ví dụ mã chỉ dùng trạng thái trong bộ nhớ và thời gian truyền vào, không kết nối mạng, không gửi tác vụ, không mở cơ sở dữ liệu và không tạo tải.

## 1. Phân biệt những giới hạn dễ bị nhầm

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Đồng thời của worker | Có bao nhiêu tác vụ được worker thực thi cùng lúc? | Tối đa 4 tác vụ báo cáo trong cả cụm |
| Đồng thời của tài nguyên | Có bao nhiêu thao tác đang dùng tài nguyên đó? | Tối đa 6 yêu cầu đang chờ phản hồi từ một API |
| Tốc độ gọi | Có bao nhiêu lần bắt đầu gọi trong một khoảng thời gian? | Trung bình không quá 90 yêu cầu/phút |
| Độ sâu hàng đợi | Có bao nhiêu công việc chưa bắt đầu? | Không nhận thêm báo cáo khi đã có 100 yêu cầu chờ |
| Hạn chót bắt đầu | Công việc chờ đến khi nào thì không còn hữu ích? | Bỏ cập nhật ảnh chụp trạng thái đã cũ hơn 15 phút |
| Khóa chống chồng lấn | Những công việc nào không được chạy cùng nhau? | Chỉ một lần đồng bộ cho cùng một cửa hàng |
| Tần suất lịch | Khi nào hệ thống đề nghị tạo một lần chạy mới? | Mỗi 5 phút theo đồng hồ UTC |

Không giới hạn nào tự thay thế toàn bộ các giới hạn còn lại. Ví dụ, 4 worker với thời gian gọi API trung bình 0,2 giây có thể bắt đầu khoảng `4 / 0,2 = 20` yêu cầu/giây nếu luôn có việc. Chỉ giới hạn đồng thời ở 4 không đủ để tuân thủ hạn mức 90 yêu cầu/phút. Ngược lại, 90 yêu cầu/phút vẫn có thể tạo nhiều yêu cầu đang treo nếu mỗi yêu cầu kéo dài rất lâu.

Cũng cần phân biệt **worker process**, **luồng**, **coroutine** và **tác vụ**. Một process có thể chạy nhiều tác vụ; một tác vụ có thể tạo nhiều lời gọi song song. Khi lập ngân sách, đếm hoạt động thật sự tại điểm sử dụng tài nguyên, không chỉ đếm số process.

## 2. Bắt đầu từ tài nguyên dùng chung, không từ số lõi CPU

### Ngân sách kết nối cơ sở dữ liệu

Gọi:

- `D`: số kết nối tối đa đã được xác định là an toàn cho cơ sở dữ liệu.
- `R`: phần dự phòng cho quản trị, xử lý sự cố và biến động.
- `W`: nhu cầu đỉnh được cấp cho các tiến trình phục vụ web/API.
- `O`: ngân sách cho các thành phần khác, chẳng hạn tiến trình nhập dữ liệu.
- `B`: ngân sách còn lại cho nhóm tác vụ đang thiết kế.

Khi đó:

```text
B = D - R - W - O
```

Giới hạn kết nối cấu hình của máy chủ không nhất thiết là `D`. Cơ sở dữ liệu có thể đã quá tải CPU, I/O hoặc tranh chấp khóa trước khi hết kết nối. Cần chọn `D` dựa trên sức chứa vận hành đã được kiểm chứng, rồi tiếp tục giới hạn truy vấn nặng và thời gian giao dịch.

Một kế hoạch giả lập:

| Khoản cấp phát | Số kết nối |
| --- | ---: |
| Mức an toàn của cơ sở dữ liệu `D` | 60 |
| Dự phòng `R` | 8 |
| Web/API `W` | 24 |
| Thành phần khác `O` | 8 |
| Còn lại cho tác vụ nền `B` | 20 |

Với hàng đợi `i`, gọi `c_i` là số tác vụ đồng thời trên **toàn cụm**, `p_i` là số kết nối tối đa mà một tác vụ loại đó cần cùng lúc. Một ràng buộc bảo thủ là:

```text
Σ(c_i × p_i) ≤ B
```

Đây là kiểm tra nhu cầu của tác vụ, chưa phải toàn bộ kiểm tra connection pool. Kết nối nhàn rỗi trong pool vẫn là kết nối đang mở đối với máy chủ. Phải kiểm tra thêm tổng trần pool của mọi process, kể cả khả năng mở vượt pool:

```text
Σ(trần kết nối của từng pool trong từng process)
    + các kết nối không qua pool
    + phần dự phòng
    ≤ mức an toàn được cấp cho hệ thống
```

Không cộng hai công thức như hai loại tiêu thụ độc lập. Chúng là hai góc kiểm tra cùng một nguồn tài nguyên: công việc cần bao nhiêu và cấu hình có thể mở bao nhiêu. Nếu dùng bộ gom kết nối trung gian, tiếp tục phân biệt kết nối ứng dụng với kết nối thật tới máy chủ cơ sở dữ liệu.

Ví dụ, 4 process có pool tối đa 5 kết nối **mỗi process** có thể mở 20 kết nối, không phải 5. Tự động tăng gấp đôi số process có thể nhân đôi trần đó dù mỗi process vẫn giữ nguyên cấu hình.

### Ngân sách dịch vụ bên ngoài

Giả sử dịch vụ giả lập cho phép tối đa 8 yêu cầu đang xử lý và 120 lần bắt đầu gọi mỗi phút. Nhóm ứng dụng chủ động chỉ dùng:

- Tối đa 6 yêu cầu đồng thời trên toàn bộ các hàng đợi cùng dùng dịch vụ.
- Tốc độ dài hạn 90 yêu cầu/phút, tức 1,5 yêu cầu/giây.
- Dung lượng bùng phát của bộ điều tiết token bucket là 3 token.

Phần chênh lệch là biên an toàn, không phải lý do để bỏ qua các đường gọi khác. Nếu web/API cũng gọi cùng tài khoản dịch vụ, phải đưa đường gọi đó vào cùng ngân sách hoặc dành riêng một phần rõ ràng.

Token bucket dung lượng 3 cho phép một đợt gọi ngắn rồi bổ sung token ở tốc độ 1,5/giây. Nó **không đồng nghĩa** với quy tắc tối đa đúng 90 yêu cầu trong mọi cửa sổ trượt 60 giây: một khoảng có thể dùng cả token tích lũy và token mới. Trong tình huống giả lập, biên so với 120/phút đủ cho đợt bùng phát này; khi triển khai phải đối chiếu đúng cách nhà cung cấp tính cửa sổ, burst, endpoint và tài khoản.

### Ước lượng thông lượng nhưng không nhầm với bảo đảm

Nếu mỗi tác vụ dùng một vị trí thực thi trong trung bình `s` giây và có `c` vị trí, thông lượng lý tưởng xấp xỉ `c / s` tác vụ/giây. Đây chỉ là ước lượng trong trạng thái ổn định, chưa tính tranh chấp, lỗi và chi phí điều phối.

Điều kiện cần để hàng đợi không tăng mãi là tốc độ đến dài hạn nhỏ hơn năng lực phục vụ dài hạn. Không vận hành sát mức sử dụng 100% vì biến động thời gian chạy có thể làm thời gian chờ tăng mạnh. Thời gian p95/p99 giúp nhận diện đuôi dài; không thay số p95 vào công thức rồi gọi kết quả là thông lượng trung bình đã được chứng minh.

## 3. Phân hàng đợi theo cách công việc tiêu thụ tài nguyên

Một hàng đợi chung cho mọi tác vụ dễ bị hiện tượng công việc dài giữ hết vị trí, khiến thông báo nhỏ phải chờ sau các báo cáo lớn. Có thể tách như sau:

| Hàng đợi | Đặc điểm | Trần đồng thời toàn cụm | Kết nối DB tối đa/tác vụ | Ngân sách DB bảo thủ |
| --- | --- | ---: | ---: | ---: |
| `reports` | Đọc và tổng hợp dữ liệu nặng | 4 | 2 | 8 |
| `sync` | Đồng bộ với dịch vụ giả lập | 4 | 1 | 4 |
| `notifications` | Thông báo ngắn qua cùng dịch vụ | 2 | 1 | 2 |
| Tổng |  | 10 |  | 14 |

Kế hoạch dùng 14 trong 20 kết nối được cấp cho tác vụ nền. Sáu kết nối còn lại là khoảng trống trong ngân sách nhóm, ngoài 8 kết nối dự phòng chung đã tách ở trên. Không mặc nhiên giao chúng cho autoscaler.

Hai hàng đợi `sync` và `notifications` có tổng tối đa 6 tác vụ. Nếu mỗi tác vụ chỉ có một yêu cầu ra ngoài tại một thời điểm, đây là một cách cấp phát bảo thủ phù hợp với trần 6. Vẫn cần bộ điều tiết tốc độ dùng chung. Nếu bên trong một tác vụ có thể mở 3 yêu cầu song song, giới hạn 6 tác vụ không còn bảo đảm trần 6 yêu cầu.

### Điều kiện để việc chia hàng đợi có tác dụng

1. **Có chỗ thực thi được bảo vệ.** Tách tên hàng đợi nhưng để cùng một nhóm worker bị công việc nặng chiếm hết vẫn chưa tạo cách ly. Cần dành vị trí cho công việc tương tác hoặc đặt hạn mức từng nhóm trong bộ điều phối.
2. **Giới hạn được tính ở đúng phạm vi.** Hai bản sao worker cùng cấu hình đồng thời 4 có thể tạo tổng 8. Ghi rõ con số là mỗi process, mỗi máy hay toàn cụm.
3. **Định tuyến nằm phía tin cậy.** Không để dữ liệu từ người gọi tự chọn hàng đợi ưu tiên hoặc tự bỏ qua giới hạn.
4. **Có công bằng giữa khách hàng.** Một khách hàng không nên chiếm hết ngân sách của cả nhóm. Có thể dùng hạn mức theo khách hàng và luân phiên giữa các nhóm công việc.
5. **Không coi ưu tiên là phép tăng sức chứa.** Nếu luôn phục vụ hàng ưu tiên cao trước, hàng thấp có thể bị bỏ đói. Dành một phần sức chứa hoặc tăng ưu tiên theo tuổi chờ.

Với hệ thống nhỏ, chưa cần nhiều hàng đợi. Hai nhóm “tương tác ngắn” và “xử lý nền nặng” có thể đủ, miễn là giới hạn tài nguyên phía sau vẫn rõ ràng.

## 4. Áp giới hạn tại điểm bắt đầu dùng tài nguyên

Một quy trình tiếp nhận hợp lý gồm:

```mermaid
flowchart TD
    A["Kiểm tra hạn và phiên bản dữ liệu"] --> B{"Công việc còn hợp lệ?"}
    B -->|Không| X["Ghi lý do bỏ công việc"]
    B -->|Có| C["Kiểm tra quyền theo hàng đợi và khách hàng"]
    C --> D["Nhận quyền không chồng lấn nếu cần"]
    D --> E{"Đủ quyền DB và API ngắn hạn?"}
    E -->|Chưa| W["Nhả quyền đã nhận và đặt thời điểm chờ lại"]
    W -->|Đến thời điểm đủ điều kiện| A
    E -->|Đủ| F["Thực hiện bước nhỏ với timeout và mã ổn định"]
    F --> G["Kiểm tra quyền còn hợp lệ và ghi kết quả"]
    G --> H["Giải phóng quyền và xác nhận xử lý"]
```

Không giữ một kết nối DB chỉ để chờ token gọi API. Không mở giao dịch rồi ngủ chờ retry hoặc chờ phản hồi mạng. Một mẫu thường dùng là:

1. Mở giao dịch ngắn để nhận quyền xử lý và đọc dữ liệu cần thiết; đóng giao dịch.
2. Gọi dịch vụ ngoài với timeout, quyền đồng thời và token tốc độ riêng.
3. Mở giao dịch ngắn khác để ghi trạng thái cuối cùng nếu quyền xử lý còn hợp lệ.

Giữa bước 1 và bước 3, dữ liệu có thể đã đổi. Cần số phiên bản, kiểm tra điều kiện khi cập nhật hoặc quy tắc giải quyết xung đột. Không được dùng việc giữ giao dịch rất lâu như cách thay thế thiết kế này.

### Những quy tắc cấp phát quan trọng

- Với nhiều tài nguyên, dùng thứ tự nhận quyền nhất quán. Nếu nhận được một phần nhưng phần khác chưa sẵn sàng, giải phóng phần đã nhận thay vì giữ vô hạn và chờ vòng nhau.
- Đặt timeout cho cả chờ quyền lẫn thao tác thật. Khi hết hạn, công việc trở lại trạng thái chờ có lịch, bị bỏ do lỗi thời, hoặc chuyển sang trạng thái lỗi rõ ràng.
- Giải phóng quyền đồng thời trong nhánh kết thúc, kể cả lỗi hoặc hủy tác vụ. Với process chết, cơ chế phân tán còn cần lease hoặc cơ chế thu hồi an toàn.
- Token tốc độ đã dùng cho một lần bắt đầu gọi thì không hoàn lại chỉ vì lời gọi lỗi. Đích có thể đã nhận yêu cầu và đã tính hạn mức.
- Không nhận trước một lượng lớn thông điệp rồi để chúng nằm chờ quyền trong worker. Việc đó che mất backlog thật và có thể làm hàng ưu tiên không được phục vụ. Điều chỉnh lượng lấy trước theo cơ chế thư viện đang dùng.
- Nếu bộ điều phối giới hạn dùng chung không truy cập được, mặc định không bắt đầu thêm công việc dùng tài nguyên được bảo vệ. Không âm thầm chuyển sang bộ đếm cục bộ không tương đương.

Một cách triển khai có thể dùng semaphore phân tán, bảng điều phối trong DB hoặc cơ chế của nền tảng hàng đợi. Lựa chọn nào cũng phải làm rõ tính nguyên tử, phạm vi toàn cụm, khôi phục sau lỗi và chi phí của chính bộ điều phối. `threading.Semaphore` hay `asyncio.Semaphore` chỉ bảo vệ phạm vi đối tượng trong tiến trình đang chạy, không tự bảo vệ nhiều worker trên nhiều máy.

## 5. Lịch chỉ tạo cơ hội chạy, không bảo đảm không chồng lấn

Giả sử tác vụ lấy ảnh chụp trạng thái được lên lịch mỗi 5 phút, trong khi một lần có thể mất 8 phút. Lần kế tiếp đến trước khi lần trước xong là tình huống bình thường, không phải trường hợp hiếm cần bỏ qua.

Phải chọn chính sách khi lịch đến mà công việc cùng phạm vi còn chạy:

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| Bỏ lượt mới | Không tạo thêm lần chạy cho lượt đang bận | Kiểm tra trạng thái; chấp nhận bỏ một số thời điểm |
| Gộp yêu cầu | Giữ tối đa một dấu hiệu “cần chạy lại” | Chỉ cần ảnh chụp mới nhất sau khi lần hiện tại kết thúc |
| Xếp từng kỳ | Mỗi kỳ là một công việc riêng, được chạy tuần tự | Mỗi kỳ có ý nghĩa nghiệp vụ riêng và không được mất |
| Từ chối và cảnh báo | Không tiếp tục tự tích lũy, yêu cầu xử lý nguyên nhân | Thời gian chạy vượt thiết kế hoặc backlog có rủi ro |

Đối với ảnh chụp mới nhất, gộp yêu cầu thường tốt hơn giữ hàng trăm ảnh chụp đã lỗi thời. Đối với quyết toán từng kỳ, gộp có thể làm mất nghĩa vụ xử lý; phải giữ khóa của từng kỳ và có kế hoạch bắt kịp có giới hạn.

Nếu lịch cứ mỗi 5 phút tạo một công việc độc lập mất trung bình 8 phút mà chỉ có một vị trí, hệ thống nhận 12 công việc/giờ nhưng chỉ phục vụ khoảng 7,5 công việc/giờ. Khóa chống chồng lấn sẽ giữ tính tuần tự nhưng không giải quyết việc backlog tăng khoảng 4,5 công việc/giờ. Cần giảm thời gian xử lý, giảm tần suất, thay đổi chính sách gộp nếu nghiệp vụ cho phép, hoặc phân vùng công việc thực sự độc lập.

### Phân biệt ba loại khóa

```text
Khóa chống chồng lấn: snapshot:{tenant_id}
Khóa kỳ nghiệp vụ:    snapshot:{tenant_id}:{scheduled_window}
Khóa một hiệu ứng:    notification:{event_id}:{recipient_id}
```

- Khóa chống chồng lấn quyết định hai tác vụ có được chạy cùng lúc không. Nếu yêu cầu là mỗi khách hàng chỉ một tác vụ, khóa này không được chứa mã lần chạy mới ngẫu nhiên.
- Khóa kỳ nghiệp vụ nhận diện một công việc dự kiến. Cùng một kỳ được scheduler phát lại phải gặp cùng khóa, không thành công việc mới.
- Khóa hiệu ứng giúp chống tạo lại một tác động đã xảy ra, kể cả do retry hoặc do giao thông điệp lặp.

Không dùng chung một khóa mơ hồ cho cả ba mục tiêu. Một ràng buộc duy nhất trên `(job_type, tenant_id, scheduled_window)` có thể ngăn tạo trùng kỳ trong DB, nhưng các kỳ khác nhau vẫn có thể chạy song song nếu thiếu khóa chống chồng lấn theo `tenant_id`.

### Đồng hồ và nhiều scheduler

Quy định lịch theo UTC hoặc ghi rõ múi giờ nghiệp vụ, cùng cách xử lý giờ địa phương bị lặp hoặc không tồn tại khi đổi giờ mùa hè. Dùng thời gian lịch để nhận diện kỳ; dùng đồng hồ đơn điệu cho khoảng chờ và timeout trong một process. Lease phân tán cần nguồn thời gian và quy tắc hết hạn nhất quán, không dựa tùy tiện vào đồng hồ riêng của từng máy.

Giới hạn kiểu “chỉ một instance” trong một scheduler cục bộ không nhất thiết có hiệu lực khi có hai bản sao scheduler. Có thể dùng một scheduler có leader được quản lý, nhưng worker vẫn nên nhận công việc theo khóa kỳ duy nhất. Sự cố failover có thể tạo lại một lần phát ngay cả khi bình thường chỉ có một leader.

Sau thời gian ngừng dịch vụ, cần quy định có chạy bù không, tối đa bao nhiêu kỳ, kỳ nào hết hạn và sức chứa nào dành cho bù lịch. Không phát toàn bộ lịch bỏ lỡ cùng lúc mà không kiểm tra tài nguyên chung.

## 6. Quyền chạy có thời hạn và giới hạn của khóa

Một khóa không có thời hạn có thể bị kẹt sau khi worker chết. Một khóa có thời hạn lại có thể hết hạn trong khi worker cũ vẫn chạy. Vì vậy, chỉ đặt TTL dài hơn thời gian thường thấy không tạo bảo đảm tuyệt đối.

Mô hình lease thường có:

- `lock_key`: phạm vi không được chạy chồng lấn.
- `owner_id`: định danh riêng của lần nhận quyền.
- `lease_until`: thời điểm quyền hết hạn.
- `generation`: số thế hệ tăng mỗi lần quyền được nhận mới.
- Nhịp gia hạn với timeout, và quy tắc dừng nếu không còn xác nhận được quyền.

Quy tắc nhận quyền cần được thực hiện nguyên tử ở hệ thống điều phối:

```text
NHẬN QUYỀN(lock_key):
    Nếu không có chủ còn hiệu lực:
        ghi owner_id mới, lease_until mới, generation mới
        trả về quyền đã nhận
    Ngược lại:
        trả về BUSY

GIA HẠN(lock_key, owner_id, generation):
    Chỉ cập nhật nếu vẫn đúng chủ và đúng thế hệ còn hợp lệ

GIẢI PHÓNG(lock_key, owner_id, generation):
    Chỉ xóa/đánh dấu nhả nếu vẫn đúng chủ và đúng thế hệ
```

Đây là mô tả giao thức, không phải mã SQL dùng được ngay. Đọc thấy khóa rảnh rồi ghi khóa bằng hai thao tác không bảo vệ nhau vẫn có thể cho hai worker cùng nhận quyền. Cần transaction, cập nhật có điều kiện hoặc primitive nguyên tử tương ứng với hệ thống lưu trữ được chọn.

### Vì sao cần fencing và idempotency?

Hình dung worker A bị tạm dừng đủ lâu để lease hết hạn. Worker B nhận quyền với `generation = 18`. Sau đó A tỉnh lại, vẫn tưởng mình là chủ của `generation = 17`. Nếu nơi ghi kết quả chấp nhận cả hai, vẫn có ghi chồng lấn.

Fencing nghĩa là bên nhận cập nhật cũng kiểm tra thế hệ, từ chối thao tác mang quyền cũ. Số thế hệ chỉ có tác dụng khi nơi nhận thực sự kiểm tra nó; đặt con số đó trong log không tạo bảo vệ. Cơ chế này cũng không tự dừng CPU hoặc lời gọi mạng đã bắt đầu ở worker cũ.

Với dịch vụ ngoài không hỗ trợ fencing, dùng khóa idempotency ổn định nếu dịch vụ có hỗ trợ phù hợp, ghi sổ trạng thái hiệu ứng và có bước đối soát khi kết quả không rõ. Nếu một tác động không thể làm idempotent và bên nhận không hỗ trợ kiểm tra quyền, phải chấp nhận thiết kế bảo thủ hơn hoặc cần người xử lý tình huống mơ hồ. Không tuyên bố “exactly once” chỉ vì có khóa Redis hay bảng lease.

Nếu việc ghi DB cần kéo theo phát thông điệp, mẫu transactional outbox giúp ghi ý định phát cùng giao dịch với dữ liệu nghiệp vụ. Tiến trình phát vẫn có thể gửi lại; consumer và hiệu ứng sau cùng vẫn cần chống trùng. Outbox không thay thế hạn mức đồng thời hoặc rate limit.

## 7. Retry phải nằm trong cùng ngân sách

Retry thường trở thành nguồn tải lớn nhất đúng lúc tài nguyên đang suy yếu. Mọi lần thử đều phải đi qua cùng giới hạn tài nguyên với lần đầu, kể cả tác vụ được chuyển sang hàng đợi retry riêng.

Một chính sách tối thiểu cần ghi rõ:

- Lỗi nào có thể thử lại, chẳng hạn giới hạn tốc độ tạm thời hoặc lỗi kết nối trước khi biết kết quả.
- Lỗi nào không tự thử lại, chẳng hạn dữ liệu đầu vào không hợp lệ.
- Số lần thử tối đa và tổng thời gian sống của công việc.
- Khoảng chờ tăng dần, trần khoảng chờ và độ ngẫu nhiên để tránh nhiều worker thức cùng lúc.
- Thời điểm được phép thử lại do phía dịch vụ yêu cầu, nếu có, và thời hạn nghiệp vụ còn lại.
- Trạng thái cuối cùng cùng nơi theo dõi khi hết ngân sách thử lại.

Timeout không chứng minh thao tác chưa xảy ra. Có thể dịch vụ đã thực hiện xong nhưng phản hồi bị mất. Dùng lại khóa idempotency của **cùng hiệu ứng** khi thử lại; tạo khóa ngẫu nhiên mới mỗi lần sẽ phá khả năng chống trùng.

Khi chưa đủ quyền thực thi, không nên nhận rồi đẩy lại ngay trong vòng lặp nóng. Hãy dùng thời điểm đủ điều kiện chạy lại và cơ chế chờ có giới hạn. Những công việc đã hết hạn cần được đánh dấu bỏ rõ lý do, không tiếp tục tranh ngân sách với công việc mới.

Với sự cố kéo dài, có thể tạm dừng nhận thêm công việc liên quan hoặc mở mạch ngắt. Vẫn cần giữ số yêu cầu thăm dò khôi phục nhỏ và có giới hạn. Việc chuyển đường gọi sang endpoint hay tài khoản khác không phải cách hợp lệ để né hạn mức đã thỏa thuận.

## 8. Sản phẩm mẫu: mô hình Python thuần để đọc và kiểm tra kế hoạch

**Kịch bản đầu-cuối:** Một ứng dụng giả lập phục vụ báo cáo, đồng bộ và thông báo với ngân sách DB 20, trần API 6, bucket ban đầu 3 token và tốc độ nạp 1,5 token/giây. Đầu vào là chuỗi yêu cầu nhận/nhả quyền trong mã, tại các mốc thời gian ảo 0 và 1 giây; đầu ra là mã quyết định cùng các bộ đếm sau mỗi bước. Sản phẩm là một chương trình Python 3.9 trở lên, chỉ chứa dữ liệu và các phép kiểm tra trạng thái trong bộ nhớ. Chỉ đọc, lần theo trạng thái và đối chiếu các giá trị dự kiến; không chạy chương trình hay biến nó thành công cụ điều phối thật trong phạm vi bài này.


Ví dụ dưới đây cố ý không thực thi tác vụ thật. Nó chỉ cho thấy bốn quyết định: chặn trùng khóa đang chạy, giới hạn từng hàng đợi, đặt ngân sách DB và dùng chung hạn mức API. Thời gian `now` là số giây giả lập truyền vào, không có `sleep`, thread hay kết nối ngoài.

Trong mô hình, ngân sách DB được **giữ chỗ** suốt vòng đời tác vụ. Điều đó bảo thủ hơn giữ kết nối thật và không có nghĩa là nên mở kết nối DB suốt thời gian gọi API. Mỗi công việc loại API chỉ đại diện cho đúng một lần gọi; một tác vụ thật có nhiều lần gọi hoặc có retry phải xin token cho từng lần bắt đầu gọi.

```python
from dataclasses import dataclass, field


CAPS = {"reports": 4, "sync": 4, "notifications": 2}
DB_COST = {"reports": 2, "sync": 1, "notifications": 1}
API_QUEUES = {"sync", "notifications"}


@dataclass
class OfflineGate:
    db_limit: int = 20
    api_limit: int = 6
    bucket_capacity: float = 3.0
    refill_per_second: float = 1.5
    tokens: float = 3.0
    last_time: float = 0.0
    running: dict[str, str] = field(default_factory=dict)
    used: dict[str, int] = field(
        default_factory=lambda: {queue: 0 for queue in CAPS}
    )
    db_reserved: int = 0
    api_active: int = 0

    def reserve(self, queue: str, lock_key: str, now: float) -> str:
        if queue not in CAPS:
            raise ValueError("unknown queue")
        if now < self.last_time:
            raise ValueError("simulated time must not move backwards")

        elapsed = now - self.last_time
        self.tokens = min(
            self.bucket_capacity,
            self.tokens + elapsed * self.refill_per_second,
        )
        self.last_time = now
        uses_api = queue in API_QUEUES

        # Tất cả kiểm tra xong mới nhận thêm ngân sách.
        if lock_key in self.running:
            return "BUSY_SAME_KEY"
        if self.used[queue] >= CAPS[queue]:
            return "QUEUE_LIMIT"
        if self.db_reserved + DB_COST[queue] > self.db_limit:
            return "DB_LIMIT"
        if uses_api and self.api_active >= self.api_limit:
            return "API_CONCURRENCY_LIMIT"
        if uses_api and self.tokens < 1.0:
            return "RATE_LIMIT"

        self.running[lock_key] = queue
        self.used[queue] += 1
        self.db_reserved += DB_COST[queue]
        if uses_api:
            self.api_active += 1
            self.tokens -= 1.0
        return "ACCEPTED"

    def release(self, lock_key: str) -> None:
        # pop làm lộ lỗi nhả hai lần thay vì âm thầm đếm sai.
        queue = self.running.pop(lock_key)
        self.used[queue] -= 1
        self.db_reserved -= DB_COST[queue]
        if queue in API_QUEUES:
            self.api_active -= 1
        # Không hoàn token tốc độ.


gate = OfflineGate()
assert gate.reserve("reports", "snapshot:tenant-a", 0.0) == "ACCEPTED"
assert gate.reserve("reports", "snapshot:tenant-a", 0.0) == "BUSY_SAME_KEY"
assert gate.reserve("sync", "sync:a", 0.0) == "ACCEPTED"
assert gate.reserve("sync", "sync:b", 0.0) == "ACCEPTED"
assert gate.reserve("notifications", "notice:a", 0.0) == "ACCEPTED"
assert gate.reserve("sync", "sync:c", 0.0) == "RATE_LIMIT"

gate.release("sync:a")
# Một giây giả lập bổ sung 1,5 token; nhả chỗ không hoàn token.
assert gate.reserve("sync", "sync:c", 1.0) == "ACCEPTED"
assert gate.reserve("reports", "snapshot:tenant-b", 1.0) == "ACCEPTED"
assert gate.db_reserved == 7
assert gate.api_active == 3
assert len(gate.running) == 5

# Dọn hữu hạn trạng thái minh họa, không gửi hay chạy công việc nào.
for key in list(gate.running):
    gate.release(key)
assert gate.db_reserved == 0
assert gate.api_active == 0
assert all(count == 0 for count in gate.used.values())
```

Tại thời điểm giả lập một giây, hai báo cáo giữ `2 × 2 = 4` đơn vị DB; hai đồng bộ giữ 2 và một thông báo giữ 1, tổng 7. Có ba công việc dùng API còn hoạt động. Token còn lại là 0,5, không quay về 3 khi nhả chỗ.



### Đầu ra dự kiến và phân tích thiết kế

| Mốc trong chuỗi đầu vào | Quyết định hoặc trạng thái đầu ra |
| --- | --- |
| Báo cáo đầu tiên, rồi cùng khóa `snapshot:tenant-a` | `ACCEPTED`, sau đó `BUSY_SAME_KEY`; lần thứ hai không chiếm thêm vị trí |
| Ba công việc API đầu tiên ở giây 0 | Đều `ACCEPTED`, dùng hết 3 token ban đầu |
| Yêu cầu `sync:c` tiếp theo ở giây 0 | `RATE_LIMIT`; chưa được thêm vào `running` |
| Nhả `sync:a`, rồi nhận `sync:c` ở giây 1 | Nhận thành công sau khi thời gian ảo bổ sung token |
| Nhận thêm báo cáo `snapshot:tenant-b` | DB giữ chỗ bằng 7, API đang hoạt động bằng 3, có 5 khóa đang chạy |
| Nhả lần lượt các khóa còn lại | DB và API về 0, mọi hàng đợi dùng 0 vị trí; token không được hoàn |

Ba lựa chọn thiết kế cần giữ khi đọc sản phẩm:

1. **Một ngân sách dùng chung:** `sync` và `notifications` cùng dùng `api_active` và `tokens`, tránh mỗi hàng đợi tự nhận toàn bộ hạn mức. Ngân sách DB cũng cộng theo chi phí từng loại thay vì chỉ đếm tổng số tác vụ.
2. **Tách quyền đồng thời khỏi token tốc độ:** nhả công việc giảm số đang hoạt động nhưng không trả token của lần bắt đầu gọi đã được tính. Mô hình gộp việc giữ chỗ và tiêu token vào `reserve`; hệ thống thật phải xin token sát từng lần bắt đầu gọi, không dùng một token cho toàn bộ tác vụ nhiều lời gọi.
3. **Chỉ cấp vị trí khi mọi kiểm tra đều đạt:** trùng khóa hoặc hết token trả mã từ chối rõ ràng, không tăng dở dang các bộ đếm vị trí. Khóa ổn định chặn trùng phạm vi trong mô hình, không thay thế sổ chống trùng hiệu ứng lâu dài.

Nhánh biên đã có trong chuỗi là trùng khóa và cạn token. Ngoài ra, thời gian ảo đi lùi gây `ValueError`; nhả một khóa không tồn tại gây `KeyError` để lộ lỗi quản lý vòng đời. Khi gặp từ chối vì thiếu tài nguyên, bên gọi chỉ ghi nhận lý do và thời điểm đủ điều kiện tiếp theo, không lặp nhận quyền ngay tại cùng mốc thời gian.

### Những gì ví dụ không bảo đảm

- Không an toàn khi nhiều thread hoặc process cùng sửa trạng thái. Các phép kiểm tra rồi cập nhật ở đây chỉ đúng với chuỗi lời gọi tuần tự trong một bộ nhớ.
- Không có lưu bền, lease, phục hồi process chết, fencing, deadline hay cơ chế xác nhận thông điệp.
- Không tích hợp scheduler hoặc hàng đợi; `ACCEPTED` chỉ nghĩa là mô hình đã giữ chỗ, không nghĩa là một tác vụ đã hoàn thành.
- `api_active` ở đây đếm công việc giả lập có một lời gọi, không đo socket hay yêu cầu HTTP thật.
- Không mô phỏng độ trễ DB, khóa hàng, sự khác nhau giữa truy vấn đọc và ghi hoặc tải của web/API.

Khi thay bằng bộ điều phối dùng chung, các kiểm tra và việc cấp quyền cần có tính nguyên tử tương đương trên toàn cụm. Không chép lớp này vào từng worker rồi coi đó là giới hạn toàn hệ thống.

## 9. Quan sát để biết giới hạn có đang bảo vệ đúng thứ không

Theo dõi theo từng hàng đợi và từng nhóm tài nguyên, không chỉ tổng số tác vụ thành công:

| Tín hiệu | Cách diễn giải cần kiểm tra |
| --- | --- |
| Tuổi của công việc chờ lâu nhất | Phát hiện chậm thật; hàng ngắn vẫn có thể chứa một công việc bị bỏ đói |
| Tốc độ nhận mới và hoàn tất | Nhận lớn hơn hoàn tất kéo dài báo hiệu backlog không ổn định |
| Thời gian chờ quyền và lý do bị chặn | Phân biệt thiếu vị trí worker, thiếu DB, thiếu API hay trùng khóa |
| Thời gian chạy p50/p95/p99 | Nhận diện đuôi dài làm mất chỗ và tăng nguy cơ lease hết hạn |
| DB đang mở/đang dùng, thời gian chờ pool | Phân biệt pool cục bộ quá nhỏ với cơ sở dữ liệu đã đầy |
| Thời gian giao dịch, chờ khóa, truy vấn chậm | Kết nối còn trống không có nghĩa DB còn đủ sức xử lý |
| API đang xử lý, tốc độ bắt đầu, lỗi hạn mức | Kiểm tra cả đồng thời và tốc độ, kể cả các lần thử lại |
| Số lượt lịch bị bỏ/gộp/chạy bù | Kiểm tra chính sách lịch có còn đáp ứng nhu cầu nghiệp vụ |
| Mất lease, gia hạn lỗi, ghi bị fencing từ chối | Phát hiện quyền chạy không ổn định hoặc worker cũ còn hoạt động |
| Tác vụ hết hạn và hết số lần thử | Không để công việc bị mất khỏi góc nhìn vận hành |

Ngưỡng cảnh báo nên gắn với mục tiêu người dùng, ví dụ công việc cần bắt đầu trong thời hạn nào, thay vì chỉ cảnh báo khi độ sâu vượt một con số tùy ý. Với nhiều khách hàng, ưu tiên metric tổng hợp theo nhóm có số lượng giới hạn; dùng log/tracing có kiểm soát truy cập để tra một công việc cụ thể. Không đưa token, thông tin xác thực hay dữ liệu nhạy cảm vào nhãn metric.

Khi backlog tăng, xác định tài nguyên đang chặn trước khi tăng worker. Nếu DB đã chờ khóa cao, thêm consumer có thể chỉ tạo thêm tranh chấp. Nếu còn sức chứa DB nhưng API đang bị giới hạn tốc độ, tăng concurrency API cũng không tăng thông lượng cho phép.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Thêm bản sao worker nhưng giữ nguyên mọi trần cục bộ | Mỗi bản sao tự có ngân sách, làm nhân đôi đồng thời và pool | Áp trần toàn cụm hoặc chia ngân sách cố định giữa các bản sao; ví dụ hai nhóm không được cùng nhận 14 kết nối khi tổng chỉ được cấp 20 |
| Tăng worker khi API chậm, vẫn giữ giao dịch DB trong lúc chờ | Yêu cầu treo chiếm vị trí và kéo theo kết nối DB bị giữ lâu | Đặt timeout hữu hạn và trần yêu cầu đang xử lý; đóng giao dịch trước bước chờ mạng |
| Retry ngay sau mỗi lần bị giới hạn, dùng bộ đếm riêng | Các lần thử lại cùng thức dậy và đi vòng qua hạn mức chung | Cho retry dùng cùng token, chờ tăng dần có độ ngẫu nhiên và giới hạn số lần thử |
| Worker chết sau hiệu ứng nhưng lần phát lại dùng khóa mới | Thông điệp được xử lý lại mà bên nhận không nhận ra cùng hiệu ứng | Giữ khóa hiệu ứng ổn định qua retry, ghi sổ trạng thái và đối soát nếu kết quả mơ hồ |
| Coi TTL của lease là đủ, worker cũ vẫn ghi sau khi mất quyền | Hai chủ có thể cùng hoạt động vì TTL không dừng process cũ | Kiểm tra quyền, áp fencing nguyên tử tại bên ghi và chống trùng hiệu ứng ở nơi hỗ trợ |
| Phát bù mọi kỳ ngay khi scheduler khởi động lại | Công việc bỏ lỡ dồn thành một đợt vượt ngân sách DB/API | Giới hạn số kỳ chạy bù, bỏ kỳ hết hạn hoặc gộp khi nghiệp vụ cho phép |
| Chỉ tách tên hàng đợi nhưng vẫn để việc nặng chiếm mọi vị trí | Không có sức chứa được bảo vệ nên công việc ngắn bị bỏ đói | Dành vị trí riêng, định tuyến phía tin cậy và áp hạn mức công bằng |
| Bộ điều phối ngừng hoạt động thì tự chuyển sang bộ đếm từng worker | Mỗi worker coi mình còn ngân sách nên mất bảo vệ toàn cụm | Tạm không nhận thêm việc liên quan; chỉ mở lại sau khi khôi phục được quyền kiểm soát dùng chung |

Việc kiểm thử những tình huống này bắt đầu bằng mô hình hữu hạn và bộ thay thế giả lập: thời gian ảo, kho khóa giả lập, phản hồi API định sẵn. Một kiểm thử đơn vị của bộ điều phối không chứng minh giao thức phân tán đã đúng; cần kiểm tra riêng tính nguyên tử và hành vi lỗi trong môi trường thử nghiệm được cho phép. Không dùng ví dụ của bài làm công cụ bắn tải vào cơ sở dữ liệu hoặc dịch vụ thật.

## Bài thực hành

Sáu bài dưới đây độc lập, tăng dần từ tính ngân sách đến thiết kế phục hồi và tích hợp. Chỉ lập bảng, tính tay hoặc viết phương án; không gọi dịch vụ, phát thông điệp hay chạy mã minh họa.

1. **Ngân sách DB:** Cho `D = 60`, `R = 8`, `W = 24`, `O = 8`. Ba hàng đợi có cặp `(đồng thời, kết nối/tác vụ)` lần lượt là `reports=(4,2)`, `sync=(4,1)`, `notifications=(2,1)`. Tính ngân sách nền, tổng nhu cầu bảo thủ, số còn lại và kết luận đạt hay vượt; nêu một kiểm tra bổ sung về pool.
2. **Mở rộng bản sao:** Tổng ngân sách nền là 20 kết nối. Mỗi nhóm dự kiến có `reports=(4,2)`, `sync=(4,1)`, `notifications=(2,1)` và định tạo hai nhóm giống nhau. Tính tổng nhu cầu, số vượt ngân sách, rồi đề xuất một bảng trần chia cho hai nhóm mà tổng không quá 20. Chưa cần mô phỏng autoscaler hoặc DB thật.
3. **Tách tốc độ và đồng thời:** Một API giả lập có trần 6 yêu cầu đang xử lý, thời gian trung bình 0,4 giây và ngân sách dài hạn 90 lần bắt đầu/phút. Tính thông lượng lý tưởng theo trần đồng thời mỗi phút, tỷ lệ so với ngân sách tốc độ và ghi rõ hai giới hạn cần áp đồng thời. Không đo tải để suy ra số liệu mới.
4. **Lịch bị chậm:** Một công việc chạy mỗi 5 phút, mất trung bình 8 phút và chỉ được chạy một lần tại một thời điểm. Tính tốc độ đến, năng lực phục vụ và mức tăng backlog xấp xỉ mỗi giờ. Viết hai quyết định riêng cho nghiệp vụ bắt buộc giữ mọi kỳ và nghiệp vụ chỉ cần ảnh chụp mới nhất; không dùng gộp để bỏ kỳ của nghiệp vụ thứ nhất.
5. **Mất quyền giữa chừng:** Worker A mang thế hệ 17 hết lease; B nhận thế hệ 18, sau đó A tỉnh lại. Bên ghi DB có thể kiểm tra quyền nguyên tử, còn dịch vụ ngoài không hỗ trợ fencing. Viết quy tắc chấp nhận/từ chối ghi DB và phương án cho hiệu ứng ngoài trong hai trường hợp có hoặc không có idempotency phù hợp. Nêu điều chưa thể bảo đảm.
6. **Ngân sách cho mọi đường gọi:** Mô hình có 3 token ban đầu; ba lần bắt đầu gọi cùng lúc đã dùng hết token, sau đó một công việc được nhả tại cùng thời điểm. Ngoài worker thường còn có retry, chạy lại thủ công, công việc định kỳ và web/API cùng tài khoản. Lập bảng quy định hoàn token hay không, cách cấp lại quyền cho lần thử tiếp theo và phạm vi dùng chung hạn mức của bốn nguồn bổ sung; chỉ ra dữ liệu cần ghi khi timeout chưa rõ kết quả.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. `B = 60 - 8 - 24 - 8 = 20`. Nhu cầu bảo thủ là `4 × 2 + 4 × 1 + 2 × 1 = 14`, còn 6 trong ngân sách nhóm nên đạt kiểm tra nhu cầu. Vẫn phải kiểm tra tổng trần pool trên mọi process, gồm khả năng mở vượt pool và kết nối nhàn rỗi; 14 không tự chứng minh DB còn đủ CPU hoặc không tranh chấp khóa.
2. Hai nhóm tạo nhu cầu `2 × 14 = 28`, vượt 20 là 8 kết nối, trước cả kiểm tra pool nhàn rỗi. Một phương án là mỗi nhóm có `reports=(2,2)`, `sync=(2,1)`, `notifications=(1,1)`: mỗi nhóm cần 7, tổng 14. Phương án này giữ nguyên tổng trần ban đầu và không tự cấp nốt 6 kết nối trống; một bộ điều phối toàn cụm với tổng trần tương đương cũng phù hợp.
3. `6 / 0,4 = 15` yêu cầu/giây, tương đương 900/phút trong điều kiện lý tưởng, gấp 10 lần 90/phút. Cần vừa trần 6 yêu cầu đang xử lý vừa điều tiết tốc độ chung 90/phút với burst phù hợp hợp đồng. Đây không phải lời hứa đạt 900/phút vì công thức chưa tính chi phí và biến động.
4. Tốc độ đến là `60 / 5 = 12` công việc/giờ; năng lực xấp xỉ `60 / 8 = 7,5` công việc/giờ; backlog tăng khoảng 4,5/giờ khi nhận mọi kỳ. Khóa chỉ giữ tuần tự nên không làm hàng ổn định. Nếu mọi kỳ bắt buộc, cần giảm thời gian xử lý, đổi chu kỳ khi nghiệp vụ cho phép hoặc phân vùng thật sự độc lập trong ngân sách. Nếu chỉ cần mới nhất, giữ tối đa một yêu cầu chạy tiếp bằng gộp giúp tránh tích lũy ảnh chụp đã cũ.
5. Bên ghi phải kiểm tra thế hệ hiện hành một cách nguyên tử và từ chối A mang 17 sau khi quyền đã chuyển sang 18; không được chỉ ghi thế hệ vào log. Với dịch vụ ngoài có idempotency phù hợp, giữ cùng khóa hiệu ứng qua mọi lần thử và lưu trạng thái để đối soát. Nếu không có hỗ trợ đó, cần phương án bảo thủ và xử lý kết quả mơ hồ, có thể phải can thiệp thủ công. Fencing tại DB không tự dừng lời gọi đã bắt đầu hoặc bảo đảm hiệu ứng ngoài chỉ xảy ra một lần.
6. Bảng quyết định có thể trình bày như sau:

   | Nguồn hoặc sự kiện | Quy tắc | Lý do |
   | --- | --- | --- |
   | Nhả công việc sau lần bắt đầu đã tính | Giảm số đang hoạt động, không hoàn token | Đích có thể đã nhận và tính hạn mức |
   | Retry | Xin lại quyền đồng thời và token ở lần bắt đầu mới | Lần thử lại vẫn tạo tải thật |
   | Chạy lại thủ công | Đi qua cùng bộ điều tiết | Thao tác thủ công không tạo ngân sách mới |
   | Công việc định kỳ | Tính vào cùng phạm vi tài khoản/endpoint | Nguồn từ scheduler vẫn tiêu thụ cùng dịch vụ |
   | Web/API | Dùng chung hạn mức hoặc được chia phần riêng với tổng không vượt trần | Không được mỗi bên tự nhận toàn bộ ngân sách |

   Khi timeout chưa rõ kết quả, ghi mã công việc, khóa hiệu ứng ổn định, số lần thử và trạng thái chưa xác định; đối soát trước khi kết luận thất bại. Không tạo khóa hiệu ứng ngẫu nhiên mới chỉ vì thử lại, vì như vậy bên nhận không thể nhận ra cùng hiệu ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trần 5 kết nối trong một pool không có nghĩa là toàn cụm chỉ mở 5 kết nối?
2. Tách hai tên hàng đợi có tự bảo vệ công việc ngắn khỏi công việc dài không? Điều kiện nào còn thiếu?
3. Nên dùng loại thời gian nào để đặt tên kỳ lịch và loại nào để đo timeout trong một process? Vì sao không tùy tiện dùng đồng hồ từng máy để cấp lease phân tán?
4. Nếu hai worker cùng đọc thấy khóa rảnh rồi cùng ghi nhận quyền bằng hai thao tác riêng, vấn đề gì xảy ra? Chỉ thêm một semaphore cục bộ có đủ không?
5. Hàng đợi chỉ còn hai công việc nhưng một công việc đã chờ quá thời hạn nghiệp vụ. Tại sao chỉ cảnh báo theo độ sâu có thể bỏ sót vấn đề?
6. Token bucket nạp 1,5 token/giây, dung lượng 3 có tương đương giới hạn đúng 90 yêu cầu trong mọi cửa sổ trượt 60 giây không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Pool thường thuộc từng process; 4 process có trần 5 có thể mở 20 kết nối. Phải cộng trần của mọi pool và các đường kết nối khác, vì DB nhìn tổng kết nối đang mở kể cả nhàn rỗi.
2. Không. Nếu vẫn dùng chung một nhóm vị trí bị công việc dài chiếm hết thì chỉ đổi nhãn chờ. Cần dành vị trí hoặc áp hạn mức điều phối được bảo vệ cho nhóm ngắn, kèm chính sách công bằng để nhóm thấp không bị bỏ đói.
3. Dùng thời gian lịch theo UTC hoặc múi giờ nghiệp vụ đã quy định để nhận diện kỳ; dùng đồng hồ đơn điệu cho khoảng chờ và timeout trong process. Đồng hồ các máy có thể lệch hoặc điều chỉnh, nên lease cần nguồn thời gian và quy tắc hết hạn nhất quán tại hệ thống điều phối.
4. Cả hai có thể nhận cùng quyền vì thao tác đọc và ghi không nguyên tử. Cần transaction, cập nhật có điều kiện hoặc primitive nguyên tử trong hệ thống dùng chung; semaphore cục bộ chỉ điều phối những bên cùng dùng đúng đối tượng trong một process.
5. Độ sâu nhỏ không thể hiện tuổi hay hạn chót của từng công việc. Cần theo dõi tuổi công việc chờ lâu nhất, số quá hạn và thời gian chờ theo mục tiêu nghiệp vụ để thấy công việc bị bỏ đói.
6. Không. Bucket có token tích lũy cho phép burst ngắn ngoài lượng token nạp mới trong một khoảng, nên không đồng nghĩa mọi cửa sổ trượt đều bị chặn đúng 90. Phải đối chiếu cách tính hạn mức và burst của dịch vụ, không chỉ đổi 90/phút thành 1,5/giây.

</details>

## Checklist trước khi xuất bản

- [ ] Tính lại `D - R - W - O` và chứng minh tổng nhu cầu tác vụ không vượt phần được cấp.
- [ ] Cộng trần pool, khả năng mở vượt pool và kết nối không qua pool trên toàn bộ số process tối đa dự kiến.
- [ ] Ghi rõ phạm vi mỗi trần là process hay toàn cụm, kể cả khi thêm bản sao worker hoặc scheduler.
- [ ] Dành vị trí thực thi có thể kiểm chứng cho nhóm công việc cần cách ly; không chỉ tách tên hàng đợi.
- [ ] Áp riêng trần API đang xử lý và tốc độ bắt đầu theo đúng tài khoản, endpoint, cửa sổ và burst.
- [ ] Cho retry, chạy lại thủ công, lịch và web/API cùng tuân thủ tổng ngân sách; đặt giới hạn thử lại và thời hạn.
- [ ] Quy định chính sách bỏ, gộp hoặc giữ từng kỳ; giới hạn chạy bù và không làm mất kỳ bắt buộc.
- [ ] Tách khóa không chồng lấn, khóa kỳ và khóa hiệu ứng; mô tả nhận, gia hạn, nhả quyền có kiểm tra chủ.
- [ ] Chỉ ghi khi quyền còn hợp lệ, xác định nơi kiểm tra fencing và cách đối soát hiệu ứng ngoài chưa rõ kết quả.
- [ ] Không giữ giao dịch DB khi chờ mạng, token hoặc lịch thử lại; mọi bước chờ có timeout và nhả quyền khi lỗi.
- [ ] Có tín hiệu tuổi chờ, lý do bị chặn, mất lease và số quá hạn; dùng bộ điều phối lỗi thì không âm thầm bỏ bảo vệ.
- [ ] Giữ ví dụ ở mô hình hữu hạn với thời gian ảo và đầu ra dự kiến; không chạy bài, kết nối DB/API hay phát tác vụ thật.

## Kết luận

Thiết kế tác vụ nền an toàn bắt đầu từ sức chứa thấp nhất trong chuỗi, không phải từ mong muốn xử lý hàng đợi nhanh hơn. Hãy dành ngân sách cho web/API và dự phòng, tách công việc cần cách ly, phân biệt giới hạn đồng thời với giới hạn tốc độ, và quy định rõ khi lịch đến trong lúc công việc cũ chưa xong. Khóa, lease, fencing và idempotency giải quyết những vấn đề khác nhau; kết hợp đúng chúng mới giúp ứng dụng Python vừa tiếp tục phục vụ người dùng vừa xử lý nền có kiểm soát.

## Tài liệu tham khảo

- [Celery: Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html) — Tra cứu giới hạn tốc độ theo worker, retry, timeout và các lưu ý khi thiết kế tác vụ; dùng để phân biệt hạn mức cục bộ với ngân sách toàn cụm.
- [Celery: Periodic Tasks](https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html) — Tra cứu tổ chức scheduler, múi giờ và cảnh báo tác vụ định kỳ có thể chồng lấn, từ đó chọn chính sách khóa và chạy bù phù hợp.
- [SQLAlchemy: Connection Pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html) — Tra cứu `pool_size`, `max_overflow` và lưu ý về pool với nhiều process để lập tổng ngân sách kết nối thay vì chỉ nhìn số tác vụ.
