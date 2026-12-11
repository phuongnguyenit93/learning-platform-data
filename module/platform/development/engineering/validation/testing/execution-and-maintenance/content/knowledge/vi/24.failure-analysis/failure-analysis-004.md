# Thu nhỏ tình huống lỗi mà không làm mất điều kiện gây lỗi

Khi một test thất bại, đầu vào và trình tự ban đầu thường chứa nhiều chi tiết hơn mức cần thiết để tạo ra lỗi. Thu nhỏ tình huống giúp loại bỏ phần không liên quan, tạo một ca tái hiện ngắn, dễ hiểu và chạy nhanh hơn. Tuy nhiên, nếu loại bỏ nhầm dữ liệu, bước khởi tạo, điều kiện thời gian hoặc tương tác đồng thời, lỗi có thể biến mất. Một bản tái hiện nhỏ nhưng không còn thể hiện đúng lỗi ban đầu sẽ dẫn nhóm tới kết luận sai.

Trong quy trình phân tích thất bại, mục tiêu là tìm một tình huống đơn giản nhất có thể mà vẫn giữ **cùng điều kiện kích hoạt và cùng dấu hiệu lỗi**. Việc thu nhỏ phải có thể lặp lại, ghi lại từng thay đổi và giữ liên kết với bằng chứng gốc. Bài học này trình bày cách thu nhỏ đầu vào, dữ liệu, chuỗi thao tác, cấu hình và điều kiện chạy mà không làm mất nguyên nhân cần điều tra.

## 1. Xác định chính xác điều cần được bảo toàn

Trước khi thay đổi tình huống lỗi, hãy mô tả lỗi bằng một điều kiện kiểm tra có thể quan sát. Điều kiện này được gọi là *failure oracle* — tiêu chí xác nhận một lần chạy vẫn tái hiện đúng lỗi.

Một failure oracle tốt nên xác định:

- Test hoặc thao tác nào đang thất bại.
- Assertion, exception, mã phản hồi hoặc trạng thái sai cần xuất hiện.
- Thành phần và môi trường liên quan.
- Điều kiện đầu vào, trạng thái ban đầu và trình tự có khả năng kích hoạt lỗi.
- Những dấu hiệu phụ cần giữ, như request ID, log signature hoặc trace span.

Không dùng tiêu chí quá rộng như “lệnh trả về khác 0” hoặc “test không pass”. Trong quá trình thu nhỏ, một lỗi cấu hình mới có thể xuất hiện và khiến lệnh trả về khác 0 dù lỗi ban đầu đã biến mất. Khi đó, thuật toán có thể giữ lại một tình huống không còn liên quan.

Ví dụ, nếu lỗi ban đầu là API trả `500` khi cập nhật một đơn hàng có hai dòng sản phẩm và một dòng giảm giá, failure oracle nên yêu cầu đúng endpoint, cùng loại lỗi phía server hoặc cùng mã lỗi nghiệp vụ. Một `401` do token hết hạn không được xem là tái hiện thành công chỉ vì request vẫn thất bại.

### Phân biệt tái hiện lỗi và tái hiện nguyên nhân

Một tình huống thu nhỏ có thể giữ được biểu hiện lỗi nhưng chưa chắc giữ được nguyên nhân gốc. Ví dụ, thay đổi dữ liệu có thể làm xuất hiện một exception khác tại cùng dòng code. Vì vậy, ngoài failure oracle, hãy lưu thêm dấu hiệu nhận dạng như exception type, error code, stack frame, request/trace ID hoặc invariant bị vi phạm.

Nếu lỗi có tính ngẫu nhiên, oracle có thể dựa trên xác suất thay vì một lần chạy đơn lẻ. Khi đó cần quy định số lần thử và ngưỡng chấp nhận trước khi thu nhỏ, chẳng hạn lỗi phải xuất hiện ít nhất 4 lần trong 10 lần chạy dưới cùng điều kiện. Ngưỡng cụ thể phụ thuộc độ ổn định và chi phí của test; phải giữ nguyên quy tắc trong suốt quá trình so sánh.

## 2. Đóng băng bằng chứng và điều kiện ban đầu

Trước khi thu nhỏ, lưu một bản gốc không chỉnh sửa. Bản gốc giúp quay lại nếu một bước rút gọn làm mất lỗi hoặc tạo ra lỗi khác.

Ghi lại tối thiểu:

