# Đặt ngưỡng độ trễ, thông lượng, tỷ lệ lỗi, bộ nhớ, thời gian phục hồi và mất dữ liệu cho phép

> **Trọng tâm bài học:** Chuyển yêu cầu chất lượng của ứng dụng Python thành ngưỡng có phạm vi, đơn vị, cửa sổ và bằng chứng đối chiếu rõ ràng. **Nguyên tắc cốt lõi:** Đánh giá từng ngưỡng độc lập trên đúng tập dữ liệu; một chỉ số đạt không bù cho chỉ số không đạt hoặc thiếu bằng chứng.

## Mục tiêu học tập

- Viết rõ đối tượng, đơn vị, điểm bắt đầu/kết thúc và cửa sổ đánh giá của từng chỉ số.
- Tính phân vị độ trễ, thông lượng hữu ích, tỷ lệ lỗi và mức bộ nhớ lớn nhất trong dữ liệu đã cho.
- Phân biệt mục tiêu RTO/RPO với thời gian và khoảng lùi dữ liệu tính được từ một kịch bản.
- Giải thích vì sao một chỉ số đạt không bù được cho chỉ số khác không đạt.
- Nêu giới hạn bằng chứng, thay vì biến một mẫu nhỏ thành lời bảo đảm cho hệ thống thật.

Một ứng dụng Python có thể trả đúng kết quả nhưng vẫn không dùng được: người dùng chờ quá lâu, tác vụ hoàn tất quá ít, tiến trình hết bộ nhớ hoặc dữ liệu sau sự cố lùi quá xa. Trong đồ án ứng dụng tổng hợp, cần chuyển những yêu cầu như “nhanh”, “ổn định” và “có sao lưu” thành các điều kiện có thể tính toán và đối chiếu.

Bài này xây dựng một bản yêu cầu định lượng cho ứng dụng Python, từ API qua WSGI hoặc ASGI đến cơ sở dữ liệu và tác vụ nền. Phạm vi thực hành chỉ gồm **bản ghi tổng hợp cố định và diễn tập phục hồi trên giấy**. Không có yêu cầu dựng máy chủ, phát sinh lưu lượng, gọi dịch vụ, chạy chương trình, thử tải, tạo sự cố hay khôi phục dữ liệu thật.

## 1. Chọn hành trình cần bảo vệ trước khi chọn con số

Tình huống xuyên suốt là **Sổ việc Nhóm Mộc**, ứng dụng quản lý công việc nội bộ hư cấu do nhóm đồ án sở hữu. Ứng dụng không xử lý thanh toán, dữ liệu y tế hay chức năng an toàn thiết yếu.

Thiết kế trên giấy gồm:

```text
Giao diện / CLI của nhóm
          |
          v
Biên tiếp nhận API -> ứng dụng Python -> PostgreSQL
                             |
                             v
                    tác vụ xuất báo cáo nền
```

Sơ đồ sau mô tả luồng quyết định khi đọc hồ sơ, không phải luồng thực thi hay thao tác lên dịch vụ:

```mermaid
flowchart TD
    A["Chốt hành trình xem và lưu công việc"] --> B["Ghi ngưỡng và hợp đồng đo"]
    B --> C["Đọc bộ bản ghi tổng hợp cố định"]
    C --> D{"Đủ dữ kiện trong phạm vi cần tính?"}
    D -->|Có| E["Tính độ trễ, lỗi, thông lượng, bộ nhớ hoặc phục hồi"]
    D -->|Không| F["Ghi chưa đủ bằng chứng và phần dữ liệu thiếu"]
    E --> G["So sánh độc lập từng ngưỡng"]
    G --> H["Lập bảng kết luận và giới hạn bằng chứng"]
    F --> H
    H --> I["Ghi quyết định rà soát trên giấy"]
```

Các giả định của tình huống:

- Hành trình trọng tâm là xem danh sách và lưu thay đổi một công việc.
- Một lần lưu chỉ được coi là thành công khi dữ liệu đã commit và ứng dụng xác nhận thành công theo hợp đồng đã định.
- API nằm trong một container giả định có hai tiến trình worker; cơ sở dữ liệu và worker xuất báo cáo nằm ngoài container đó.
- Báo cáo là kết quả có thể tái tạo từ dữ liệu gốc. Một phản hồi “đã nhận yêu cầu xuất” chưa có nghĩa báo cáo đã hoàn tất.
- Nhóm chấp nhận gián đoạn tối đa 30 phút và khoảng lùi dữ liệu tối đa 5 phút cho kịch bản mất nơi lưu dữ liệu chính. Đây là giả định nghiệp vụ của bài, không phải chuẩn chung cho ứng dụng Python.
- Toàn bộ số liệu phía dưới được tác giả tạo để học cách tính. Không số nào là kết quả đo từ dịch vụ đang chạy.

Không gộp tất cả công việc vào một ngưỡng “API nhanh”. Một trang danh sách, thao tác lưu và tác vụ xuất báo cáo có điểm kết thúc khác nhau. Với ứng dụng CLI chạy cục bộ, thời gian khởi động và hoàn tất lệnh có thể là chỉ số trọng tâm; với dịch vụ web, hàng chờ trước worker và thời gian chờ cơ sở dữ liệu cũng có thể ảnh hưởng hành trình.

**Câu hỏi để xác định phạm vi:** Nếu chỉ số này đạt, người dùng đã làm xong việc họ cần chưa? Nếu câu trả lời là chưa, điểm kết thúc đang quá sớm hoặc đang thiếu một chỉ số.

## 2. Phân biệt chỉ số, mục tiêu và giới hạn tài nguyên

