# Chọn đơn vị xử lý một phần tử, một khối hoặc toàn tập

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt xử lý **từng phần tử (element-wise)**, xử lý **theo khối/lô (chunk/batch)** và xử lý **toàn tập dữ liệu (whole-dataset)**.
- Chọn đơn vị xử lý dựa trên hợp đồng nghiệp vụ, mẫu truy cập, kích thước dữ liệu, yêu cầu độ trễ và khả năng xử lý song song.
- Giải thích ảnh hưởng của chi phí gọi hàm, lập lịch, cấp phát, bộ đệm, tính cục bộ bộ nhớ và SIMD khi thay đổi độ hạt xử lý.
- Thiết kế API cho phép xử lý từng phần tử, theo lô hoặc toàn tập mà không làm lộ trạng thái biến đổi ngoài ý muốn.
- Xác định cách xử lý lỗi, tính nguyên tử, thứ tự, hủy tác vụ và trạng thái tiến độ ở từng mức.
- Kết hợp tư duy Data-Oriented Programming với ECS, SoA, xử lý theo lô và đo hiệu năng thực tế.

## 1. Đơn vị xử lý là gì?

Một chương trình có thể nhận một tập dữ liệu gồm hàng triệu bản ghi. Câu hỏi thiết kế quan trọng là **mỗi lần xử lý nên làm việc với bao nhiêu dữ liệu?**

Ví dụ, một hệ thống học tập cần cập nhật trạng thái cho 100.000 lượt ghi danh:

- Có thể gọi hàm một lần cho từng lượt ghi danh.
- Có thể chia 100.000 lượt thành các nhóm, mỗi nhóm 500 lượt.
- Có thể đưa toàn bộ tập vào một phép xử lý tổng hợp.

Ba cách đều có thể cho cùng kết quả nghiệp vụ, nhưng khác nhau về chi phí và hợp đồng:

| Đơn vị xử lý | Đầu vào một lần gọi | Cách hiểu |
|---|---|---|
| **Một phần tử** | Một bản ghi hoặc một thực thể | Xử lý độc lập từng đơn vị |
| **Một khối/lô** | Một nhóm có giới hạn phần tử hoặc byte | Xử lý nhiều đơn vị cùng một lượt |
| **Toàn tập** | Toàn bộ tập dữ liệu thuộc một phạm vi | Phép tính hoặc biến đổi cần nhìn toàn bộ tập |

Đơn vị xử lý không nhất thiết giống đơn vị lưu trữ. Dữ liệu có thể được lưu theo cột nhưng xử lý theo khối; có thể lưu thành các đối tượng nhưng xử lý từng trường trên toàn tập. Cần tách ba câu hỏi:

1. **Dữ liệu được lưu như thế nào?** AoS, SoA, bảng, cây, file hay cơ sở dữ liệu.
2. **Dữ liệu được đưa tới bộ xử lý như thế nào?** Một bản ghi, một khối, một trang hay một luồng.
3. **Phép biến đổi cần nhìn phạm vi nào?** Một phần tử, một nhóm hay toàn bộ dữ liệu.

Trong Data-Oriented Programming (DOP), ta mô tả dữ liệu bằng hợp đồng rõ ràng, tách phép xử lý khỏi cấu trúc dữ liệu và kiểm soát nơi có quyền thay đổi. Chọn đúng đơn vị xử lý giúp thực hiện các nguyên tắc đó mà vẫn cân nhắc chi phí cấp phát, bộ nhớ và hiệu năng.

## 2. Xử lý từng phần tử

Xử lý từng phần tử áp dụng một phép biến đổi cho mỗi bản ghi hoặc thực thể. Hàm nhận một đơn vị dữ liệu, kiểm tra điều kiện rồi trả kết quả hoặc cập nhật trạng thái theo hợp đồng.

Ví dụ tính điểm cuối cùng của một học viên:

~~~python
def final_score(assignment_score, exam_score):
    if not 0 <= assignment_score <= 100:
        raise ValueError("Điểm bài tập ngoài phạm vi")
    if not 0 <= exam_score <= 100:
        raise ValueError("Điểm thi ngoài phạm vi")
    return assignment_score * 0.4 + exam_score * 0.6

score = final_score(80, 90)
print(score)  # 86.0
~~~

Mỗi lần gọi xử lý một học viên. Cách này thể hiện rõ đầu vào, đầu ra và lỗi gắn với một phần tử.

### 2.1. Ưu điểm

- **Hợp đồng nhỏ và rõ:** hàm chỉ cần mô tả một bản ghi.
- **Lỗi dễ khoanh vùng:** có thể chỉ ra phần tử nào không hợp lệ.
- **Độ trễ phản hồi thấp:** có thể xử lý ngay khi một phần tử đến.
- **Dễ kiểm thử:** đầu vào nhỏ, kết quả cụ thể.
- **Có thể phân phối độc lập:** mỗi phần tử có thể được gửi tới worker khác nếu không phụ thuộc thứ tự hoặc trạng thái chung.
- **Bộ nhớ làm việc nhỏ:** không cần giữ cả tập dữ liệu nếu phép biến đổi không phụ thuộc phần tử khác.

### 2.2. Chi phí và giới hạn

Nếu xử lý một triệu phần tử bằng một triệu lần gọi qua nhiều tầng API, chi phí cố định của mỗi lần gọi có thể trở nên đáng kể. Chi phí đó có thể gồm:

- Gọi hàm, kiểm tra quyền và xác thực lặp lại.
- Chuyển đổi kiểu hoặc tạo đối tượng tạm cho từng phần tử.
- Gửi một request mạng hoặc một câu lệnh cơ sở dữ liệu cho mỗi bản ghi.
- Lập lịch một tác vụ riêng cho từng phần tử.
- Khóa và mở khóa trạng thái dùng chung quá thường xuyên.