- Commit SHA hoặc artifact digest, phiên bản test suite và test ID.
- Lệnh chạy, tham số, biến môi trường không nhạy cảm và cấu hình runner.
- Phiên bản runtime, dependency, hệ điều hành, browser hoặc service liên quan.
- Dữ liệu đầu vào, seed ngẫu nhiên, snapshot và trạng thái ban đầu của hệ thống.
- Chuỗi thao tác, thứ tự sự kiện, thời điểm và thông tin đồng thời nếu có.
- Log, report, screenshot, video, network trace và mã lỗi ban đầu.
- Số lần chạy, số lần lỗi và số lần thành công quan sát được.

Không đưa secret hoặc dữ liệu cá nhân vào gói tái hiện. Nếu lỗi cần dữ liệu nhạy cảm để xảy ra, tạo bản dữ liệu đã ẩn danh nhưng giữ các thuộc tính cấu trúc cần thiết; xác minh rằng bản đã ẩn danh vẫn tạo ra cùng lỗi trước khi dùng làm đầu vào thu nhỏ.

Tạo một bản sao làm việc riêng và ghi checksum cho gói gốc nếu cần bảo toàn tính toàn vẹn. Mỗi bước rút gọn nên tạo ra một phiên bản mới hoặc một commit nhỏ để có thể so sánh và quay lại.

## 3. Quy trình thu nhỏ có kiểm soát

Có thể áp dụng quy trình tổng quát sau:

```mermaid
flowchart TD
    A[Đóng băng lần chạy lỗi gốc] --> B[Định nghĩa failure oracle]
    B --> C[Xác nhận tái hiện ổn định]
    C --> D[Chọn một chiều cần thu nhỏ]
    D --> E[Thử loại bỏ hoặc đơn giản hóa]
    E --> F{Cùng lỗi còn xuất hiện?}
    F -->|Có| G[Chấp nhận thay đổi và ghi lại]
    G --> D
    F -->|Không| H[Hoàn tác thay đổi]
    H --> I[Thử phần nhỏ hơn hoặc chiều khác]
    I --> D
    D --> J[Kiểm tra lại bản tái hiện tối giản]
    J --> K[Lưu reproduction bundle và lịch sử]
```

Thực hiện theo các nguyên tắc:

1. Chọn một chiều để thu nhỏ trong mỗi vòng, ví dụ số phần tử đầu vào hoặc số bước thao tác.
2. Tạo một ứng viên nhỏ hơn từ bản hiện tại.
3. Chạy đúng lệnh, môi trường và failure oracle đã định nghĩa.
4. Nếu cùng lỗi xuất hiện theo tiêu chí đã đặt, chấp nhận ứng viên và ghi lại thay đổi.
5. Nếu lỗi biến mất, xuất hiện lỗi khác hoặc kết quả không đủ tin cậy, hoàn tác ứng viên.
6. Khi không thể rút gọn thêm theo chiều đó, chuyển sang chiều khác.
7. Chạy lại bản tối giản nhiều lần để xác nhận lỗi vẫn ổn định.

Không thay đổi đồng thời dữ liệu, cấu hình và thứ tự thao tác trong một lần thử. Nếu lỗi biến mất, sẽ không biết thay đổi nào đã loại bỏ điều kiện gây lỗi.

## 4. Thu nhỏ đầu vào và dữ liệu

Đầu vào có thể là JSON, CSV, file nhị phân, chuỗi, danh sách bản ghi, request body hoặc cấu trúc được sinh bởi property-based testing. Hãy giảm dữ liệu theo từng lớp:

- Loại bỏ trường tùy chọn hoặc trường không được code lỗi đọc tới.
- Giảm số phần tử trong mảng, danh sách hoặc tập bản ghi.
- Rút ngắn chuỗi, số lượng ký tự hoặc độ sâu cấu trúc lồng nhau.
- Đơn giản hóa giá trị nhưng giữ kiểu dữ liệu, quan hệ và ràng buộc cần thiết.
- Loại bỏ bản ghi không tham gia vào quan hệ gây lỗi.
- Thử giá trị biên nhỏ hơn nếu lỗi phụ thuộc kích thước, độ dài hoặc số lượng.