**SLI** là chỉ số mô tả chất lượng dịch vụ; **SLO** là mức mục tiêu đặt lên chỉ số đó trong một khoảng thời gian. **SLA** là thỏa thuận có hệ quả cụ thể khi không đáp ứng cam kết. Đồ án này lập mục tiêu nội bộ, không tự tạo SLA với người dùng. Cách phân biệt này dựa trên [Google SRE: Service Level Objectives](https://sre.google/sre-book/service-level-objectives/).

Ví dụ trong tình huống:

| Loại | Cách viết | Ý nghĩa |
|---|---|---|
| SLI độ trễ | Tỷ lệ thao tác đúng và hoàn tất trong 300 ms | Kết quả tính từ các sự kiện đủ điều kiện |
| SLO dự kiến | Ít nhất 99% thao tác đủ điều kiện đúng và hoàn tất trong 300 ms, xét 30 ngày trượt | Mong muốn về chất lượng, chưa được dữ liệu bài này chứng minh |
| Ngưỡng phân vị tham chiếu | p95 không quá 300 ms; p99 không quá 1.000 ms | Hai góc nhìn bổ sung về phân bố độ trễ |
| Mục tiêu thông lượng | Ít nhất 2 thao tác thành công/giây trong điều kiện nhu cầu đã nêu | Không có nghĩa phải tạo thêm thao tác khi không có nhu cầu |
| Ngân sách bộ nhớ | Không quá 384 MiB cho container API | Ngưỡng thiết kế có khoảng dự phòng |
| Giới hạn bộ nhớ giả định | 512 MiB cho container API | Trần tài nguyên, không phải lời bảo đảm ứng dụng an toàn dưới trần |
| Mục tiêu phục hồi | RTO 30 phút, RPO 5 phút cho kịch bản đã mô tả | Hai ràng buộc độc lập cho một sự cố |

Không gọi mọi con số là SLO. Bộ nhớ là ràng buộc tài nguyên trong thiết kế này; thông lượng là mục tiêu phục vụ nhu cầu; RTO/RPO áp dụng theo kịch bản sự cố. Chúng hỗ trợ chất lượng người dùng nhưng không cùng mẫu số với tỷ lệ thao tác thành công.

Mỗi ngưỡng cần một “hợp đồng đo” tối thiểu:

1. Đo hành trình nào, ở đâu, trên nhóm yêu cầu nào?
2. Đơn vị gì, công thức gì, so sánh `≤` hay `<`, `≥` hay `>`?
3. Bắt đầu và kết thúc khi nào? Có tính hàng chờ, timeout, retry không?
4. Đánh giá trong cửa sổ nào? Xử lý mẫu thiếu hoặc cửa sổ không có yêu cầu ra sao?
5. Điều kiện nào khiến dữ liệu không thể so sánh với lần trước?
6. Ai chịu trách nhiệm xem xét khi không đạt?

Một mục tiêu nên được chốt trước khi xem đáp án. Nếu thay mục tiêu sau khi thấy kết quả, cần ghi rõ đó là phiên bản yêu cầu mới, không sửa ngược kết luận cũ.

## 3. Quy ước chung cho bộ số liệu của bài

Các quy ước dưới đây thuộc tình huống Nhóm Mộc, không áp dụng mặc định cho mọi hệ thống:

- **Đơn vị sự kiện:** một lần thử thao tác API đủ điều kiện tại biên tiếp nhận. Nếu có retry, mỗi lần thử có bản ghi riêng; mức thành công của cả hành trình người dùng phải được theo dõi riêng để không che retry.
- **Đủ điều kiện:** yêu cầu hợp lệ về xác thực, quyền truy cập và dữ liệu nghiệp vụ. Yêu cầu bị từ chối đúng theo hợp đồng vì dữ liệu đầu vào không hợp lệ được báo cáo riêng, không trộn vào mẫu này.
- **Thành công:** kết quả đúng, hoàn tất theo hợp đồng. Timeout, lỗi phía máy chủ và phản hồi có nội dung sai đều không thành công, kể cả khi một trường hợp nội dung sai mang mã HTTP 2xx.
- **Độ trễ:** thời gian từ lúc biên tiếp nhận nhận thao tác đến khi nhận đầy đủ kết quả hoặc ghi nhận kết cục lỗi/timeout. Nó gồm chờ worker và cơ sở dữ liệu trong ranh giới này, không gồm thời gian giao diện hiển thị hay mạng từ thiết bị người dùng đến biên.
- **Mốc thời gian:** thời lượng được biểu diễn bằng ms hoặc giây; dòng thời gian phục hồi dùng UTC cùng một ngày hư cấu. Không trừ lẫn hai múi giờ.
- **Dữ liệu thiếu:** thiếu kết cục hoặc thiếu thời lượng không được tự đổi thành thành công hoặc thời lượng bằng 0. Kết luận là chưa đủ bằng chứng cho phần liên quan, đồng thời ghi rõ số bản ghi thiếu.
- **Mẫu số bằng 0:** tỷ lệ lỗi và phân vị được ghi “không có dữ liệu”, không phải 0% lỗi hay độ trễ 0 ms.

Trong một thiết kế đo bằng Python, `time.perf_counter_ns()` phù hợp cho việc lấy chênh lệch thời gian trong cùng ngữ cảnh đo; giá trị tuyệt đối của nó không phải thời gian UTC để so giữa các máy. Tài liệu Python mô tả bộ đếm hiệu năng và cách dùng chênh lệch giữa hai lần đọc tại [time — perf_counter](https://docs.python.org/3.13/library/time.html#time.perf_counter). Bài này không thực thi phép đo đó, chỉ sử dụng thời lượng đã cho sẵn.

Đối với dữ liệu vận hành về sau, cần thống nhất cách gán sự kiện vào cửa sổ và xử lý thao tác còn dang dở. Trong mẫu A dưới đây, giả định tất cả thao tác đều bắt đầu và có kết cục trong cửa sổ, không có thao tác tồn từ trước hoặc kéo dài sang sau. Vì thế không phát sinh sai khác giữa đếm theo lúc bắt đầu và lúc kết thúc.

## 4. Độ trễ: xem phân bố và kết quả, không chỉ xem trung bình

### 4.1. Phân vị được tính theo quy tắc nào?

Với dãy thời lượng tăng dần `x₁, x₂, ..., xₙ`, bài dùng quy tắc **nearest-rank**, đánh số từ 1:

```text
k = ceil(p × n)
phân_vị(p) = x_k
```

Trong đó `p = 0,95` cho p95; `ceil` là làm tròn lên. Đây là quy ước tính cho dữ liệu thô của bài. Một thư viện có thể dùng nội suy khác, nên báo cáo phải nêu phương pháp thay vì chỉ ghi “p95”.

p95 không phải thời gian lớn nhất và cũng không phải “mọi người dùng đều chờ không quá giá trị này”. Phải xem thêm p99, kết quả lỗi và số lượng quan sát. Với chỉ 20 quan sát, p99 theo quy tắc trên chính là giá trị lớn nhất; độ chi tiết thống kê rất thô.

Nếu dùng hệ thống histogram trong một thiết kế quan sát, phân vị có thể là ước lượng. Không lấy trung bình các p95 của nhiều worker để suy ra p95 toàn dịch vụ; cần gộp dữ liệu quan sát phù hợp hoặc cấu trúc histogram tương thích trước khi tính. Xem [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/). Phép tính trong bài dùng đủ bản ghi thô, không dùng ước lượng histogram.

### 4.2. Bộ dữ liệu A: hai mươi thao tác cố định

Cửa sổ hư cấu là `[10:00:00, 10:00:10)` UTC, dài **10 giây**. Dấu ngoặc trái đóng, ngoặc phải mở: lấy thời điểm đầu, không lấy thời điểm cuối. Có đúng 20 thao tác đủ điều kiện; 19 thành công, một timeout. Dữ liệu đã sắp theo độ trễ, không phải theo thứ tự đến:

| Bản ghi | Thời lượng (ms) | Kết cục |
|---|---:|---|
| A01 | 80 | Thành công |
| A02 | 90 | Thành công |
| A03 | 100 | Thành công |
| A04 | 110 | Thành công |
| A05 | 120 | Thành công |
| A06 | 130 | Thành công |
| A07 | 140 | Thành công |
| A08 | 150 | Thành công |
| A09 | 160 | Thành công |
| A10 | 170 | Thành công |
| A11 | 180 | Thành công |
| A12 | 190 | Thành công |
| A13 | 200 | Thành công |
| A14 | 210 | Thành công |
| A15 | 220 | Thành công |
| A16 | 230 | Thành công |
| A17 | 240 | Thành công |
| A18 | 250 | Thành công |
| A19 | 300 | Thành công |
| A20 | 9.000 | Timeout, không thành công |

Phép tính cho toàn bộ 20 thao tác:

```text
p50: ceil(0,50 × 20) = 10 -> x_10 = 170 ms
p95: ceil(0,95 × 20) = 19 -> x_19 = 300 ms
p99: ceil(0,99 × 20) = 20 -> x_20 = 9.000 ms
```

Đối chiếu riêng từng ngưỡng: p95 đạt mức `≤ 300 ms`, nhưng p99 không đạt mức `≤ 1.000 ms`. Nếu chỉ báo cáo p95, bản ghi timeout rất chậm vẫn có thể bị che khuất.

Nếu chỉ tính trên 19 thao tác thành công, p95 là quan sát thứ `ceil(0,95 × 19) = 19`, tức 300 ms. Kết quả số học trùng p95 toàn bộ ở đây không làm hai tập đo trở thành một. Báo cáo cần ghi rõ “toàn bộ thao tác” hay “chỉ thao tác thành công”.

### 4.3. Sự kiện tốt kết hợp đúng và nhanh

Để tránh việc lỗi trả nhanh làm đẹp độ trễ, Nhóm Mộc còn định nghĩa:

```text
sự kiện tốt = thành công VÀ thời lượng ≤ 300 ms
tỷ lệ tốt = số sự kiện tốt / số thao tác đủ điều kiện
```

Trong mẫu A, cả 19 thao tác thành công đều không quá 300 ms, nên tỷ lệ tốt là `19/20 = 95%`. Đây là phép tính của mẫu 10 giây, **không phải bằng chứng đạt hay không đạt mục tiêu 30 ngày của dịch vụ thật**.

Không cộng số lỗi và số chậm một cách máy móc. A20 vừa lỗi vừa chậm nhưng chỉ là một sự kiện không tốt trong phép tính hợp của hai tập. Nếu cần báo cáo nguyên nhân, có thể đếm ở cả hai nhóm chẩn đoán, nhưng tổng số sự kiện xấu phải loại trùng.

## 5. Thông lượng và tỷ lệ lỗi phải đọc cùng nhau

### 5.1. Thông lượng hoàn tất khác thông lượng hữu ích

Trong bài này:

```text
thông lượng có kết cục = số thao tác có kết cục / độ dài cửa sổ
thông lượng hữu ích = số thao tác thành công / độ dài cửa sổ
```

Với mẫu A:

- Thông lượng có kết cục: `20/10 = 2 thao tác/giây`.
- Thông lượng hữu ích: `19/10 = 1,9 thao tác/giây`.
- Mục tiêu tham chiếu: ít nhất 2 thao tác **thành công**/giây khi dữ liệu đầu vào chứa đủ 20 thao tác trong 10 giây như mẫu. Theo phép so sánh này, 1,9 chưa đạt 2.

Số lượng thao tác cao không đồng nghĩa ứng dụng phục vụ tốt nếu một phần là lỗi hoặc kết quả sai. Ngược lại, một cửa sổ chỉ có hai yêu cầu hợp lệ không thể dùng để kết luận ứng dụng không có khả năng xử lý hai yêu cầu mỗi giây.

Khi viết mục tiêu thông lượng, cần ghi kèm lớp công việc, kích thước dữ liệu, cấu hình worker, nhu cầu đầu vào và thời hạn hoàn tất. Kết quả ở một cấu hình không tự trở thành năng lực tối đa của mọi cấu hình. Bài này không tìm giới hạn chịu tải và không yêu cầu tạo nhu cầu để lấp đầy mục tiêu.

Với báo cáo nền, đơn vị có thể là “báo cáo hoàn tất/phút”, không phải “HTTP 202/phút”. Hàng đợi tăng dần trong khi API nhận việc nhanh cho thấy chỉ số tiếp nhận chưa mô tả được việc hoàn tất.

### 5.2. Tỷ lệ lỗi và ngân sách lỗi

```text
tỷ lệ lỗi = số thao tác không thành công / số thao tác đủ điều kiện × 100%
```

Mẫu A có `1/20 × 100% = 5%`, không đạt ngưỡng tham chiếu `≤ 1%`. Không loại A20 vì nó không có phản hồi thành công hoặc vì thời gian chờ kết thúc ở biên tiếp nhận thay vì trong ứng dụng.

Ngân sách lỗi của SLO thành công là phần bù của mục tiêu thành công. Nó giúp gắn mức chất lượng với quyết định ưu tiên công việc, chứ không phải hạn mức cố ý gây lỗi. Xem [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

Ví dụ số học độc lập: nếu một cửa sổ giả định có đúng 200 thao tác đủ điều kiện và mục tiêu thành công ít nhất 99%, số lỗi tối đa thỏa bất đẳng thức là:

```text
lỗi / 200 ≤ 0,01
lỗi ≤ 2
```

Với chính mẫu A gồm 20 thao tác, `lỗi ≤ 0,2`; số lỗi nguyên lớn nhất được phép là **0**, không phải 1. Một lỗi đã tương đương 5%. Không làm tròn tỷ lệ lỗi 5% xuống để gọi là đạt 1%, cũng không làm tròn số lỗi được phép từ 0,2 lên 1.

Không lấy trung bình không trọng số của phần trăm lỗi từ các nhóm khác cỡ mẫu. Ví dụ hai nhóm hư cấu có `1/20` và `0/80` lỗi: tỷ lệ gộp là `1/100 = 1%`, không phải `(5% + 0%)/2 = 2,5%`. Hai nhóm này chỉ minh họa phép gộp, không phải bổ sung 80 bản ghi vào mẫu A.

### 5.3. Cửa sổ ngắn và mục tiêu dài hạn

Mẫu ngắn hữu ích để kiểm tra cách tính nhưng không đại diện mọi thời điểm. Trong bản thiết kế Nhóm Mộc:

- Bản theo dõi dài hạn dự kiến dùng cửa sổ 30 ngày trượt cho tỷ lệ đúng-và-nhanh và tỷ lệ lỗi.
- Các cửa sổ ngắn là góc nhìn chẩn đoán riêng; một điểm ngắn vượt ngưỡng không tự xác định kết quả cả 30 ngày.
- Nếu không có đủ dữ liệu 30 ngày, kết luận dài hạn là “chưa đủ bằng chứng”, không tự giả định các ngày còn lại đều tốt.
- Tỷ lệ đạt 99% theo yêu cầu không có nghĩa 99% thời gian hoạt động. Hai mẫu số khác nhau; lúc dịch vụ không nhận được yêu cầu, nguồn đếm tại ứng dụng có thể không nhìn thấy toàn bộ ảnh hưởng.

Bản đặc tả cần ghi giới hạn phạm vi quan sát này. Không suy ra độ sẵn sàng toàn hành trình chỉ từ các yêu cầu đã vào được worker Python.

## 6. Bộ nhớ: đặt ngân sách theo đúng phạm vi được cấp phát

### 6.1. Chọn một đại lượng nhất quán

Bài chọn **bộ nhớ được hạch toán cho cgroup v2 của container API**, bao gồm các worker và tiến trình phụ nằm trong cùng cgroup. `memory.current` trong tài liệu Linux chỉ mức dùng hiện tại của cgroup và các cgroup con. Xem [Linux kernel: Memory interface files](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-interface-files). Các con số dưới đây là dữ liệu hư cấu theo phạm vi đó, không phải số được đọc từ máy.

Phạm vi này không gồm PostgreSQL và worker báo cáo riêng. Không cộng bộ nhớ ở container cơ sở dữ liệu vào cùng tử số rồi so với giới hạn riêng của API; nếu lập ngân sách toàn hệ thống, phải lập một bảng tổng khác với giới hạn tương ứng.

Các bẫy thường gặp trong ứng dụng Python:

- Bộ nhớ một worker không phải bộ nhớ tất cả worker.
- Tổng RSS từng tiến trình có thể tính trùng trang dùng chung; không mặc định tổng đó bằng số được hạch toán cho container.
- Lấy giá trị lớn nhất của từng worker ở các thời điểm khác nhau rồi cộng lại không tạo ra một đỉnh đồng thời thực tế.
- MB và MiB khác nhau. Bài dùng `1 MiB = 1.048.576 byte` và giữ cùng đơn vị khi so sánh.

`tracemalloc` theo dõi các khối bộ nhớ được cấp phát mà nó truy vết, có giá trị hiện tại và đỉnh. Nó không thay thế phép đo toàn bộ bộ nhớ của container, cũng không mặc định bao phủ mọi cấp phát native. Đây là công cụ phân tích bổ sung, không phải một mẫu số khác cho cùng ngưỡng. Xem [Python: tracemalloc](https://docs.python.org/3.13/library/tracemalloc.html).

### 6.2. Tính ngân sách và đối chiếu chuỗi quan sát B

Giả định giới hạn container là **512 MiB**. Nhóm dành 25% giới hạn làm khoảng dự phòng thiết kế:

```text
ngân sách thiết kế = 512 × 0,75 = 384 MiB
khoảng dự phòng dự kiến = 512 − 384 = 128 MiB
```

25% là lựa chọn của tình huống, không phải quy tắc an toàn chung. Còn dư bộ nhớ không bảo đảm không có lỗi cấp phát, không có đỉnh ngắn hay không có vấn đề bộ nhớ ở phạm vi máy chủ.

Bộ dữ liệu B độc lập với A:

| Mốc tương đối | Bộ nhớ container API (MiB) |
|---|---:|
| 0 giây | 220 |
| 2 giây | 260 |
| 4 giây | 410 |
| 6 giây | 280 |
| 8 giây | 250 |
| 10 giây | 230 |

Từ sáu quan sát đã cho:

```text
lớn nhất quan sát được = 410 MiB
trung bình số học các mẫu = (220 + 260 + 410 + 280 + 250 + 230) / 6
                         = 275 MiB
vượt ngân sách thiết kế = 410 − 384 = 26 MiB
khoảng cách tới giới hạn tại mẫu cao nhất = 512 − 410 = 102 MiB
```

Mức trung bình thấp hơn ngân sách không bù được quan sát 410 MiB. Vì thế **không đạt ngân sách thiết kế trên dữ liệu B**, dù chưa có mẫu nào chạm 512 MiB. Sáu mẫu cũng không chứng minh bộ nhớ giữa các mốc luôn dưới 512 MiB; chỉ được gọi 410 MiB là lớn nhất **quan sát được**.

Chuỗi tăng rồi giảm này chưa đủ để kết luận rò rỉ bộ nhớ. Một báo cáo tốt phân biệt “vượt ngân sách”, “có xu hướng tăng” và “đã chứng minh nguyên nhân rò rỉ”. Bài chỉ yêu cầu kết luận đầu tiên.

## 7. RTO và RPO: hai trục thời gian khác nhau

**Recovery Time Objective (RTO)** là mục tiêu tối đa cho thời gian từ lúc dịch vụ bị gián đoạn đến khi được phục hồi theo phạm vi đã thống nhất. **Recovery Point Objective (RPO)** là mục tiêu tối đa cho khoảng lùi tới điểm dữ liệu có thể phục hồi. RTO tính khoảng từ lúc gián đoạn về sau, đến khi dịch vụ dùng được trở lại; RPO đo khoảng từ lúc gián đoạn lùi về trước, đến điểm dữ liệu phục hồi được. Xem định nghĩa và sơ đồ tại [AWS Well-Architected: Recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-availability-and-recovery-objectives.html#recovery-objectives).

Nói ngắn gọn hơn:

```text
điểm dữ liệu phục hồi được ---- gián đoạn ---- dịch vụ dùng được trở lại
              <--- khoảng lùi ---> <--- thời gian phục hồi --->
```

Các thuật ngữ “thời gian phục hồi tính được” và “khoảng lùi dữ liệu tính được” dưới đây là kết quả của kịch bản. **RTO 30 phút và RPO 5 phút là mục tiêu**, không phải số tự động thay đổi theo kết quả.

### 7.1. Chốt tiêu chí dừng đồng hồ

Trong tình huống này, dịch vụ chỉ được coi là phục hồi khi:

- Người dùng hợp lệ có thể xem danh sách và lưu công việc theo hợp đồng.
- Dữ liệu ở điểm phục hồi đã được đối chiếu tính nhất quán theo hồ sơ kịch bản.
- Đường truy cập đã sẵn sàng cho người dùng, không chỉ riêng tiến trình Python đã khởi động.

Vì vậy, thời gian phát hiện, quyết định, chuẩn bị, phục hồi dữ liệu, xác nhận nghiệp vụ và mở lại truy cập đều thuộc khoảng RTO. Chỉ đếm thời gian sao chép dữ liệu sẽ bỏ sót những phần người dùng vẫn chưa dùng được dịch vụ.

Nếu cho phép chế độ chỉ đọc tạm thời, cần đặt mục tiêu riêng. Không gọi chế độ chỉ đọc là hoàn tất phục hồi toàn bộ hành trình có cả thao tác lưu.

### 7.2. Kịch bản C: diễn tập trên giấy

Mọi mốc dưới đây thuộc cùng ngày hư cấu, dùng UTC. Hồ sơ cho trước khẳng định dữ liệu phục hồi được nhất quán đến **09:57**; không có bằng chứng phục hồi dữ liệu mới hơn mốc này.

| Mốc UTC | Sự kiện trong hồ sơ giả định |
|---|---|
| 09:57 | Điểm dữ liệu mới nhất được xác nhận có thể phục hồi |
| 10:00 | Dịch vụ bắt đầu gián đoạn do mất nơi lưu chính |
| 10:02 | Nhóm phát hiện gián đoạn |
| 10:05 | Hoàn tất quyết định và phân công phục hồi |
| 10:10 | Hoàn tất chuẩn bị tài nguyên theo kịch bản |
| 10:20 | Hoàn tất phục hồi dữ liệu theo kịch bản |
| 10:24 | Hoàn tất đối chiếu dữ liệu và hành trình nghiệp vụ |
| 10:26 | Người dùng có thể dùng lại cả xem và lưu công việc |

Các giai đoạn trong bảng được giả định nối tiếp, không chồng lấn:

```text
phát hiện                  = 2 phút
quyết định, phân công       = 3 phút
chuẩn bị                   = 5 phút
phục hồi dữ liệu           = 10 phút
đối chiếu                  = 4 phút
mở lại truy cập            = 2 phút
thời gian phục hồi          = 2 + 3 + 5 + 10 + 4 + 2 = 26 phút
khoảng lùi dữ liệu          = 10:00 − 09:57 = 3 phút
```

Đối chiếu C: `26 ≤ 30 phút` và `3 ≤ 5 phút`, nên hồ sơ diễn tập **phù hợp cả hai mục tiêu**. Đây không phải kết quả khôi phục thật và không chứng minh kế hoạch ngoài đời sẽ hoàn tất trong 26 phút.

Nếu các công việc có thể song song, không cộng tất cả thời lượng tác vụ thành thời gian phục hồi. Khi ấy phải xác định các phụ thuộc và đường găng; thời điểm kết thúc dịch vụ vẫn là mốc nghiệp vụ dùng được trở lại.

### 7.3. Khoảng lùi theo thời gian chưa cho biết số bản ghi mất

Để minh họa riêng cho C, hồ sơ nhỏ gồm sáu thay đổi công việc đã được ứng dụng xác nhận thành công:

| Thay đổi | Mốc commit UTC | Có trong trạng thái phục hồi giả định? |
|---|---|---|
| C01 | 09:54 | Có |
| C02 | 09:56 | Có |
| C03 | 09:57 | Có |
| C04 | 09:58 | Không |
| C05 | 09:59 | Không |
| C06 | 09:59:30 | Không |

Giả định trạng thái đến hết mốc 09:57 là đầy đủ, không có lỗ hổng trước đó. Trong **sáu thay đổi được cung cấp**, có ba thay đổi đã được xác nhận nhưng không có trong bản phục hồi. Không suy ra “mỗi 3 phút luôn mất 3 bản ghi”; số lượng phụ thuộc những gì đã được ghi trong khoảng đó.

Một nơi có ít ghi và một nơi có nhiều ghi vẫn có thể cùng khoảng lùi 3 phút. Vì vậy yêu cầu nghiệp vụ có thể cần thêm giới hạn theo số giao dịch hoặc giá trị dữ liệu, không chỉ theo thời gian. Với ứng dụng đòi hỏi không mất bất kỳ ghi nhận đã xác nhận nào, không được tự thay yêu cầu đó bằng RPO 5 phút.

## 8. Tại sao “có bản sao lưu” chưa đủ để đáp ứng RPO?

Để tính RPO cần **điểm dữ liệu thực sự có thể phục hồi**, không chỉ giờ lịch sao lưu, giờ tạo tên tệp hoặc giờ tác vụ báo hoàn tất. Một bản sao mới nhưng không nhất quán hoặc thiếu thành phần không cho phép mặc định phục hồi đến thời điểm đó.

Với PostgreSQL, phục hồi theo thời điểm dựa trên bản sao nền phù hợp và chuỗi WAL lưu trữ liên tục cần thiết. Bản sao logic từ `pg_dump` không phải bản sao nền để phát lại WAL theo cơ chế này. Ngoài dữ liệu cơ sở dữ liệu còn phải xét thành phần cấu hình thuộc phạm vi phục hồi. Xem [PostgreSQL 17: Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/17/continuous-archiving.html). Bài chỉ sử dụng nguyên lý để đọc hồ sơ, không hướng dẫn hay thực hiện phục hồi.

Trong bản yêu cầu của Nhóm Mộc, cần nêu rõ:

- Cơ sở dữ liệu là nguồn sự thật cho công việc đã lưu.
- Báo cáo có thể tạo lại, nhưng nếu hợp đồng hứa báo cáo phải sẵn sàng ngay sau phục hồi thì thời gian tạo lại cũng thuộc tiêu chí hoàn tất.
- Nếu tệp đính kèm nằm ngoài cơ sở dữ liệu, mốc phục hồi phải nhất quán với tham chiếu tới tệp; RPO của riêng cơ sở dữ liệu chưa đủ cho cả hành trình.
- Một bản sao ở cùng nơi lưu bị mất không đáp ứng giả định “mất nơi lưu chính”. Phải chỉ rõ lớp sự cố mà hồ sơ muốn bao phủ.

Tần suất sao lưu chỉ là một đầu vào cho thiết kế. Nó không tự chứng minh RTO hay RPO. Tương tự, chỉ nhìn tuổi của một bản sao mới nhất không chứng minh rằng có đủ tài nguyên, quyền truy cập và phụ thuộc để dùng được bản sao đó.

## 9. Sản phẩm mẫu: bản ngưỡng và kết luận đầu-cuối

**Đầu vào:** Hồ sơ ứng dụng Sổ việc Nhóm Mộc ở mục 1, dữ liệu A có 20 thao tác trong 10 giây, B có sáu quan sát bộ nhớ và C có dòng thời gian phục hồi cùng sáu thay đổi dữ liệu. **Đầu ra:** Bảng đối chiếu dưới đây, bản khai báo ngưỡng và quyết định chưa chấp nhận tuyên bố đáp ứng toàn bộ ngưỡng. Đây là sản phẩm tài liệu hoàn chỉnh của lần rà soát trên giấy, không phải một chương trình cần chạy.

Bảng dưới là **đề xuất minh họa cho đồ án**, không phải kết quả nghiệm thu một triển khai. Các ngưỡng độ trễ, lỗi và thông lượng chỉ được so sánh số học với mẫu A; mẫu A dài 10 giây không đại diện cửa sổ SLO dài hạn.

| Hạng mục | Ngưỡng đề xuất | Phạm vi và quy tắc | Kết quả theo dữ liệu cố định |
|---|---|---|---|
| Độ trễ p95 | ≤ 300 ms | Toàn bộ thao tác đủ điều kiện ở biên; nearest-rank | A: 300 ms, đạt phép so sánh |
| Độ trễ p99 | ≤ 1.000 ms | Cùng tập và ranh giới với p95 | A: 9.000 ms, không đạt |
| Tỷ lệ lỗi | ≤ 1% | Số kết cục không thành công / tổng thao tác đủ điều kiện | A: 5%, không đạt |
| Thông lượng hữu ích | ≥ 2 thao tác/giây | Thành công, nhu cầu và cửa sổ 10 giây như A | A: 1,9, không đạt |
| Bộ nhớ | ≤ 384 MiB | Container API, hai worker và tiến trình cùng cgroup | B: quan sát 410 MiB, không đạt |
| RTO | ≤ 30 phút | Từ gián đoạn đến dùng lại cả xem và lưu | C: 26 phút, phù hợp hồ sơ |
| RPO | ≤ 5 phút | Từ điểm dữ liệu phục hồi được đến gián đoạn | C: 3 phút, phù hợp hồ sơ |

Kết luận hợp lệ: **các dữ liệu minh họa không cùng đáp ứng toàn bộ ngưỡng đề xuất**. Không lấy phần phục hồi đạt để bù cho lỗi hoặc bộ nhớ không đạt. Cũng không coi A, B và C là một lần chạy đồng thời: chúng là ba bộ dữ liệu độc lập phục vụ các phép đối chiếu khác nhau.

Một bản yêu cầu ngắn có thể ghi bằng dữ liệu khai báo như sau. Đây chỉ là mẫu tài liệu nhúng trong bài, không phải cấu hình để thực thi:

```yaml
application: so-viec-nhom-moc
purpose: fictional-design-review
measurement_boundary: api-ingress-to-outcome
eligible_events: valid-business-operation-attempts
latency:
  unit: ms
  quantile_method_for_raw_records: nearest-rank
  p95_max: 300
  p99_max: 1000
errors:
  numerator: unsuccessful-eligible-attempts
  denominator: all-eligible-attempts
  ratio_max: 0.01
long_term_candidate:
  window: rolling-30-days
  correct_and_within_300ms_ratio_min: 0.99
  evidence: not-established-by-this-lesson
throughput:
  unit: successful-operations-per-second
  target_min: 2
  condition: supplied-20-attempts-in-10-seconds
memory:
  scope: api-container-cgroup-v2
  unit: MiB
  design_max: 384
  assumed_limit: 512
recovery:
  scenario: loss-of-primary-data-storage
  rto_minutes_max: 30
  rpo_minutes_max: 5
  evidence: tabletop-only
```

Trong hồ sơ đồ án thực tế còn cần phiên bản ứng dụng, phiên bản phụ thuộc, cấu hình worker, kích thước dữ liệu, người duyệt và điều kiện thay đổi mục tiêu. Thay WSGI bằng ASGI, tăng worker hay thay cách truy cập cơ sở dữ liệu không tự làm các ngưỡng đúng hơn. Đó là thay đổi bối cảnh cần được ghi nhận trước khi so kết quả.

Ba lựa chọn thiết kế giúp người khác đọc lại cùng kết quả:

1. **Tách hợp đồng khỏi kết quả:** YAML giữ ngưỡng đề xuất, còn bảng giữ kết quả A/B/C. Vì thế không vô tình đổi p99 lên 9.000 ms để biến kết quả không đạt thành đạt.
2. **Ghi ranh giới và đơn vị trong sản phẩm:** Độ trễ tính tại biên tiếp nhận, thông lượng chỉ đếm thành công, bộ nhớ dùng MiB của cgroup API. Nhờ đó không dùng một worker hoặc phản hồi nhận việc để thay cho phạm vi đã cam kết.
3. **Gắn kết luận với loại bằng chứng:** A/B là bản ghi tổng hợp, C là tabletop; cả ba không chứng minh SLO 30 ngày. Việc tách này ngăn một phép tính đúng bị biến thành tuyên bố vận hành sai.

**Nhánh ngoại lệ:** Nếu hồ sơ C chỉ xác nhận hoàn tất dữ liệu lúc 10:20 nhưng thiếu mốc người dùng dùng lại, không lấy 20 phút làm thời gian phục hồi. Ghi RTO “chưa đủ bằng chứng”; vẫn tính riêng khoảng lùi 3 phút nếu mốc 09:57 còn được xác nhận. Nếu thiếu cả điểm dữ liệu phục hồi được thì RPO cũng chưa đủ bằng chứng. Giữ các kết quả A/B không đổi vì các bộ dữ liệu độc lập.

## 10. Xử lý ngưỡng không đạt mà không thay đổi định nghĩa giữa chừng

Ngưỡng có giá trị khi dẫn tới quyết định rõ ràng. Với dữ liệu bài này, quyết định trên giấy là chưa chấp nhận tuyên bố “đáp ứng toàn bộ ngưỡng”. Báo cáo tiếp theo nên tách ba loại vấn đề:

| Tình huống | Cách ghi đúng | Điều không được suy ra |
|---|---|---|
| A có p99 cao, lỗi 5%, thông lượng hữu ích 1,9 | Ba phép so sánh không đạt trên dữ liệu đã cho | Đã xác định nguyên nhân là CPU, framework hay cơ sở dữ liệu |
| B có mẫu 410 MiB | Có ít nhất một quan sát vượt ngân sách 384 MiB | Chắc chắn rò rỉ hoặc chắc chắn không có đỉnh cao hơn |
| C cho 26 phút và khoảng lùi 3 phút | Hồ sơ diễn tập phù hợp mục tiêu | Phục hồi thật đã được xác nhận |
| Không có dữ liệu đủ 30 ngày | Chưa đủ bằng chứng cho SLO dài hạn | Tự công nhận 99% vì mẫu nhỏ trông tốt |

Trong phạm vi bài, công việc tiếp theo là chỉnh tài liệu: nêu câu hỏi còn thiếu, người chịu trách nhiệm và bằng chứng cần có. Không lấy sự thiếu bằng chứng làm lý do tự dựng dịch vụ hay tác động lên môi trường đang dùng.

Các đánh đổi cần thảo luận khi hoàn thiện thiết kế:

- Thêm worker có thể cải thiện một số dạng xử lý nhưng tăng nhu cầu bộ nhớ và kết nối; không tăng tùy ý khi container đã vượt ngân sách.
- Giới hạn thời gian chờ ngắn hơn có thể làm số đo độ trễ nhỏ đi trong khi người dùng nhận nhiều lỗi hơn; phải đọc lại tỷ lệ đúng-và-nhanh.
- Phản hồi nhanh bằng cách chuyển việc sang nền chỉ có ý nghĩa nếu người dùng chấp nhận hợp đồng bất đồng bộ và có thời hạn hoàn tất riêng.
- Thu hẹp RPO có thể đòi hỏi giữ được dữ liệu mới hơn; thu hẹp RTO có thể đòi hỏi bớt thời gian chuẩn bị và đối chiếu. Cải thiện một bên không mặc định cải thiện bên kia.
- Ngưỡng quá chặt so với nhu cầu có thể tăng chi phí không cần thiết; ngưỡng quá lỏng có thể chấp nhận trải nghiệm người dùng không chịu được. Nhóm cần giải thích lựa chọn bằng tác động nghiệp vụ, không chỉ chọn số đẹp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ báo p95 = 300 ms và kết luận A đạt toàn bộ độ trễ | Bỏ qua đuôi phân bố, nơi A20 có timeout 9.000 ms | Báo cả p95 và p99 trên cùng 20 thao tác: p95 đạt, p99 không đạt 1.000 ms. |
| Ghi thông lượng hữu ích A là 20/10 = 2 | Đếm timeout như công việc thành công, làm đẹp kết quả phục vụ | Tách thông lượng có kết cục 2 khỏi hữu ích 19/10 = 1,9 thao tác/giây. |
| Làm tròn 0,2 lỗi cho phép ở A lên một lỗi | Số lỗi nguyên bị làm tròn sai chiều, một lỗi thực tế đã bằng 5% | Giữ bất đẳng thức lỗi/20 ≤ 0,01; số nguyên tối đa thỏa điều kiện là 0. |
| So trung bình bộ nhớ B là 275 MiB với ngân sách rồi gọi đạt | Trung bình che mẫu 410 MiB vượt ngân sách | So lớn nhất quan sát được 410 với 384 MiB; ghi vượt 26 MiB và không suy ra đỉnh giữa các mẫu. |
| Lấy số đo một worker hoặc `tracemalloc` thay số bộ nhớ container | Đổi phạm vi có thể bỏ sót tiến trình khác và cấp phát không được truy vết | Giữ chỉ số cgroup API cùng đơn vị MiB; nếu chỉ có số khác phạm vi, ghi thiếu bằng chứng thay vì so trực tiếp. |
| Dừng RTO của C lúc 10:20 | Dữ liệu xong nhưng hành trình xem và lưu chưa dùng được | Theo tiêu chí nghiệp vụ, dừng lúc 10:26 và tính 26 phút từ 10:00. |
| Gọi RPO là 3 bản ghi hoặc suy ra RPO từ lịch sao lưu | Nhầm khoảng lùi thời gian với số thay đổi, hoặc dùng giờ lịch thay điểm phục hồi được | Ghi C có khoảng lùi 3 phút; ba thay đổi thiếu chỉ là kết quả đối chiếu C04–C06 trong hồ sơ sáu thay đổi. |
| Điền kết cục thiếu là thành công hoặc công nhận SLO 30 ngày từ A | Tự tạo bằng chứng không có trong hồ sơ | Nêu phần dữ liệu thiếu và kết luận chưa đủ bằng chứng cho chỉ số bị ảnh hưởng; giữ riêng phép tính mẫu 10 giây. |

## Bài thực hành

Chỉ dùng các số liệu sau và tính trên giấy, không chạy mã, dịch vụ hay bất kỳ thao tác phục hồi nào. Các bộ D, E, F, G đều là dữ liệu tổng hợp cố định của ứng dụng hư cấu do nhóm sở hữu; độc lập với A, B, C và độc lập với nhau. Không cộng mẫu giữa các bài.

### Bài 1 — Bộ F: ngân sách bộ nhớ cơ bản

Hồ sơ cho trước sáu quan sát bộ nhớ cgroup API, gồm hai worker và tiến trình phụ: tại các mốc 0, 2, 4, 6, 8, 10 giây lần lượt là 210, 260, 390, 280, 240, 220 MiB. Giới hạn giả định 512 MiB; ngân sách thiết kế không quá 384 MiB; không có quan sát giữa các mốc.

Yêu cầu: Ghi giá trị lớn nhất quan sát được, phần vượt ngân sách và khoảng cách tới giới hạn ở mẫu cao nhất. Viết hai câu kết luận riêng về ngân sách và về điều chưa thể khẳng định đối với khoảng giữa các mẫu. Không cần tính trung bình.

### Bài 2 — Bộ D: đánh giá hành trình nhỏ

Trong cửa sổ đúng 5 giây, có 10 thao tác đủ điều kiện, đều có kết cục trong cửa sổ. Dãy thời lượng tăng dần là:

```text
60, 70, 80, 90, 100, 110, 120, 130, 140, 800 ms
```

Chín thao tác đầu thành công; thao tác 800 ms trả lỗi máy chủ. Ngưỡng riêng cho D:

- p95 toàn bộ không quá 500 ms, nearest-rank.
- Tỷ lệ lỗi không quá 5%.
- Thông lượng hữu ích ít nhất 2 thao tác/giây.

Yêu cầu:

1. Tính p95, tỷ lệ lỗi và thông lượng hữu ích.
2. Đánh giá từng ngưỡng, rồi viết kết luận tổng hợp đúng một câu.
3. Nếu bỏ bản ghi lỗi khỏi dãy độ trễ, p95 sẽ là bao nhiêu? Vì sao cần ghi tên tập đo?
4. Nếu mất kết cục của một thao tác, có được điền “thành công” để giữ đủ mẫu không?

### Bài 3 — Bộ E: phân biệt phục hồi dịch vụ và dữ liệu

Hồ sơ tabletop dùng UTC cùng một ngày:

| Mốc | Dữ kiện |
|---|---|
| 13:52 | Điểm dữ liệu mới nhất có thể phục hồi |
| 14:00 | Bắt đầu gián đoạn |
| 14:18 | Dữ liệu phục hồi xong theo kịch bản |
| 14:25 | Hoàn tất đối chiếu và người dùng dùng lại đầy đủ |

Mục tiêu riêng cho E là RTO 30 phút, RPO 5 phút.

Yêu cầu:

1. Tính thời gian phục hồi và khoảng lùi dữ liệu.
2. Chỉ ra mục tiêu nào phù hợp và mục tiêu nào không phù hợp.
3. Vì sao không dùng 14:18 làm mốc hoàn tất RTO trong hợp đồng này?
4. Nếu chỉ biết khoảng lùi dữ liệu, có tính được số công việc mất không?

### Bài 4 — Bộ G: lập quyết định khi thiếu bằng chứng

Hồ sơ G ghi năm thao tác đủ điều kiện trong cửa sổ 5 giây; bốn thao tác đã xác nhận thành công với thời lượng 100, 150, 200, 250 ms. Thao tác thứ năm thiếu cả thời lượng và kết cục. Ba mẫu bộ nhớ cùng phạm vi cgroup API là 340, 360, 380 MiB. Hồ sơ tabletop cùng ngày UTC cho điểm dữ liệu phục hồi được 14:56, gián đoạn 15:00 và dùng lại đầy đủ 15:28.

Ngưỡng riêng của G: p95 toàn bộ ≤ 400 ms theo nearest-rank; tỷ lệ lỗi ≤ 1%; thông lượng hữu ích ≥ 1 thao tác/giây trong cửa sổ đã cho; ngân sách bộ nhớ ≤ 384 MiB; RTO ≤ 30 phút; RPO ≤ 5 phút. Hồ sơ chỉ chứa các dữ kiện này.

Yêu cầu: Viết bảng sáu hàng theo các cột “chỉ số, giá trị có thể xác nhận, kết luận, lý do”. Phân biệt “đạt trên dữ liệu đã có”, “không đạt” và “chưa đủ bằng chứng”; không tự loại thao tác thứ năm. Chốt quyết định có được tuyên bố đạt toàn bộ ngưỡng không, đồng thời liệt kê dữ kiện còn thiếu cần bổ sung vào hồ sơ, không đề xuất thao tác lên môi trường.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1 — F:** Lớn nhất quan sát được là 390 MiB; vượt ngân sách `390 − 384 = 6 MiB`; khoảng cách tới giới hạn tại mẫu đó là `512 − 390 = 122 MiB`. Không đạt ngân sách vì chỉ cần một mẫu đã vượt 384 MiB. Chưa có mẫu chạm 512 MiB nhưng không thể khẳng định không có đỉnh cao hơn giữa các mốc, vì hồ sơ không chứa quan sát liên tục.

**Bài 2 — D:** p95 nằm ở vị trí `ceil(0,95 × 10) = 10`, bằng 800 ms, vượt 500 ms. Tỷ lệ lỗi là `1/10 = 10%`, vượt 5%. Thông lượng hữu ích là `9/5 = 1,8 thao tác/giây`, thấp hơn 2. Cả ba phép đối chiếu đều không đạt, nên dữ liệu D không đáp ứng bộ ngưỡng riêng của D.

Nếu chỉ lấy chín thao tác thành công, vị trí p95 là `ceil(0,95 × 9) = 9`, bằng 140 ms. Số đẹp hơn không mô tả bản ghi lỗi đã bỏ ra; đây là chỉ số của một tập khác. Khi thiếu kết cục, phải ghi thiếu bằng chứng, không tự điền thành công.

**Bài 3 — E:** thời gian phục hồi là `14:25 − 14:00 = 25 phút`, phù hợp RTO 30 phút. Khoảng lùi dữ liệu là `14:00 − 13:52 = 8 phút`, không phù hợp RPO 5 phút. Mốc 14:18 mới hoàn tất phần dữ liệu, chưa đủ tiêu chí dùng lại đầy đủ. Không thể tính số công việc mất vì không có danh sách hoặc số lượng thay đổi trong khoảng lùi.

Kết quả E cũng cho thấy “khôi phục kịp thời” không đồng nghĩa “mất dữ liệu trong giới hạn”. Hai mục tiêu phải được kết luận riêng.

**Bài 4 — G:**

| Chỉ số | Giá trị có thể xác nhận | Kết luận | Lý do |
|---|---|---|---|
| p95 toàn bộ | Chưa tính được; cần đủ năm thời lượng | Chưa đủ bằng chứng | Nearest-rank ở vị trí 5 là giá trị lớn nhất, có thể thuộc thao tác chưa biết. |
| Tỷ lệ lỗi | Không có lỗi đã xác nhận; một kết cục chưa biết | Chưa đủ bằng chứng | Kết cục thiếu có thể làm tỷ lệ là 0/5 hoặc 1/5 = 20%; chưa thể so với 1%. |
| Thông lượng hữu ích | Thành công đã xác nhận/5 = 4/5 = 0,8 thao tác/giây | Chưa đủ bằng chứng | Nếu thao tác còn lại thành công trong cửa sổ thì là 1; không được coi cận dưới đã biết là giá trị đầy đủ để kết luận không đạt. |
| Bộ nhớ | Lớn nhất quan sát được 380 MiB | Đạt trên ba mẫu đã có | 380 ≤ 384; không khẳng định đỉnh liên tục của container. |
| RTO | 15:28 − 15:00 = 28 phút | Phù hợp hồ sơ tabletop | Mốc dùng lại đầy đủ thỏa 28 ≤ 30, không phải phục hồi thật. |
| RPO | 15:00 − 14:56 = 4 phút | Phù hợp hồ sơ tabletop | Điểm phục hồi được đã xác nhận thỏa 4 ≤ 5. |

Chưa được tuyên bố đạt toàn bộ ngưỡng vì ba chỉ số chưa đủ bằng chứng. Cần bổ sung thời lượng và kết cục thao tác thứ năm, cùng xác nhận nó hoàn tất trong cửa sổ hay không. Đối với mục tiêu dài hạn hoặc đỉnh bộ nhớ liên tục, hồ sơ này vẫn không đủ bằng chứng; không tự dựng dữ liệu để lấp chỗ trống.

</details>

## Câu hỏi tự kiểm tra

1. SLI, SLO và SLA khác nhau ở điểm nào? Vì sao ngân sách bộ nhớ trong bài không dùng cùng mẫu số với tỷ lệ lỗi?
2. p95 đạt có bảo đảm p99 đạt hoặc mọi thao tác đều nhanh không? Giải thích từ ý nghĩa phân vị.
3. Một phản hồi HTTP 2xx có nội dung sai có được tính là thành công theo hợp đồng của bài không?
4. Vì sao không lấy trung bình p95 của các worker để kết luận p95 chung?
5. Dịch vụ chỉ đọc đã sẵn sàng nhưng chưa lưu được công việc: đồng hồ phục hồi đầy đủ có được dừng chưa? Điều đó cho biết gì về RPO?
6. Một cửa sổ không có thao tác đủ điều kiện có chứng minh tỷ lệ lỗi bằng 0% và ứng dụng đủ thông lượng không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **SLI là chỉ số, SLO là mục tiêu, SLA là thỏa thuận có hệ quả khi vi phạm.** Bộ nhớ là mức dùng tài nguyên tính bằng MiB trong một phạm vi; tỷ lệ lỗi là phần thao tác không thành công trên tổng thao tác đủ điều kiện. Trộn hai đại lượng sẽ làm mất ý nghĩa của phép so sánh.
2. **Không.** p95 chỉ mô tả một vị trí trong phân bố; phần đuôi có thể lớn hơn nhiều. Vì thế cần đọc p99 và lỗi riêng, không suy ra bảo đảm cho mọi thao tác từ p95.
3. **Không.** Thành công cần kết quả đúng theo hợp đồng, không chỉ mã HTTP. Nội dung sai phải thuộc nhóm không thành công để không tạo số đo đẹp nhưng trải nghiệm sai.
4. **Vì phân vị không có tính chất gộp bằng trung bình các phân vị.** Cần tập quan sát chung hoặc histogram tương thích và cách gộp phù hợp; kích thước mẫu, phân bố từng worker có thể rất khác nhau.
5. **Chưa được dừng theo hợp đồng xem và lưu.** Chỉ đọc chưa hoàn tất hành trình đã chốt. RPO vẫn cần điểm dữ liệu phục hồi được; trạng thái chỉ đọc tự nó không cho biết khoảng lùi dữ liệu.
6. **Không.** Tỷ lệ lỗi có mẫu số bằng 0 nên ghi không có dữ liệu, không ghi 0%. Thiếu nhu cầu cũng không chứng minh hay phủ nhận năng lực thông lượng theo mục tiêu đã đặt.

</details>

## Checklist trước khi xuất bản

Một bản ngưỡng hoàn chỉnh phải giúp hai người độc lập đọc cùng bộ dữ liệu và đi đến cùng kết luận. Trước khi chốt, đối chiếu các điểm sau:

- [ ] Ghi hành trình người dùng, điểm bắt đầu/kết thúc và thành phần nằm trong hoặc ngoài phạm vi.
- [ ] Ghi đơn vị, dấu so sánh, cửa sổ và quy tắc nearest-rank bên cạnh từng ngưỡng liên quan.
- [ ] Phân loại lỗi, timeout, nội dung sai và retry nhất quán; giữ số bản ghi thiếu, không thay bằng thành công hoặc 0 ms.
- [ ] Tính thông lượng hữu ích bằng số thành công chia đúng độ dài cửa sổ; ghi rõ điều kiện nhu cầu của mục tiêu.
- [ ] So bộ nhớ đúng phạm vi cgroup và cùng đơn vị MiB; phân biệt lớn nhất quan sát được với đỉnh liên tục.
- [ ] Tính thời gian phục hồi từ gián đoạn đến dùng được nghiệp vụ, không dừng khi mới hoàn tất dữ liệu.
- [ ] Tính khoảng lùi từ điểm dữ liệu phục hồi được đã xác nhận; không thay bằng lịch sao lưu hay số bản ghi mất.
- [ ] Gắn mỗi kết luận với giả định thiết kế, dữ liệu đóng hoặc hồ sơ tabletop; không nhận là bằng chứng vận hành.
- [ ] Kết luận độc lập từng ngưỡng, không bù trừ kết quả và không cộng mẫu của các bộ dữ liệu độc lập.
- [ ] Giữ mục tiêu ban đầu khi đối chiếu; đánh dấu thiếu bằng chứng cho mẫu số 0, dữ liệu thiếu và cửa sổ dài hạn chưa được cung cấp.

## Tổng kết

Ý chính của bài không phải chọn ra một bộ số đúng cho mọi ứng dụng. Đó là **đặt ngưỡng có lý do, định nghĩa phép đo không mơ hồ và giới hạn kết luận đúng với bằng chứng**. Nhờ vậy, đồ án Python có tiêu chí chất lượng có thể giải thích được, thay vì chỉ có một bản chạy được trên máy của người phát triển.

## Tài liệu tham khảo

- [Google SRE: Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) — Tra cứu sự khác nhau giữa SLI, SLO, SLA và cách chọn mục tiêu gắn với người dùng.
- [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — Tra cứu phân vị, sai số ước lượng và giới hạn khi gộp phân vị từ nhiều nguồn.
- [Python 3.13: time.perf_counter](https://docs.python.org/3.13/library/time.html#time.perf_counter) — Tra cứu ý nghĩa bộ đếm hiệu năng và cách phân biệt chênh lệch thời gian với mốc UTC.
- [Linux kernel: cgroup v2 memory interface files](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-interface-files) — Tra cứu phạm vi hạch toán bộ nhớ cgroup và ý nghĩa `memory.current`.
- [AWS Well-Architected: Recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-availability-and-recovery-objectives.html#recovery-objectives) — Tra cứu định nghĩa và hai hướng thời gian của RTO, RPO.
- [PostgreSQL 17: Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/17/continuous-archiving.html) — Tra cứu vai trò của bản sao nền và chuỗi WAL trong việc xác định khả năng phục hồi theo thời điểm.