Không phải mọi lời gọi hàm đều đắt. Trình biên dịch có thể inline hàm nhỏ; runtime có thể tối ưu vòng lặp. Vấn đề thường xuất hiện khi mỗi phần tử tạo thêm một **ranh giới thực thi** như một request mạng, transaction, task hoặc lần truy cập thiết bị.

### 2.3. Khi nào phù hợp?

Xử lý từng phần tử là lựa chọn tốt khi:

- Dữ liệu đến lẻ tẻ hoặc cần phản hồi ngay.
- Mỗi bản ghi có thể được xác thực và xử lý độc lập.
- Lỗi cần được cô lập theo từng phần tử.
- Công việc nhỏ, chi phí điều phối không đáng kể.
- Thao tác cần trạng thái hoặc tài nguyên riêng của một thực thể.

Ví dụ, khi người dùng thay đổi email, hệ thống có thể xác thực và xử lý một User ngay. Gom thay đổi của nhiều người dùng vào một lô không đem lại lợi ích nếu chúng không phát sinh cùng thời điểm và cần phản hồi tức thì.

## 3. Xử lý theo khối hoặc lô

Xử lý theo khối (chunk processing) chia tập dữ liệu thành những phần có giới hạn. Xử lý theo lô (batch processing) thực hiện một phép xử lý trên nhóm phần tử được thu thập hoặc chọn cùng nhau.

Hai khái niệm thường đi cùng nhau:

- **Chunk** nhấn mạnh cách chia dữ liệu thành các đoạn.
- **Batch** nhấn mạnh việc xử lý một nhóm phần tử trong một lần thực thi.

Một lô có thể được xác định bằng số phần tử, số byte, khoảng thời gian, một partition hoặc một nhóm có cùng khóa.

Ví dụ, cập nhật trạng thái 1.000 lượt ghi danh trong một lần gọi:

~~~python
def update_enrollment_batch(enrollments, new_status):
    updated = []
    for enrollment in enrollments:
        updated.append({
            "enrollment_id": enrollment["enrollment_id"],
            "status": new_status,
        })
    return updated

batch = [
    {"enrollment_id": "E-01", "status": "pending"},
    {"enrollment_id": "E-02", "status": "pending"},
]

result = update_enrollment_batch(batch, "active")
~~~

Hàm nhận một nhóm và trả một nhóm kết quả. Trong ví dụ, dữ liệu đầu vào không bị sửa; kết quả được tạo riêng. Với dữ liệu lớn, có thể xử lý từng chunk rồi ghi kết quả trước khi đọc chunk tiếp theo.

### 3.1. Lợi ích của batching

- **Khấu hao chi phí điều phối:** một lần gọi, một lần xác thực quyền hoặc một lần gửi request phục vụ nhiều phần tử.
- **Tận dụng truy cập tuần tự:** dữ liệu của một khối có thể được duyệt liên tiếp.
- **Giảm số lần ghi/đọc nhỏ:** cơ sở dữ liệu, file hoặc mạng thường hiệu quả hơn khi truyền khối phù hợp.
- **Tạo cơ hội vector hóa:** các phần tử cùng kiểu và cùng phép toán có thể được xử lý bằng SIMD.
- **Điều khiển bộ nhớ:** chỉ cần giữ một khối tại một thời điểm thay vì toàn bộ tập.
- **Điều phối song song có kiểm soát:** chia thành số lượng task vừa phải, thay vì tạo task cho từng phần tử.

### 3.2. Đánh đổi

- Phải chờ đủ phần tử hoặc hết thời gian gom lô, làm tăng độ trễ trước khi xử lý.
- Lỗi trong một phần tử có thể ảnh hưởng cả lô nếu không có chính sách cô lập.
- Lô lớn giữ nhiều bộ nhớ và có thể làm tăng thời gian GC.
- Cần xác định thứ tự trong lô và thứ tự giữa các lô.
- Retry cả lô có thể xử lý lặp những phần tử đã thành công.
- Một lô có thể tạo transaction dài, khóa lâu hoặc tải đột biến lên hệ thống phía sau.

### 3.3. Chọn giới hạn lô

Không có kích thước batch tối ưu chung. Một lô 10.000 phần tử có thể phù hợp với phép biến đổi số đơn giản, nhưng quá lớn đối với bản ghi chứa ảnh hoặc payload nhiều megabyte.

Nên giới hạn theo nhiều tiêu chí:

- **Số phần tử tối đa:** tránh lô có quá nhiều bản ghi nhỏ.
- **Tổng số byte tối đa:** tránh lô có ít bản ghi nhưng mỗi bản ghi rất lớn.
- **Thời gian gom tối đa:** tránh chờ vô hạn khi lưu lượng thấp.
- **Thời gian xử lý tối đa:** tránh transaction hoặc task chạy quá lâu.
- **Giới hạn của hệ thống đích:** số tham số SQL, kích thước request, quota hoặc giới hạn thông điệp.

Ví dụ cấu hình một bộ gom lô:

~~~text
Flush khi điều kiện đầu tiên xảy ra:
  số phần tử >= 500
  hoặc tổng payload >= 2 MiB
  hoặc thời gian chờ >= 100 ms
~~~

Các con số chỉ minh họa. Chúng phải được chọn bằng phép đo và giới hạn vận hành của hệ thống.

## 4. Xử lý toàn tập dữ liệu

Xử lý toàn tập (whole-dataset processing) áp dụng một phép toán cần quan sát phạm vi dữ liệu rộng hoặc toàn bộ tập đã xác định.

Ví dụ:

- Sắp xếp tất cả khóa học theo điểm đánh giá.
- Tính trung vị điểm của toàn bộ học viên trong một kỳ.
- Phát hiện trùng lặp toàn cục theo một khóa.
- Tạo thống kê phân phối hoặc chuẩn hóa theo giá trị lớn nhất/nhỏ nhất toàn tập.
- Kiểm tra một ràng buộc cần biết mọi phần tử liên quan.