Không mặc định rằng dữ liệu ít hơn luôn là dữ liệu tương đương. Một lỗi có thể phụ thuộc vào khóa trùng, thứ tự bản ghi, quan hệ khóa ngoại, tổng số phần tử, encoding, ký tự Unicode, độ dài chính xác hoặc một giá trị null. Hãy ghi nhận thuộc tính nào phải được giữ nguyên.

### Ví dụ thu nhỏ request JSON

Giả sử request ban đầu có nhiều trường:

```json
{
  "customer": {"id": "test-17", "region": "north", "label": "demo"},
  "items": [
    {"sku": "A", "quantity": 1, "discount": 0},
    {"sku": "B", "quantity": 2, "discount": 15},
    {"sku": "C", "quantity": 1, "discount": 0}
  ],
  "currency": "VND",
  "note": "test checkout",
  "source": "web"
}
```

Nếu failure oracle cho thấy lỗi liên quan đến cách tính giảm giá trên một dòng hàng, có thể lần lượt bỏ `note`, `source`, các thuộc tính customer không cần thiết và các dòng hàng không liên quan. Sau mỗi thay đổi, gửi lại request trên dữ liệu giả lập và xác nhận đúng lỗi tính toán vẫn xảy ra. Không xóa `discount` hoặc thay đổi quan hệ giữa `quantity` và giá trị giảm giá trước khi biết chúng có phải điều kiện kích hoạt hay không.

### Thu nhỏ cấu trúc có quan hệ

Với dữ liệu quan hệ, giữ tính hợp lệ tối thiểu của cấu trúc. Ví dụ, nếu một đơn hàng tham chiếu tới khách hàng và các dòng hàng tham chiếu tới sản phẩm, xóa khách hàng trước có thể khiến test thất bại vì lỗi khóa ngoại thay vì lỗi cần điều tra. Hãy thu nhỏ theo nhóm phụ thuộc: giữ customer, order và một product cần thiết; bỏ các đối tượng không tham gia.

Nếu dữ liệu được sinh từ schema, dùng generator hoặc factory để tạo đầu vào nhỏ nhưng hợp lệ. Lưu seed và phiên bản generator. Khi thay đổi cấu trúc, xác minh schema trước rồi mới chạy test để tránh nhầm lỗi dữ liệu không hợp lệ với lỗi ban đầu.

## 5. Dùng delta debugging để giảm tập hợp đầu vào

Delta debugging là kỹ thuật chia đầu vào thành các phần rồi thử bỏ từng phần để tìm tập con vẫn gây lỗi. Với một danh sách các phần tử hoặc thao tác, quy trình tổng quát là:

1. Chia tập hiện tại thành `n` phần.
2. Thử từng phần bù (tập hiện tại sau khi bỏ một phần).
3. Nếu một phần bù vẫn gây cùng lỗi, giữ phần bù đó và bắt đầu vòng mới.
4. Nếu không phần bù nào giữ được lỗi, tăng số phần chia để thử các phần nhỏ hơn.
5. Dừng khi không thể bỏ thêm phần tử nào mà vẫn giữ failure oracle.

Kết quả thường là *1-minimal*: không thể loại bỏ riêng một phần tử nào mà vẫn giữ lỗi. Nó không nhất thiết là tập nhỏ nhất toàn cục, vì một tổ hợp khác có thể nhỏ hơn nhưng thuật toán không tìm thấy.

Pseudocode minh họa cho việc thử loại bỏ các phần tử độc lập:

```python
def still_fails(candidate):
    # Chạy trong môi trường tái hiện và kiểm tra đúng failure oracle.
    ...

def partition_ranges(length, parts):
    base, extra = divmod(length, parts)
    result = []
    start = 0
    for index in range(parts):
        width = base + (1 if index < extra else 0)
        end = start + width
        result.append((start, end))
        start = end
    return result

def reduce_items(items):
    current = list(items)
    granularity = 2

    while len(current) >= 2:
        ranges = partition_ranges(len(current), min(granularity, len(current)))
        reduced = False

        # Thử phần bù trước: bỏ một đoạn liên tiếp khỏi tập hiện tại.
        for start, end in ranges:
            candidate = current[:start] + current[end:]
            if candidate and still_fails(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                reduced = True
                break

        if reduced:
            continue

        # Nếu không phần bù nào giữ lỗi, thử từng phần con.
        for start, end in ranges:
            candidate = current[start:end]
            if candidate and still_fails(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                reduced = True
                break

        if reduced:
            continue

        if granularity >= len(current):
            break
        granularity = min(len(current), granularity * 2)

    return current
```

Đây là pseudocode minh họa, chưa phải triển khai delta debugging tổng quát. Nó dùng khoảng chỉ số nên không xóa nhầm mọi phần tử có cùng giá trị khi đầu vào có phần tử trùng lặp. Với dữ liệu có quan hệ, cần bổ sung kiểm tra dependency và chỉ tạo ứng viên còn hợp lệ. `still_fails` phải áp dụng cùng failure oracle, môi trường và quy tắc lặp lại đã xác định từ đầu.

## 6. Thu nhỏ chuỗi thao tác và trạng thái hệ thống

Với lỗi phụ thuộc trình tự, đầu vào không chỉ là dữ liệu mà còn là chuỗi hành động. Ví dụ một test có 15 bước: tạo giỏ hàng, thêm sản phẩm, đổi địa chỉ, áp mã, cập nhật số lượng, thanh toán giả lập và nhiều bước khác. Hãy thử loại bỏ nhóm bước không cần thiết, sau đó thu nhỏ tiếp từng bước.

Khi rút gọn chuỗi, cần giữ:

- Tiền điều kiện và trạng thái ban đầu mà lỗi yêu cầu.
- Thứ tự tương đối giữa các thao tác có quan hệ.
- Các bước tạo hoặc thay đổi tài nguyên được lỗi sử dụng.
- Điểm đồng bộ, transaction boundary hoặc sự kiện bất đồng bộ cần thiết.
- Điều kiện cleanup nếu việc dọn dẹp có thể ảnh hưởng lần chạy sau.

Ví dụ, lỗi chỉ xảy ra khi cập nhật một bản ghi sau khi cache được làm mới. Nếu bỏ bước làm mới cache, lỗi biến mất; bước đó là một phần của điều kiện gây lỗi dù bản thân nó không phải thao tác thất bại. Có thể đơn giản hóa cách tạo cache, nhưng không được bỏ trạng thái cache tương ứng.

### Thu nhỏ state machine

Với lỗi chuyển trạng thái, biểu diễn các trạng thái và chuyển tiếp cần thiết. Bỏ các chuyển tiếp không dẫn tới trạng thái lỗi, nhưng giữ các invariant như “đơn hàng đã được xác nhận trước khi thanh toán”. Nếu bỏ một bước khiến hệ thống đi vào trạng thái vốn không thể xảy ra trong sản phẩm, lỗi thu được không còn đại diện cho tình huống thực tế.

Nếu test phụ thuộc dữ liệu tồn dư, hãy xác định chính xác dữ liệu nào cần tồn tại trước khi chạy. Tạo fixture tối thiểu để dựng trạng thái đó trực tiếp nếu có thể; ghi rõ cách fixture mô phỏng trạng thái và xác minh nó tương đương với trạng thái ban đầu.

## 7. Thu nhỏ lỗi phụ thuộc thời gian, đồng thời và ngẫu nhiên

Các lỗi race condition, timeout và flaky test rất dễ biến mất khi thu nhỏ vì thao tác điều tra làm thay đổi timing. Không nên mặc định chuyển test song song thành tuần tự hoặc thêm delay tùy tiện.

### Điều kiện thời gian

- Ghi clock, timezone, timestamp và thời gian chờ của từng bước.
- Nếu lỗi liên quan ngày/giờ, dùng clock giả lập hoặc thời gian cố định trong test khi kiến trúc cho phép.
- Giữ quan hệ tương đối giữa các sự kiện, ví dụ request thứ hai đến trước khi request đầu hoàn tất.
- Thay delay cố định bằng synchronization point khi điều đó giữ được điều kiện cạnh tranh ban đầu.
- Không tăng timeout đến mức che mất lỗi timeout cần điều tra.

### Điều kiện đồng thời

- Ghi số worker/thread/process, thứ tự khởi chạy và các barrier/lock liên quan.
- Giữ lại ít nhất các thao tác tham gia vào race; loại bỏ worker không liên quan từng bước.
- Lưu seed hoặc lịch điều phối nếu framework hỗ trợ deterministic scheduling.
- Không serialize các thao tác nếu lỗi cần hai thao tác chồng lấn.
- Nếu lỗi chỉ xuất hiện khi tải cao, giảm tải theo từng mức và ghi lại ngưỡng mà lỗi biến mất.

### Điều kiện ngẫu nhiên