Ví dụ tính điểm cao nhất:

~~~python
def normalize_scores(scores):
    if not scores:
        return []
    highest = max(scores)
    if highest == 0:
        return [0 for _ in scores]
    return [score / highest for score in scores]

print(normalize_scores([20, 40, 80]))
# [0.25, 0.5, 1.0]
~~~

Mỗi kết quả phụ thuộc giá trị cao nhất của cả tập. Không thể xử lý chính xác một phần tử mà không biết phần còn lại, trừ khi dùng một phép tính nhiều lượt hoặc có thống kê tổng hợp tương đương.

### 4.1. Ưu điểm

- Có thể áp dụng quy tắc cần thông tin toàn cục.
- Dễ xây dựng kết quả tổng hợp, xếp hạng hoặc kiểm tra tính duy nhất toàn tập.
- Có thể sắp xếp, nhóm hoặc lập chỉ mục một lần để phục vụ nhiều truy vấn.
- Một số thuật toán có thể tận dụng tốt dữ liệu nằm trong bộ nhớ và xử lý theo vector.

### 4.2. Chi phí và giới hạn

- Có thể cần nạp hoặc giữ toàn bộ dữ liệu trong bộ nhớ.
- Thời gian bắt đầu có kết quả thường lớn hơn so với xử lý từng phần tử.
- Một phép lỗi hoặc hủy có thể làm lãng phí phần công việc đã thực hiện.
- Khi dữ liệu vượt RAM, cần dùng external sort, partition, spill-to-disk hoặc thuật toán nhiều lượt.
- Nếu dữ liệu nguồn thay đổi trong khi xử lý, cần xác định snapshot nhất quán.

Whole-dataset không có nghĩa bắt buộc phải giữ mọi byte trong RAM. Một phép tính toàn cục có thể chạy nhiều lượt qua dữ liệu hoặc sử dụng các cấu trúc tổng hợp trung gian. Điều quan trọng là **ngữ nghĩa phép tính phụ thuộc toàn tập**, không phải cách triển khai phải nạp toàn bộ cùng lúc.

## 5. So sánh ba đơn vị xử lý

| Tiêu chí | Một phần tử | Một khối/lô | Toàn tập |
|---|---|---|---|
| Phạm vi một lần xử lý | Một bản ghi | Nhóm giới hạn | Toàn bộ phạm vi đã chọn |
| Độ trễ phần tử đầu tiên | Thường thấp | Có thể chờ gom lô | Thường cao hơn |
| Chi phí điều phối trên mỗi phần tử | Có thể cao | Được chia sẻ giữa các phần tử | Có thể thấp nếu một lần gọi lớn |
| Bộ nhớ làm việc | Nhỏ | Có giới hạn theo kích thước lô | Có thể lớn |
| Cô lập lỗi | Dễ theo phần tử | Cần chính sách theo lô/phần tử | Có thể ảnh hưởng toàn phép tính |
| Tính toàn cục | Hạn chế | Có thể theo nhóm | Phù hợp quy tắc toàn tập |
| Khả năng SIMD | Có thể khó nếu gọi riêng lẻ | Thường thuận lợi | Thuận lợi nếu layout và thuật toán phù hợp |
| Retry | Theo phần tử | Theo lô hoặc phần tử trong lô | Thường phải thiết kế checkpoint |
| Ví dụ | Cập nhật một hồ sơ | Nạp 500 bản ghi | Xếp hạng toàn bộ học viên |

Đây không phải ba lựa chọn loại trừ nhau. Một pipeline có thể:

1. Nhận từng sự kiện.
2. Gom thành batch trong 100 ms.
3. Ghi từng batch vào kho dữ liệu.
4. Chạy phép tổng hợp toàn tập vào cuối ngày.

Mỗi tầng có thể chọn đơn vị khác nhau theo yêu cầu riêng.

## 6. Chi phí cố định và độ hạt xử lý

Độ hạt (granularity) là kích thước công việc của một đơn vị thực thi. Công việc quá nhỏ có thể tốn nhiều chi phí điều phối; công việc quá lớn có thể khó cân bằng tải và phản hồi chậm.

### 6.1. Mô hình chi phí đơn giản

Giả sử có N phần tử, mỗi phần tử cần thời gian xử lý hữu ích t, mỗi lần gọi có chi phí cố định c. Nếu xử lý từng phần tử:

\[
T_{\mathrm{element}} \approx N(t+c).
\]

Nếu gom thành batch có kích thước B, số lần gọi xấp xỉ N/B:

\[
T_{\mathrm{batch}} \approx Nt + \frac{N}{B}c
                  + T_{\mathrm{batch\ overhead}}.
\]

Mô hình này bỏ qua cache, I/O, đồng bộ, độ lệch tải và các giới hạn khác. Nó chỉ cho thấy khi c đáng kể, tăng B có thể khấu hao chi phí cố định.

Ví dụ giả định:

- N = 100.000 phần tử.
- Công việc hữu ích t = 10 microsecond/phần tử.
- Chi phí cố định c = 50 microsecond/lần gọi.

| Cách gọi | Số lần gọi | Chi phí cố định tổng | Công việc hữu ích |
|---|---:|---:|---:|
| Từng phần tử | 100.000 | 5 giây | 1 giây |
| Batch 100 | 1.000 | 0,05 giây | 1 giây |
| Batch 1.000 | 100 | 0,005 giây | 1 giây |

Đây là ví dụ minh họa để thấy tác động của c. Trong thực tế, batch lớn có thể làm tăng bộ nhớ, thời gian chờ, retry và độ trễ; không thể kết luận batch càng lớn càng tốt.

### 6.2. Độ hạt và song song

Nếu tạo một task cho mỗi phần tử trong hàng triệu phần tử, hệ thống phải quản lý rất nhiều task và chi phí lập lịch có thể vượt công việc hữu ích.