- Ghi seed, phiên bản generator và các tham số sinh dữ liệu.
- Tái hiện bằng seed ban đầu trước khi thay đổi dữ liệu.
- Khi rút gọn, giữ seed hoặc lưu trực tiếp đầu vào đã sinh để tránh generator tạo chuỗi khác.
- Phân biệt một lần lỗi ngẫu nhiên với một failure oracle ổn định bằng nhiều lần chạy.

Với lỗi chập chờn, kết quả “không thấy lỗi ở một lần chạy” chưa đủ để loại ứng viên. Cần chạy đủ số lần theo ngưỡng đã định. Nếu lỗi xuất hiện với xác suất thấp, giảm độ phức tạp của tình huống có thể làm thay đổi xác suất; hãy báo cáo tần suất trước và sau khi thu nhỏ thay vì chỉ ghi pass/fail.

## 8. Thu nhỏ cấu hình và môi trường

Cấu hình có thể gồm feature flag, biến môi trường, phiên bản service, browser, dependency, quyền tài khoản, giới hạn tài nguyên hoặc tham số runner. Thay đổi cấu hình từng trường một và ghi rõ giá trị cũ/mới.

Một trình tự hợp lý:

1. Giữ nguyên môi trường và giảm dữ liệu trước.
2. Sau khi có đầu vào nhỏ, thử bỏ từng feature flag hoặc tham số không liên quan.
3. Giữ nguyên phiên bản thành phần có liên quan tới stack trace hoặc protocol lỗi.
4. Giảm số service phụ thuộc bằng stub/fake chỉ khi stub giữ được hành vi kích hoạt lỗi.
5. Nếu lỗi biến mất khi thay service thật bằng stub, xem xét đó là bằng chứng service hoặc tương tác tích hợp có liên quan; không kết luận stub là môi trường tương đương.

Không xóa cấu hình bảo mật hoặc quyền cần thiết chỉ để làm test chạy dễ hơn. Nếu lỗi liên quan phân quyền, giữ danh tính và role gây lỗi. Nếu lỗi liên quan TLS, giữ cấu hình giao thức/chứng thư phù hợp trong môi trường test. Nếu lỗi chỉ xảy ra với một phiên bản dependency, giữ phiên bản đó trong reproduction bundle.

Khi giảm môi trường từ nhiều service xuống một service, cần xác minh giao thức, dữ liệu và timing của service được thay thế. Một mock trả kết quả ngay lập tức có thể làm biến mất race condition hoặc retry behavior có thật.

## 9. Tiêu chí chấp nhận một bản tái hiện thu nhỏ

Không chỉ đánh giá bản thu nhỏ bằng kích thước. Bản đó cần đáp ứng các tiêu chí:

- **Cùng failure oracle:** lỗi có cùng loại, cùng assertion hoặc cùng dấu hiệu kỹ thuật đã định nghĩa.
- **Tái hiện đủ ổn định:** số lần chạy và tần suất lỗi đạt ngưỡng đã thống nhất.
- **Đầu vào tối thiểu có ý nghĩa:** các trường, bước và cấu hình còn lại đều có lý do tồn tại.
- **Điều kiện hợp lệ:** dữ liệu và trạng thái vẫn có thể xảy ra trong hệ thống thực.
- **Tái lập được:** có lệnh chạy, seed, cấu hình, môi trường và dependency cần thiết.
- **Truy vết được:** liên kết tới test run gốc, report, log và bằng chứng ban đầu.
- **An toàn:** dữ liệu đã được giả lập hoặc làm sạch, không mang theo secret và thông tin cá nhân không cần thiết.

Một bản thu nhỏ có thể ngắn hơn nhưng chạy lâu hơn nếu cần lặp nhiều lần để bắt lỗi chập chờn. Hãy cân bằng kích thước đầu vào, độ tin cậy tái hiện và chi phí chạy; không hy sinh độ tin cậy chỉ để đạt số bước ít nhất.

## 10. Ghi lại lịch sử thu nhỏ và chuyển giao cho nhóm sửa lỗi

Mỗi lần thử cần được ghi lại để người khác hiểu vì sao một phần dữ liệu hoặc bước thao tác được giữ lại. Một bảng lịch sử đơn giản có thể gồm:

| Phiên bản | Thay đổi | Kết quả theo oracle | Quyết định |
| --- | --- | --- | --- |
| R0 | Bản gốc, 12 thao tác, 8 bản ghi | Cùng lỗi xuất hiện 5/5 lần | Giữ làm baseline |
| R1 | Bỏ 3 trường mô tả không liên quan | Cùng lỗi xuất hiện 5/5 lần | Chấp nhận |
| R2 | Bỏ bản ghi sản phẩm thứ ba | Cùng lỗi xuất hiện 5/5 lần | Chấp nhận |
| R3 | Bỏ bước làm mới cache | Lỗi ban đầu biến mất | Hoàn tác; bước này cần thiết |
| R4 | Giữ làm mới cache, bỏ 4 thao tác khác | Cùng lỗi xuất hiện 5/5 lần | Chấp nhận |

Các số liệu trong bảng chỉ minh họa cách ghi chép. Bản chuyển giao nên bao gồm:

- Mô tả lỗi gốc và failure oracle.
- Bản tái hiện tối giản cùng lệnh chạy chính xác.
- Các bước thiết lập trạng thái ban đầu và cleanup.
- Dữ liệu giả lập, seed, cấu hình và phiên bản môi trường.
- Lịch sử thay đổi đã thử, thay đổi bị hoàn tác và lý do.
- Log/report/bằng chứng liên kết với lần chạy gốc và bản thu nhỏ.
- Tần suất tái hiện và những giới hạn còn lại.

Đội sửa lỗi có thể dùng bản thu nhỏ để tạo regression test. Khi thêm regression test, giữ assertion nhắm đúng invariant hoặc hành vi đã sai; không chỉ sao chép toàn bộ dữ liệu ngẫu nhiên nếu dữ liệu đó không cần thiết. Sau khi sửa, chạy bản thu nhỏ để xác nhận lỗi đã hết và chạy thêm các test liên quan để kiểm tra không tạo regression mới.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ kiểm tra exit code hoặc trạng thái failed | Giữ nhầm lỗi mới do quá trình thu nhỏ tạo ra | Dùng failure oracle có chữ ký lỗi cụ thể |
| Thay nhiều yếu tố cùng lúc | Không xác định được thay đổi nào làm lỗi biến mất | Mỗi vòng chỉ thay đổi một chiều |
| Bỏ qua tiền điều kiện | Tạo tình huống không thể xảy ra trong sản phẩm | Ghi và kiểm tra invariant/trạng thái ban đầu |
| Chạy lại một lần rồi kết luận | Bỏ sót lỗi chập chờn | Định nghĩa trước số lần thử và ngưỡng tái hiện |
| Thay service bằng mock quá sớm | Làm mất lỗi tích hợp hoặc timing | Giữ môi trường gần bản gốc cho đến khi hiểu dependency |
| Xóa dữ liệu gốc sau khi thu nhỏ | Mất khả năng so sánh và truy vết | Bảo toàn baseline và lịch sử phiên bản |
| Chỉ giữ bản tái hiện nhỏ nhất | Mất ngữ cảnh cần cho điều tra | Lưu cả bundle gốc và bundle thu nhỏ |

## 12. Tiêu chí hoàn thành

Quá trình thu nhỏ có thể bàn giao khi:

- Lỗi gốc được mô tả bằng failure oracle rõ ràng và có bằng chứng baseline.
- Các điều kiện cần thiết như dữ liệu, thứ tự, timing, concurrency và cấu hình đã được nhận diện.
- Mỗi thay đổi được thử riêng, có kết quả và có thể hoàn tác.
- Bản tái hiện giữ cùng dấu hiệu lỗi với tần suất đủ tin cậy.
- Dữ liệu và trạng thái còn lại hợp lệ, tối thiểu và không chứa thông tin nhạy cảm không cần thiết.
- Có lệnh chạy, môi trường, seed, metadata và liên kết tới bằng chứng gốc.
- Nhóm có thể dùng bản tái hiện để tạo regression test và xác minh bản sửa.

Hãy chọn một test thất bại có đầu vào hoặc chuỗi thao tác dài, đóng băng lần chạy gốc, định nghĩa oracle rồi thu nhỏ từng phần. Khi một thay đổi làm lỗi biến mất, hoàn tác và ghi lại điều kiện vừa loại bỏ. Kết quả cần là một ca tái hiện ngắn hơn nhưng vẫn thể hiện đúng lỗi, có thể chạy lại và đủ thông tin để nhóm sửa lỗi tiếp tục công việc.