Nếu tạo chỉ một task cho toàn bộ tập, có thể không tận dụng hết lõi hoặc khó phản hồi khi một phần dữ liệu có công việc nặng hơn nhiều.

Một chiến lược thường dùng là chia thành các chunk đủ lớn để công việc trong mỗi task vượt chi phí lập lịch, nhưng đủ nhỏ để phân phối tải tương đối đều.

~~~text
Tập 1.000.000 phần tử
        |
        +--> Chunk 0: 10.000 phần tử
        +--> Chunk 1: 10.000 phần tử
        +--> ...
        +--> Chunk 99: 10.000 phần tử

Worker pool xử lý các chunk theo năng lực sẵn có.
~~~

Kích thước chunk cần tính cả sự khác nhau về độ nặng. Nếu mỗi phần tử có thời gian xử lý rất khác nhau, chia đều số phần tử không đồng nghĩa chia đều thời gian. Dynamic scheduling hoặc chia chunk nhỏ hơn có thể giúp cân bằng tải, nhưng tăng overhead.

## 7. Bộ nhớ, locality và xử lý theo lô

Đơn vị xử lý ảnh hưởng đến lượng dữ liệu được đưa vào cache và thời gian dữ liệu được giữ trong bộ nhớ.

### 7.1. Làm việc với working set phù hợp

Working set là tập dữ liệu mà một giai đoạn xử lý thường xuyên cần truy cập. Nếu chunk quá lớn, working set có thể vượt cache và làm tăng cache miss. Nếu chunk quá nhỏ, chương trình phải lặp lại setup và điều phối quá nhiều lần.

Một batch tốt có thể:

- Đọc dữ liệu tuần tự.
- Tái sử dụng metadata hoặc tham số chung.
- Hạn chế tạo đối tượng trung gian.
- Giữ phần dữ liệu nóng gần nhau trong suốt một lượt xử lý.

### 7.2. AoS và SoA trong batch

AoS lưu trường theo thực thể:

~~~cpp
struct Sample {
    float temperature;
    float humidity;
    int sensor_id;
};
std::vector<Sample> samples;
~~~

SoA lưu theo trường:

~~~cpp
struct SamplesSoA {
    std::vector<float> temperature;
    std::vector<float> humidity;
    std::vector<int> sensor_id;
};
~~~

Nếu batch chỉ tính trung bình nhiệt độ, SoA có thể đọc một dãy temperature liên tục và không tải humidity hay sensor_id. Nếu mỗi phép xử lý cần cả ba trường của từng sensor, AoS có thể đơn giản và phù hợp hơn.

### 7.3. SIMD và phép xử lý đồng nhất

SIMD (Single Instruction, Multiple Data) thực hiện cùng một phép toán trên nhiều giá trị dữ liệu trong một lệnh vector. Nó thuận lợi khi:

- Các phần tử có kiểu dữ liệu đồng nhất.
- Phép biến đổi giống nhau trên nhiều phần tử.
- Dữ liệu nằm trong mảng liên tục hoặc layout phù hợp.
- Ít nhánh phân kỳ và ít phụ thuộc tuần tự.

Ví dụ, chuẩn hóa nhiệt độ cho một batch có thể là vòng lặp trên mảng số. Nhưng nếu mỗi phần tử có quy tắc khác nhau, gọi API bên ngoài hoặc truy cập cấu trúc đối tượng phức tạp, khả năng vector hóa giảm.

Batching tạo cơ hội cho SIMD nhưng không đảm bảo compiler sẽ vector hóa. Cần kiểm tra báo cáo vectorization/profiler và đo hiệu năng.

## 8. API theo từng phần tử, batch và toàn tập

API nên thể hiện rõ đơn vị đầu vào, kết quả, lỗi và quyền sở hữu.

### 8.1. API từng phần tử

~~~python
def validate_student(student):
    if not student["student_id"]:
        raise ValueError("Thiếu mã học viên")
    if student["age"] < 0:
        raise ValueError("Tuổi không hợp lệ")
    return True
~~~

Hợp đồng:

- Nhận đúng một bản ghi.
- Báo lỗi gắn với bản ghi đó.
- Không sửa dữ liệu đầu vào.
- Có thể gọi độc lập và thử lại riêng nếu thao tác có tính idempotent.

### 8.2. API batch

~~~python
def validate_students_batch(students):
    valid = []
    errors = []

    for index, student in enumerate(students):
        try:
            validate_student(student)
            valid.append(student)
        except (KeyError, TypeError, ValueError) as error:
            errors.append({
                "index": index,
                "student_id": student.get("student_id"),
                "message": str(error),
            })

    return valid, errors
~~~

Hợp đồng cần trả lời:

- Một lỗi có làm hủy cả batch không?
- Kết quả thành công có được ghi ngay hay chỉ khi cả batch hợp lệ?
- Thứ tự đầu ra có khớp thứ tự đầu vào không?
- Kết quả lỗi tham chiếu bằng index, ID hay khóa khác?
- Người gọi có thể gửi lại toàn batch không?

Trong ví dụ, batch tiếp tục xử lý phần tử sau khi một phần tử lỗi. Đây là chính sách **partial success**, không phải transaction nguyên tử.

### 8.3. API toàn tập

~~~python
def unique_student_ids(students):
    ids = [student["student_id"] for student in students]
    if len(ids) != len(set(ids)):
        raise ValueError("Có mã học viên trùng")
    return tuple(ids)
~~~

Hàm phải nhìn toàn bộ tập mới xác định được tính duy nhất toàn cục. Nếu xử lý theo từng batch riêng mà không duy trì tập ID đã thấy hoặc không có bước kiểm tra toàn cục, bản ghi trùng nằm ở hai batch khác nhau có thể không bị phát hiện.

### 8.4. Đặt tên để người gọi hiểu phạm vi

Tên API có thể làm rõ đơn vị:

| Tên gợi ý | Ý nghĩa |
|---|---|
| process_one_student | Một học viên |
| process_student_batch | Một nhóm học viên |
| rebuild_student_index | Toàn bộ nguồn học viên trong một phạm vi |
| calculate_course_statistics | Tập dữ liệu cần cho phép tổng hợp |

Tên không thay thế tài liệu hợp đồng. Cần nói rõ giới hạn số phần tử, tính nhất quán, thứ tự, quyền sửa, lỗi và khả năng retry.

## 9. Lỗi, transaction và khả năng thử lại

Đơn vị xử lý quyết định phạm vi ảnh hưởng khi lỗi xảy ra.

### 9.1. Từng phần tử: cô lập lỗi

Nếu cập nhật một học viên thất bại, hệ thống có thể báo lỗi cho ID đó và tiếp tục các học viên khác. Nhưng nếu thao tác có side effect, cần biết nó đã thành công một phần hay chưa.

Ví dụ, gửi email có thể đã gửi thành công nhưng client timeout trước khi nhận phản hồi. Thử lại mà không có idempotency key có thể gửi email hai lần.

### 9.2. Batch: partial success hay all-or-nothing

Hai hợp đồng phổ biến:

**Partial success**

- Mỗi phần tử có kết quả thành công/thất bại.
- Phần tử hợp lệ vẫn được chấp nhận dù phần tử khác lỗi.
- Cần báo cáo rõ từng lỗi và hỗ trợ retry phần tử thất bại.

**All-or-nothing**

- Cả batch được commit nếu mọi phần tử hợp lệ.
- Nếu một phần tử vi phạm điều kiện, toàn batch rollback.
- Cần transaction hoặc cơ chế tương đương để bảo đảm tính nguyên tử.

Không được gọi một batch là “atomic” chỉ vì nó được gửi trong một request. Một HTTP request có thể thực hiện nhiều side effect một phần trước khi lỗi.

### 9.3. Toàn tập: checkpoint và phục hồi

Một tác vụ toàn tập có thể chạy hàng giờ. Nếu lỗi ở 90%, khởi động lại từ đầu có thể rất tốn kém.

Các kỹ thuật thường dùng:

- **Checkpoint:** ghi nhận phạm vi hoặc partition đã hoàn tất.
- **Idempotency:** chạy lại một phần không tạo side effect trùng.
- **Staging:** ghi kết quả tạm rồi công bố sau khi kiểm tra.
- **Versioning:** gắn kết quả với revision đầu vào.
- **Compensation:** nếu không thể rollback, thực hiện hành động bù theo hợp đồng nghiệp vụ.

Nếu dữ liệu đầu vào thay đổi giữa hai lần chạy, checkpoint phải xác định rõ có tiếp tục trên revision cũ hay bắt đầu một phiên bản mới.

## 10. Thứ tự và phụ thuộc giữa các phần tử

Không phải phép biến đổi nào cũng độc lập.

### 10.1. Phần tử độc lập

Ví dụ đổi đơn vị từ Celsius sang Fahrenheit:

\[
F = C \times \frac{9}{5} + 32
\]

Mỗi phần tử có thể được xử lý riêng; batch chỉ là cách gom các phép biến đổi độc lập để giảm overhead và tăng locality.

### 10.2. Phép tính cần tổng hợp

Tính tổng hoặc trung bình có thể chia thành các tổng phụ theo chunk rồi kết hợp:

~~~python
def chunk_sum(values, chunk_size):
    partials = []
    for start in range(0, len(values), chunk_size):
        chunk = values[start:start + chunk_size]
        partials.append(sum(chunk))
    return sum(partials)
~~~

Đây là một dạng **map/reduce** đơn giản:

1. Chia dữ liệu thành chunk.
2. Tính kết quả từng chunk.
3. Kết hợp kết quả cục bộ.

Với phép cộng số nguyên không tràn, cách nhóm lại thường giữ cùng kết quả. Với số thực dấu phẩy động, thứ tự cộng có thể làm kết quả khác đôi chút do sai số làm tròn. Nếu nghiệp vụ yêu cầu kết quả tái lập chính xác, phải quy định thứ tự hoặc thuật toán cộng phù hợp.

### 10.3. Phép biến đổi phụ thuộc thứ tự

Một phép tính trạng thái tuần tự như tạo số dư sau mỗi giao dịch có thể phụ thuộc kết quả của giao dịch trước. Chia batch vẫn có thể thực hiện, nhưng không được xử lý các phần tử theo thứ tự tùy ý nếu điều đó thay đổi ngữ nghĩa.

Có thể phân vùng theo tài khoản để các giao dịch của cùng tài khoản giữ thứ tự, trong khi những tài khoản khác được xử lý song song. Đơn vị xử lý lúc này không đơn giản là một phần tử hay toàn tập mà là **một nhóm theo khóa có thứ tự riêng**.

## 11. Whole-dataset không đồng nghĩa nạp tất cả vào RAM

Một số phép toán cần thông tin toàn cục, nhưng có thể thực hiện bằng nhiều lượt hoặc cấu trúc tổng hợp.

### 11.1. Đếm và tổng

Có thể chia tập thành nhiều chunk, tính count/sum từng chunk rồi cộng các kết quả. Không cần giữ mọi bản ghi trong RAM cùng lúc nếu phép tính có thể kết hợp từ các kết quả cục bộ.

### 11.2. Trung vị và phân vị

Trung vị chính xác không thể chỉ lấy trung vị của từng chunk rồi lấy trung vị các trung vị. Cần giữ đủ thông tin để xác định thứ tự toàn cục, dùng thuật toán chọn, external sort hoặc cấu trúc dữ liệu phù hợp.

Nếu chấp nhận kết quả xấp xỉ, có thể dùng thuật toán sketch/summary cho percentile. Hợp đồng phải nêu sai số hoặc giới hạn chất lượng kết quả.

### 11.3. Sắp xếp

Nếu tập dữ liệu lớn hơn RAM, có thể:

1. Đọc từng chunk vừa bộ nhớ.
2. Sắp xếp chunk và ghi run đã sắp xếp ra đĩa.
3. Trộn nhiều run theo thứ tự.

Đây là external merge sort. Ngữ nghĩa vẫn là sắp xếp toàn tập, nhưng cách thực hiện dùng nhiều batch và I/O.

### 11.4. Kiểm tra duy nhất

Có thể xử lý theo batch nhưng cần một cấu trúc theo dõi khóa đã gặp trên toàn bộ phạm vi, hoặc sắp xếp theo khóa rồi kiểm tra các phần tử liền kề. Nếu tập khóa vượt RAM, có thể partition theo hash hoặc dùng cơ sở dữ liệu/đĩa làm nơi kiểm tra.

## 12. Backpressure và điều tiết tốc độ

Trong pipeline dữ liệu, tốc độ nguồn phát có thể cao hơn tốc độ bên nhận. Nếu tiếp tục gom batch không giới hạn, bộ nhớ đệm sẽ tăng mãi.

Ví dụ:

~~~text
Nguồn:       20.000 bản ghi/giây
Consumer:     5.000 bản ghi/giây
Chênh lệch:  15.000 bản ghi/giây
~~~

Nếu không có giới hạn, hàng đợi tăng thêm 15.000 bản ghi mỗi giây. Sau một thời gian, hệ thống có thể hết bộ nhớ hoặc độ trễ trở nên không chấp nhận được.

Chính sách điều tiết có thể gồm:

- Hàng đợi có dung lượng tối đa.
- Tạm dừng đọc nguồn khi hàng đợi đầy.
- Giảm tốc hoặc yêu cầu nguồn phát gửi chậm hơn nếu giao thức hỗ trợ.
- Ghi dữ liệu tạm ra đĩa.
- Từ chối, drop hoặc coalesce dữ liệu chỉ khi nghiệp vụ cho phép.

**Backpressure** không đơn giản là tăng kích thước batch. Nó là hợp đồng giữa producer và consumer về tốc độ, nhu cầu, dung lượng đệm và hành vi khi quá tải.

## 13. Xử lý song song và cân bằng tải

Batching có thể tạo công việc đủ lớn cho worker pool. Tuy nhiên, chia dữ liệu thành các chunk đều số phần tử không bảo đảm thời gian xử lý đều.

Ví dụ một số bản ghi cần truy vấn thêm dữ liệu hoặc giải mã payload lớn, trong khi phần còn lại chỉ cần phép cộng. Nếu chunk đầu chứa toàn bản ghi nặng, một worker có thể kéo dài toàn bộ tác vụ.

Các chiến lược:

- **Static partition:** chia cố định, overhead thấp và dễ dự đoán khi công việc đồng đều.
- **Dynamic scheduling:** worker lấy chunk tiếp theo khi sẵn sàng, giúp cân bằng tải tốt hơn.
- **Work stealing:** worker rảnh lấy công việc từ hàng đợi của worker khác.
- **Partition theo khóa:** giữ thứ tự và trạng thái riêng cho cùng một khóa.

Song song hóa có chi phí đồng bộ, lập lịch, trao đổi dữ liệu và kết hợp kết quả. Với batch quá nhỏ, chi phí này có thể lớn hơn lợi ích; với batch quá lớn, khả năng cân bằng tải giảm.

## 14. Liên hệ với ECS, SoA và SIMD

Trong Entity-Component-System (ECS), system thường áp dụng cùng một phép biến đổi lên nhóm entity có tập component phù hợp.

Ví dụ MovementSystem cần Position và Velocity. Nếu các component được tổ chức thành các chunk, system có thể:

1. Chọn chunk chứa đủ Position và Velocity.
2. Lấy các dãy dữ liệu liên quan.
3. Xử lý một nhóm entity trong cùng vòng lặp.
4. Ghi kết quả vào vùng được phép cập nhật.
5. Công bố trạng thái khi pha hoàn tất.

Đơn vị xử lý tự nhiên ở đây thường là **chunk**, dù phép toán bên trong vẫn tác động lên từng entity.

### 14.1. Vì sao chunk phù hợp?

- Giảm chi phí truy vấn component cho từng entity.
- Giữ working set ở phạm vi có thể kiểm soát.
- Tận dụng dữ liệu liên tục trong chunk.
- Cho phép chia công việc giữa worker.
- Tạo điều kiện cho vòng lặp SIMD.

### 14.2. Chọn chunk theo layout và phần cứng

Chunk quá nhỏ có thể tạo nhiều lần lặp và overhead điều phối. Chunk quá lớn có thể làm working set vượt cache, tăng thời gian giữ dữ liệu và làm giảm cân bằng tải.

Kích thước tốt phụ thuộc:

- Số byte của component được system dùng.
- Số entity mỗi chunk.
- Cache và kiến trúc phần cứng.
- Số worker và cách phân phối.
- Chi phí chuyển trạng thái giữa các pha.

Không có một kích thước chunk chuẩn cho mọi ECS.

### 14.3. Batch có thể là đơn vị của API, chunk là đơn vị của runtime

Một API có thể nhận batch 10.000 entity nhưng runtime chia thành các chunk 256 entity để xử lý. Người gọi quan tâm kết quả của batch; runtime quan tâm working set và lập lịch.

Đây là lý do nên tách **hợp đồng bên ngoài** khỏi **chiến lược thực thi bên trong**. API không nhất thiết để lộ kích thước chunk vật lý nếu đó không phải cam kết mà client cần dựa vào.

## 15. Bảng quyết định

| Tình huống | Đơn vị khởi đầu nên cân nhắc | Lý do | Điều phải kiểm soát |
|---|---|---|---|
| Người dùng đổi một thuộc tính | Một phần tử | Phản hồi tức thì, phạm vi lỗi nhỏ | Xác thực và quyền cập nhật |
| Nạp nhiều bản ghi từ tệp | Batch/chunk | Giảm số lần I/O và giới hạn RAM | Kích thước lô, retry, lỗi từng dòng |
| Tính tổng dữ liệu lớn | Chunk + reduce | Có thể tổng hợp từng phần | Tràn số, sai số, kết hợp kết quả |
| Kiểm tra ID duy nhất toàn cục | Toàn tập về ngữ nghĩa; có thể partition khi thực thi | Phải phát hiện trùng giữa các phần | Chỉ mục/partition và snapshot nguồn |
| Cập nhật vị trí mọi entity mỗi frame | Chunk trong ECS | Truy cập đồng nhất, có thể SIMD | Component đồng bộ và ranh giới pha |
| Gửi email cho từng người | Một phần tử hoặc batch theo nhà cung cấp | Cần giới hạn API và xử lý lỗi | Idempotency, quota, partial success |
| Xuất hàng triệu bản ghi | Stream theo batch | Giới hạn bộ nhớ và trả dữ liệu dần | Cursor, backpressure, resume |
| Xếp hạng toàn bộ học viên | Toàn tập về ngữ nghĩa | Cần so sánh toàn cục | Snapshot, sort, tie-breaking |

## 16. Quy trình chọn đơn vị xử lý

Khi thiết kế một pipeline, hãy trả lời theo thứ tự:

1. **Phép biến đổi cần phạm vi nào?** Một phần tử độc lập, một nhóm có cùng khóa hay toàn bộ tập?
2. **Độ trễ phản hồi quan trọng tới đâu?** Có thể chờ gom lô hay phải xử lý ngay?
3. **Chi phí cố định ở đâu?** Gọi hàm, request, transaction, lập lịch, xác thực hay cấp phát?
4. **Kích thước dữ liệu mỗi phần tử ra sao?** Giới hạn theo số lượng và tổng byte, không chỉ số bản ghi.
5. **Có thể xử lý độc lập hoặc song song không?** Có phụ thuộc thứ tự, trạng thái chung hoặc khóa không?
6. **Khi lỗi xảy ra, phạm vi rollback/retry là gì?** Phần tử, batch hay toàn tác vụ?
7. **Nguồn có thay đổi trong lúc xử lý không?** Cần snapshot hoặc revision nào?
8. **Bộ nhớ và tốc độ nguồn/đích có giới hạn không?** Có cần backpressure, checkpoint hoặc spill-to-disk?
9. **Mẫu truy cập phù hợp layout nào?** AoS, SoA, chunk hoặc chỉ mục?
10. **Đo những chỉ số nào?** Throughput, latency, p95/p99, byte cấp phát, cache miss, thời gian I/O và tỷ lệ retry.

Chọn một cách triển khai đơn giản trước, sau đó đo trên dữ liệu đại diện. Nếu tối ưu batch, hãy đo cả thời gian gom lô và chờ lô, không chỉ thời gian xử lý sau khi batch đã đầy.

## 17. Những lỗi thiết kế thường gặp

### Xử lý một phần tử qua một request mạng cho mỗi bản ghi

Nếu API phía sau hỗ trợ batch, một request cho mỗi phần tử có thể lặp lại overhead kết nối, xác thực và serialization. Tuy nhiên, gom lô phải tôn trọng giới hạn payload, quota và chính sách lỗi.

### Batch quá lớn vì muốn giảm số lần gọi

Batch lớn có thể tăng bộ nhớ đỉnh, thời gian transaction, độ trễ và chi phí retry. Giới hạn theo số phần tử, byte và thời gian.

### Xử lý từng chunk nhưng giả định tính duy nhất toàn cục

Hai ID trùng nhau ở hai chunk khác nhau sẽ không bị phát hiện nếu mỗi chunk chỉ kiểm tra nội bộ. Cần chỉ mục toàn cục, partition theo khóa hoặc bước kiểm tra hợp nhất.

### Gọi toàn tập nhưng nạp tất cả vào RAM

Whole-dataset là phạm vi logic, không phải yêu cầu vật lý phải giữ tất cả dữ liệu trong bộ nhớ. Dùng nhiều lượt, external sort, partition hoặc tổng hợp từng phần khi phù hợp.

### Không xác định partial success

Nếu batch có 999 phần tử thành công và một phần tử lỗi, người gọi cần biết có thể gửi lại toàn bộ hay chỉ phần lỗi. Thiếu ID kết quả và idempotency có thể gây side effect trùng.

### Chia song song theo số phần tử mà bỏ qua độ nặng

Chunk có cùng số phần tử nhưng payload hoặc chi phí xử lý khác nhau có thể gây lệch tải. Cân nhắc chia theo byte, chi phí ước lượng hoặc dynamic scheduling.

### Để hàng đợi tăng không giới hạn

Producer nhanh hơn consumer sẽ làm backlog tăng liên tục. Phải đặt giới hạn, điều tiết hoặc định nghĩa hành vi từ chối/drop phù hợp nghiệp vụ.

### Tối ưu batch nhưng bỏ qua locality

Gom nhiều đối tượng rời rạc vào một danh sách không tự tạo dữ liệu liên tục. Layout, cách truy cập và cách xử lý cần được thiết kế cùng nhau.

## 18. Bài tập tự kiểm tra

### Bài 1. Chọn đơn vị xử lý

Một dịch vụ cần cập nhật trạng thái của 50.000 đơn hàng sau khi đối soát cuối ngày. API phía kho dữ liệu hỗ trợ cập nhật tối đa 500 ID trong một request. Hãy chọn đơn vị xử lý và nêu cách xử lý phần tử lỗi.

**Gợi ý:** Chia thành batch không quá 500 ID, đồng thời quy định partial success hay all-or-nothing, lưu kết quả theo ID và chỉ retry phần thất bại khi thao tác idempotent.

### Bài 2. Khi nào cần toàn tập?

Một hệ thống cần phát hiện mã học viên trùng trong tệp 5 triệu dòng. Nếu chia thành 100 chunk và mỗi chunk chỉ kiểm tra trùng nội bộ, có thể bỏ sót trường hợp nào? Hãy đề xuất cách xử lý.

**Gợi ý:** Hai mã trùng nằm ở hai chunk khác nhau. Cần tập khóa toàn cục, partition theo hash của ID hoặc sắp xếp theo ID rồi kiểm tra liền kề.

### Bài 3. Ước lượng chi phí cố định

Có 200.000 phần tử; công việc hữu ích là 5 microsecond/phần tử và chi phí mỗi lần gọi là 20 microsecond. Theo mô hình đơn giản, hãy tính chi phí cố định nếu xử lý từng phần tử và nếu batch 1.000 phần tử.

**Đáp án:** Từng phần tử: 200.000 × 20 microsecond = 4 giây. Batch 1.000: 200 lần gọi × 20 microsecond = 0,004 giây. Chưa tính overhead riêng của batch và thời gian gom lô.

### Bài 4. Xử lý theo lô có thể làm tăng độ trễ thế nào?

Một hệ thống gom sự kiện tối đa 1.000 phần tử hoặc 500 ms rồi mới xử lý. Khi lưu lượng thấp chỉ có một sự kiện trong 500 ms, sự kiện đó có thể phải chờ bao lâu? Hãy đề xuất cách cân bằng.

**Gợi ý:** Có thể chờ gần 500 ms trước khi flush; giảm thời gian tối đa, flush sớm theo độ tuổi phần tử hoặc có chế độ xử lý ngay cho sự kiện cần độ trễ thấp.

### Bài 5. Chọn chunk cho ECS

Một MovementSystem cập nhật hai triệu entity. Mỗi entity cần 16 byte dữ liệu vị trí và 16 byte vận tốc. Hãy tính lượng dữ liệu logic cần đọc/ghi cho một lượt nếu đọc 32 byte và ghi 16 byte mỗi entity; nêu lý do kích thước chunk không thể chọn chỉ từ phép tính này.

**Đáp án:** 2.000.000 × (32 + 16) byte = 96.000.000 byte, khoảng 96 MB theo đơn vị thập phân. Chunk còn phụ thuộc cache, số component thực tế, số worker, overhead, alignment và mẫu truy cập.

### Bài 6. Phân biệt batch và whole-dataset

Một hệ thống tính tổng điểm bằng cách chia thành chunk, tính tổng từng chunk rồi cộng các tổng phụ. Đây là xử lý batch hay toàn tập? Giải thích.

**Gợi ý:** Về triển khai, dùng batch/chunk; về ngữ nghĩa, phép tính tổng áp dụng trên toàn tập. Hai khái niệm mô tả hai tầng khác nhau.

### Bài 7. Retry an toàn

Một batch 100 lệnh thanh toán bị timeout sau khi gửi; máy chủ đã xử lý 70 lệnh nhưng client không biết những lệnh nào thành công. Hãy nêu hợp đồng hoặc cơ chế cần có để retry không thu tiền hai lần.

**Gợi ý:** ID thao tác duy nhất/idempotency key cho từng lệnh, truy vấn trạng thái theo ID, kết quả từng phần tử và quy tắc retry.

### Bài 8. Backpressure

Producer phát 12.000 sự kiện/giây, consumer xử lý 4.000 sự kiện/giây. Nếu hàng đợi không giới hạn, backlog tăng bao nhiêu mỗi giây? Nêu hai chính sách có thể áp dụng.

**Đáp án:** Tăng 8.000 sự kiện/giây. Có thể giới hạn queue và làm chậm producer, ghi tạm ra đĩa, hoặc từ chối/drop/coalesce nếu nghiệp vụ cho phép.

### Bài 9. Phép tính có phụ thuộc thứ tự

Một tài khoản có chuỗi giao dịch cộng/trừ số dư. Vì sao không thể tùy ý chia các giao dịch của cùng tài khoản cho nhiều worker rồi cộng kết quả? Hãy đề xuất cách partition.

**Gợi ý:** Trạng thái sau giao dịch phụ thuộc trạng thái trước. Giữ thứ tự theo tài khoản và xử lý song song giữa các tài khoản khác nhau.

### Bài 10. Đo batch size

Một nhóm tăng batch từ 100 lên 5.000 phần tử. Throughput tăng 15%, nhưng p99 tăng gấp đôi và bộ nhớ đỉnh tăng 4 lần. Hãy nêu các yếu tố cần cân nhắc trước khi giữ thay đổi.

**Gợi ý:** SLA độ trễ, bộ nhớ giới hạn, thời gian gom lô, thời gian xử lý, retry, cân bằng tải và liệu throughput tăng có đáp ứng mục tiêu nghiệp vụ hay không.

## Tổng kết

**Xử lý từng phần tử** phù hợp với công việc độc lập, cần phản hồi nhanh và cô lập lỗi. **Xử lý theo khối/lô** khấu hao chi phí điều phối, tăng cơ hội truy cập tuần tự và SIMD, đồng thời giữ bộ nhớ trong giới hạn nếu chọn kích thước hợp lý. **Xử lý toàn tập** cần thiết khi phép biến đổi phụ thuộc thông tin toàn cục, nhưng không bắt buộc phải nạp toàn bộ dữ liệu vào RAM cùng lúc.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy chọn đơn vị xử lý từ hợp đồng nghiệp vụ và mẫu truy cập: phần tử nào độc lập, nhóm nào cần xử lý cùng nhau, phép toán nào cần toàn cục. Sau đó quy định kích thước, thứ tự, lỗi, retry, ownership và backpressure; kết hợp AoS/SoA, chunk, ECS và SIMD khi phù hợp. Đo cả chi phí gom lô lẫn xử lý và kiểm tra tính đúng đắn trước khi chốt thiết kế.
