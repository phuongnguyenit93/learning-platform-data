# Chọn biểu diễn lưu trữ theo nhu cầu truy vấn thực tế

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Bắt đầu từ **các câu hỏi dữ liệu thực sự cần trả lời** rồi mới chọn mô hình lưu trữ, định dạng file, chỉ mục và bố trí trong bộ nhớ.
- Phân biệt **biểu diễn logic**, **biểu diễn vật lý**, **cấu trúc truy cập** và **đường xử lý truy vấn**; hiểu rằng chọn SQL hay NoSQL chưa đủ để mô tả layout.
- So sánh **hướng hàng (row-oriented/AoS)**, **hướng cột (column-oriented/SoA)**, khóa–giá trị, document, bảng quan hệ và định dạng phân tích.
- Đánh giá truy vấn theo **điểm truy cập, chọn lọc, số cột cần đọc, cách sắp xếp, nhóm/tổng hợp, tần suất ghi, độ mới của dữ liệu và tính nhất quán**.
- Thiết kế chỉ mục, khóa sắp xếp, phân vùng, cache hoặc materialized view dựa trên workload và biết chi phí duy trì của chúng.
- Nhận ra khi nào **chuẩn hóa dữ liệu**, **phi chuẩn hóa có kiểm soát** hoặc giữ nhiều projection sẽ phù hợp hơn một biểu diễn duy nhất.
- Vận dụng trong **DATA_ORIENTED_PROGRAMMING** để tổ chức dữ liệu nóng/lạnh, xử lý theo lô, SoA, ECS, SIMD và giảm cấp phát không cần thiết.
- Lập bộ kiểm thử độ đúng đắn và benchmark truy vấn có căn cứ, sử dụng kế hoạch thực thi và số liệu vận hành để điều chỉnh lựa chọn.

Bài thuộc chương **Lưu trữ và truy vấn** của module **DATA_ORIENTED_PROGRAMMING**. Module khuyến khích đặt dữ liệu và hợp đồng lên trước: biểu diễn rõ, giảm trạng thái biến đổi chia sẻ, tách phép xử lý khỏi mô hình dữ liệu, rồi cân nhắc tính cục bộ, ECS, batch và SIMD. Trong lưu trữ, điều đó dẫn đến một nguyên tắc: **chọn cách tổ chức dữ liệu từ mẫu truy vấn thật và những bất biến phải giữ, không từ tên một công nghệ đang phổ biến**.

## 1. Tình huống: cùng một triệu bản ghi, ba câu hỏi rất khác nhau

Giả sử một nền tảng học tập có một triệu bản ghi tiến độ:

~~~json
{
  "tenantId": "T-01",
  "studentId": "S-019",
  "courseId": "C-088",
  "progressPercent": 75,
  "updatedAt": "2026-12-10T08:15:00Z",
  "displayName": "Minh An",
  "description": "Ghi chú học tập của học viên"
}
~~~

Hệ thống thường thực hiện:

1. **Tra cứu một học viên:** lấy tiến độ của S-019 trong tenant T-01.
2. **Hiển thị bảng xếp hạng:** lấy 20 học viên tiến độ cao nhất của khóa C-088.
3. **Lập báo cáo:** tính trung bình tiến độ của hàng triệu bản ghi theo khóa học.

Nếu lưu một triệu object rời rạc rồi quét toàn tập cho mọi yêu cầu, kết quả có thể đúng nhưng tốn công. Nếu đưa tất cả vào một kho cột để tối ưu báo cáo, phép cập nhật đơn lẻ liên tục có thể gặp chi phí khác. Nếu thêm quá nhiều chỉ mục để tăng tốc mọi câu truy vấn, đường ghi và dung lượng đĩa lại đắt lên.

**Không có một biểu diễn luôn tốt nhất.** Ta cần biết truy vấn nào nhiều, truy vấn nào quan trọng, dữ liệu thay đổi ra sao và kết quả phải nhất quán ở mức nào.

### 1.1. Câu hỏi trước khi chọn công nghệ

- Có bao nhiêu bản ghi? Chúng tăng nhanh đến đâu?
- Phần lớn yêu cầu là tra **một khóa**, một **khoảng** hay quét **toàn tập**?
- Truy vấn lấy **vài cột** hay gần như toàn bộ bản ghi?
- Có yêu cầu **ORDER BY**, top-k, join, filter phức tạp hay aggregate?
- Dữ liệu chủ yếu **đọc**, **ghi bổ sung**, hay **cập nhật/xóa** liên tục?
- Độ trễ mục tiêu là mili giây, giây hay xử lý theo batch?
- Báo cáo có thể chậm hơn dữ liệu nguồn bao lâu?
- Có cần transaction, ràng buộc duy nhất, thứ tự sự kiện hoặc audit?
- Những trường nào nóng, trường nào ít được chạm đến?
- Có giới hạn về RAM, bộ nhớ tiến trình, lưu trữ, network hoặc chi phí vận hành không?

Một quyết định có thể thay đổi sau khi số liệu thực tế khác giả định ban đầu. Vì vậy thiết kế tốt cần **đo được và thay đổi được**, không chỉ có sơ đồ đẹp.

## 2. Phân biệt mô hình logic, bố trí vật lý và đường truy cập

Ba khái niệm liên quan nhưng khác nhau:

| Tầng | Mô tả | Ví dụ |
|---|---|---|
| **Mô hình logic** | Thực thể, quan hệ, khóa và bất biến nghiệp vụ | Một học viên ghi danh nhiều khóa; tiến độ 0–100 |
| **Biểu diễn/lưu trữ vật lý** | Các byte/bản ghi/cột được tổ chức và nén thế nào | Heap row, column chunk, file Parquet, mảng SoA |
| **Đường truy cập** | Truy vấn định vị và xử lý dữ liệu thế nào | B-tree index, hash lookup, partition pruning, full scan |

Một database quan hệ **không nhất thiết** có một bố trí vật lý duy nhất. Nhiều hệ quản trị OLTP thường tối ưu theo hàng, trong khi nhiều engine phân tích tổ chức dữ liệu theo cột. Tương tự, một document store có thể có chỉ mục theo field; nó không phải lúc nào cũng quét mọi document.

### 2.1. Logic giống nhau, physical layout có thể khác

Một bản ghi:

~~~text
(student_id, course_id, progress, updated_at)
~~~

Có thể lưu như:

~~~text
Row layout:
  [S-01 | C-01 | 40 | t1]
  [S-02 | C-01 | 60 | t2]
  [S-03 | C-02 | 90 | t3]
~~~

Hoặc:

~~~text
Column layout:
  student_ids[]   [S-01 S-02 S-03]
  course_ids[]    [C-01 C-01 C-02]
  progresses[]    [40   60   90  ]
  timestamps[]    [t1   t2   t3  ]
~~~

Cả hai có thể biểu diễn cùng các hàng nếu được giữ đúng mapping. Nhưng đường thực thi quét **progresses[]** khác với đường đọc toàn bộ một bản ghi.

### 2.2. Logical query không mô tả đủ chi phí

Hai chương trình cùng viết “lấy tiến độ học viên S-01” có thể thực thi rất khác:

~~~text
Phương án A: quét N phần tử và so studentId.
Phương án B: dùng index key -> row rồi đọc một bản ghi.
Phương án C: lấy document bằng composite key.
~~~

Kết quả logic giống nhau nhưng số bản ghi/byte được đọc có thể chênh lệch rất lớn.

### 2.3. Phải xác định đơn vị đo

Không chỉ hỏi “query mất 20 ms”. Hãy đo:

- Số bản ghi kiểm tra và số bản ghi trả về.
- Số byte thực sự phải đọc/giải nén/truyền.
- Số lần I/O, cache miss, network round-trip.
- CPU thời gian parse, filter, sort, join và aggregate.
- Độ trễ p50/p95/p99 dưới tải đồng thời.
- Chi phí ghi và duy trì các chỉ mục/projection.

## 3. Xây một bản mô tả workload truy vấn

Một cách hữu ích là lập bảng **truy vấn → tần suất → mục tiêu → ràng buộc**:

| Mẫu | Đường lọc/khóa | Cột cần dùng | Tần suất minh họa | Mục tiêu |
|---|---|---|---|---|
| Q1. Tiến độ một học viên | tenantId + studentId | courseId, progress, updatedAt | 10.000 lần/phút | Độ trễ thấp |
| Q2. Top học viên theo khóa | tenantId + courseId; sort progress DESC | studentId, progress | 1.000 lần/phút | Top 20 nhanh |
| Q3. Báo cáo theo khóa học | group by courseId | courseId, progress | 1 lần/giờ | Quét/tổng hợp tốt |
| Q4. Xem hồ sơ đầy đủ | tenantId + studentId | mọi trường kể cả displayName | 100 lần/phút | Đọc một bản ghi |
| W1. Cập nhật tiến độ | tenantId + studentId + courseId | progress, updatedAt | 20.000 lần/phút | Ghi đúng, ổn định |

**Các tần suất chỉ là dữ liệu giả định phục vụ bài học**, không phải số liệu thật của một hệ thống.

### 3.1. Thu thập workload từ đâu?

- Truy vấn chậm và thông tin query plan trong cơ sở dữ liệu.
- Telemetry theo endpoint, loại request và số bản ghi được trả.
- Log truy vấn đã được ẩn thông tin nhạy cảm.
- Số lần đọc/ghi cache, tỷ lệ cache hit/miss.
- Job ETL/batch và lịch báo cáo.
- Tải dự kiến từ sự kiện sản phẩm hay chiến dịch.

Không dùng một mẫu 100 bản ghi tự tạo để kết luận layout tối ưu cho 100 triệu bản ghi ngoài thực tế.

### 3.2. Ba phép quan sát rất quan trọng

**Điểm truy cập (access path):** đa số truy vấn bắt đầu bằng khóa hay bằng điều kiện chọn nhiều bản ghi?

**Tập trường cùng được đọc (co-access):** có thường xuyên cần cả hồ sơ, hay chỉ vài trường số?

**Mức cập nhật (write pattern):** dữ liệu có được append liên tục, cập nhật theo khóa, hay ghi theo lô?

Các câu trả lời dẫn đến lựa chọn row/column, index, projection và retention khác nhau.

## 4. Row-oriented: tốt khi đọc/ghi nhiều trường cùng một bản ghi

**Row-oriented storage** đặt dữ liệu của cùng một bản ghi gần nhau ở tầng lưu trữ hoặc bộ nhớ.

~~~text
Row 0: [id0 | course0 | progress0 | updated0 | name0]
Row 1: [id1 | course1 | progress1 | updated1 | name1]
Row 2: [id2 | course2 | progress2 | updated2 | name2]
~~~

### 4.1. Điểm mạnh

- Phù hợp khi đọc nhiều field của **một bản ghi**.
- Thuận tiện cho thao tác chèn/cập nhật theo khóa và transaction.
- Có thể tận dụng index để lấy một hoặc vài row.
- Diễn đạt quan hệ và ràng buộc trong OLTP tự nhiên.

Ví dụ trang hồ sơ học viên cần ID, tên, khóa học, trạng thái, điểm và thời gian cập nhật trong một request.

### 4.2. Điểm đánh đổi

Nếu chỉ cần tính trung bình **progress** trên một triệu row, engine hướng hàng có thể phải đọc hoặc bỏ qua nhiều byte không liên quan, tùy cách bố trí page, index và engine.

Một record có nhiều trường văn bản lớn làm working set tăng nếu các trường ấy nằm trên đường đọc dữ liệu nóng. Database có thể dùng cơ chế lưu trường lớn ở nơi khác, nhưng mức chi phí phải kiểm tra theo hệ quản trị.

### 4.3. AoS là một tương đồng trong bộ nhớ

Trong **Array of Structures (AoS)**:

~~~cpp
struct Enrollment {
    int studentId;
    int courseId;
    float progress;
    long updatedAt;
};

std::vector<Enrollment> rows;
~~~

Một vector các struct C++ thường lưu bản ghi liên tục. Phép xử lý cần phần lớn trường một enrollment có thể tận dụng locality. Nhưng quét chỉ trường **progress** sẽ đi theo stride của record thay vì đọc một mảng float thuần liên tiếp.

**Lưu ý:** AoS/SoA trong RAM và row/column storage của database có điểm tương đồng về locality, nhưng không phải hai cặp khái niệm hoàn toàn đồng nhất. Database còn có page, compression, MVCC, index và buffer cache.

## 5. Column-oriented: tốt khi quét vài cột trên rất nhiều hàng

**Column-oriented storage** đặt giá trị cùng cột gần nhau, thường theo các chunk/row group:

~~~text
studentId column:  [S01 S02 S03 S04 ...]
courseId column:   [C01 C01 C02 C01 ...]
progress column:   [ 40  65  80  70 ...]
updatedAt column:  [ t1  t2  t3  t4 ...]
~~~

### 5.1. Khi nào có lợi?

- Truy vấn đọc **ít cột** trong một bảng có rất nhiều trường.
- Báo cáo, lọc và aggregate trên hàng triệu bản ghi.
- Nhiều giá trị đồng loại, dễ áp dụng compression theo cột.
- Vectorized execution theo batch/column chunk.
- Truy vấn đọc nhiều hơn ghi cập nhật từng row, tùy engine.

Ví dụ:

~~~sql
SELECT course_id, AVG(progress_percent)
FROM enrollments
GROUP BY course_id;
~~~

Nếu lưu cột liên tục, engine có thể chỉ cần đọc **course_id** và **progress_percent** thay vì toàn bộ thông tin cá nhân.

### 5.2. Compression theo cột

Giá trị một cột thường có phân phối tương đồng. Có thể tận dụng:

- **Dictionary encoding** cho courseId hoặc trạng thái có ít giá trị khác nhau.
- **Run-length encoding** nếu nhiều giá trị lặp liên tiếp.
- **Delta encoding** cho dãy số/thời gian có tính liên tiếp phù hợp.
- **Bit packing** cho miền số nguyên nhỏ.
- Các thuật toán nén chung sau encoding.

Hiệu quả phụ thuộc phân phối dữ liệu, cách sắp xếp, engine và kích thước chunk. Không được mặc định “lưu cột nén hơn trong mọi tình huống”.

### 5.3. Chi phí khi cập nhật từng record

Nếu cần thay đổi tiến độ của một học viên liên tục, nhiều cột vật lý hoặc file phân tích không tối ưu cho việc sửa trực tiếp một hàng nhỏ.

Một số hệ columnar có cơ chế delta store, update log hoặc compaction; vì vậy **cột không có nghĩa hoàn toàn không cập nhật được**. Nhưng cách xử lý và write amplification thường khác engine OLTP hướng hàng.

### 5.4. SoA trong RAM

Với **Structure of Arrays (SoA)**:

~~~cpp
struct EnrollmentColumns {
    std::vector<int> studentIds;
    std::vector<int> courseIds;
    std::vector<float> progresses;
    std::vector<long> updatedAt;
};
~~~

Một kernel tính điểm trung bình chỉ cần mảng **progresses**; một filter có thể đọc thêm **courseIds**. Điều này gần với các đường xử lý vectorized ở hệ columnar.

**Bất biến:** mọi cột phải có cùng số hàng theo hợp đồng và chỉ số i phải mô tả cùng enrollment. Nếu một cột bị sort riêng, dữ liệu có thể sai dù mỗi mảng vẫn hợp lệ.

## 6. Row và column không phải hai lựa chọn loại trừ hoàn toàn

Một ứng dụng có thể lưu:

~~~text
OLTP source (row-oriented, ghi theo khóa)
         |
         +--> Truy vấn hồ sơ và cập nhật tiến độ
         |
         v
CDC / batch / streaming ETL
         |
         v
Analytical projection (column-oriented)
         |
         +--> Báo cáo nhóm và quét dữ liệu lớn
~~~

Đây là một thiết kế **nhiều biểu diễn cho những workload khác nhau**. Nó giảm buộc một hệ thống duy nhất phải tối ưu cả transaction nhỏ lẫn scan lớn.

Đánh đổi:

- Dữ liệu bị nhân bản một phần.
- Cần quy tắc đồng bộ, độ trễ cập nhật và kiểm soát lỗi.
- Chi phí hạ tầng và vận hành cao hơn.
- Truy vấn báo cáo có thể thấy trạng thái cũ hơn OLTP.

Phải xác định **nguồn sự thật** và **freshness SLA**, không để hai bản lưu bị sửa độc lập theo cách mâu thuẫn.

### 6.1. Cách chọn sơ bộ

| Workload chủ đạo | Biểu diễn đáng thử trước | Điều cần kiểm tra |
|---|---|---|
| Đọc/ghi một record theo khóa | Row-oriented + index | Transaction, lock, write latency |
| Quét vài cột trên N row lớn | Column-oriented/SoA | Scan bytes, compression, vectorization |
| Đọc cả hồ sơ theo ID | Row/document/key-value | Ràng buộc, độ lớn record, read amplification |
| Báo cáo theo ngày trên dữ liệu append | File columnar + partition | Retention, late data, compaction |
| Nhiều workload rất khác nhau | OLTP + analytical projection | Pipeline đồng bộ và stale-read contract |

## 7. Khóa–giá trị: tối ưu truy xuất theo key, không tự giỏi mọi truy vấn

**Key-value storage** phù hợp khi đã biết khóa và cần lấy một giá trị:

~~~text
Key:
  tenant:T-01:student:S-019:course:C-088

Value:
  {progress:75, updatedAt:"..."}
~~~

### 7.1. Điểm mạnh

- Lookup đơn giản theo key.
- Dễ xác định vòng đời, TTL hoặc cache theo key nếu hệ thống hỗ trợ.
- Phù hợp với state cache, session, mapping entity ID → state.

### 7.2. Hạn chế

Nếu cần “tất cả học viên có progress trên 80, sắp xếp theo updatedAt”, một kho chỉ có primary key không tự cung cấp đường truy cập ấy.

Có thể cần:

- Secondary index.
- Sorted set hoặc cấu trúc phụ.
- Materialized view.
- Quét toàn bộ giá trị và lọc.

Những cấu trúc phụ phải được duy trì khi nguồn thay đổi. **Key lookup nhanh không suy ra filter/sort/aggregate nhanh**.

### 7.3. Khóa phải đúng ranh giới nghiệp vụ

Với multi-tenant, chỉ dùng **studentId** có thể không đủ nếu cùng ID tồn tại ở hai tenant. Một key như **(tenantId, studentId, courseId)** thường rõ miền duy nhất hơn.

Nhưng đưa mọi field vào key có thể làm phức tạp việc đổi tên và cập nhật. Nên chọn **định danh logic ổn định**, tránh dùng các trường mô tả dễ đổi như displayName làm khóa chính.

## 8. Document: hữu ích cho dữ liệu có cấu trúc lồng nhau và mẫu đọc theo aggregate

Một document JSON có thể chứa thông tin học viên:

~~~json
{
  "studentId": "S-019",
  "displayName": "Minh An",
  "enrollments": [
    {"courseId": "C-088", "progress": 75},
    {"courseId": "C-102", "progress": 20}
  ]
}
~~~

### 8.1. Khi nào đáng thử?

- Các trường thường được **đọc cùng nhau** trong một aggregate.
- Cấu trúc lồng nhau được truy xuất như một đơn vị.
- Schema có những biến thể được kiểm soát.
- Đường truy vấn chủ yếu theo ID document hoặc index field có hỗ trợ.

### 8.2. Nhúng hay tham chiếu?

**Nhúng enrollments vào student document** giúp lấy hồ sơ và khóa học trong một lần đọc. Nhưng nếu cùng một khóa học được tham chiếu bởi hàng triệu học viên và metadata khóa học thay đổi, nhân bản metadata vào mỗi document có thể gây write amplification.

**Tham chiếu courseId** giữ một nguồn dữ liệu khóa học, nhưng truy vấn hiển thị có thể phải join/lookup thêm.

Hãy hỏi:

- Phần con có vòng đời thuộc hoàn toàn parent không?
- Phần con có thể lớn không giới hạn không?
- Có cần cập nhật phần con độc lập với parent không?
- Có bao nhiêu truy vấn thực sự yêu cầu đọc cả aggregate?
- Engine có index cho trường nested/array phù hợp không?

### 8.3. JSON không đồng nghĩa schemaless

Một document store linh hoạt về cấu trúc **vẫn cần schema nghiệp vụ**: trường bắt buộc, kiểu dữ liệu, version, ràng buộc và quy tắc migration. Không có schema khai báo ở database không có nghĩa dữ liệu không có hợp đồng.

Nếu các document lịch sử có nhiều phiên bản, adapter/normalizer vẫn cần đọc chính xác chúng.

## 9. Quan hệ, chuẩn hóa và phi chuẩn hóa

Một hệ thống học tập có các thực thể:

~~~text
Student   1 --- N Enrollment N --- 1 Course
~~~

Mô hình quan hệ có thể giữ:

~~~text
students(student_id, display_name, ...)
courses(course_id, title, ...)
enrollments(student_id, course_id, progress, ...)
~~~

### 9.1. Chuẩn hóa có ích gì?

Không lưu **course_title** lặp trong từng enrollment giúp tránh:

- Sửa tiêu đề khóa học ở một nơi nhưng quên nơi khác.
- Tăng dữ liệu dư thừa ở mỗi hàng.
- Dữ liệu mâu thuẫn giữa bản sao.

Khóa ngoại/ràng buộc có thể giúp bảo vệ tính toàn vẹn ở mức database nếu được thiết kế và hỗ trợ.

### 9.2. Chi phí join

Nếu mọi màn hình phải hiện title cùng progress, truy vấn có thể phải join:

~~~sql
SELECT e.student_id, e.progress_percent, c.title
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.tenant_id = :tenant_id
  AND e.student_id = :student_id;
~~~

Join không nhất thiết chậm: với khóa và chỉ mục phù hợp, một query có thể giải quyết hiệu quả. **Không phi chuẩn hóa chỉ vì nhìn thấy từ JOIN**.

### 9.3. Phi chuẩn hóa khi có bằng chứng

Có thể giữ một projection phục vụ truy vấn đọc nhiều:

~~~text
student_course_card:
  tenant_id
  student_id
  course_id
  course_title_snapshot
  progress_percent
  updated_at
~~~

Nhưng khi tiêu đề khóa học thay đổi:

- Có cập nhật toàn bộ projection ngay không?
- Cho phép độ trễ đồng bộ bao lâu?
- “Snapshot” có cố ý giữ tên cũ tại thời điểm ghi không?
- Nếu cập nhật projection lỗi giữa chừng, truy vấn đọc gì?

Sự dư thừa phải đi kèm **quy tắc cập nhật và độ mới**, không là một bản sao vô chủ.

### 9.4. Đọc theo aggregate không phải always denormalize

Một API có thể assemble hồ sơ học viên từ nhiều bảng một lần, cache có hạn mức hoặc dùng materialized view. Mục tiêu là tối ưu đường đọc thật, không cần thay mô hình nguồn sự thật nếu không có lợi.

## 10. Chỉ mục: đổi chi phí ghi và lưu trữ lấy đường đọc phù hợp

Một **index** là cấu trúc phụ để nhanh chóng định vị hàng hoặc phạm vi dữ liệu theo điều kiện truy vấn.

### 10.1. Truy vấn theo khóa

~~~sql
SELECT progress_percent, updated_at
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id;
~~~

Nếu bộ ba trên là khóa duy nhất, một primary-key index có thể rất phù hợp.

### 10.2. Truy vấn theo khoảng và sắp xếp

~~~sql
SELECT course_id, progress_percent, updated_at
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
ORDER BY updated_at DESC
LIMIT 10;
~~~

Một index có thứ tự theo **(tenant_id, student_id, updated_at DESC)** là ứng viên đáng đo vì:

- Hai field đầu dùng filter equality.
- Trường cuối phục vụ thứ tự giảm dần.
- LIMIT 10 có thể giúp dừng sớm khi index cung cấp đúng thứ tự.

Nhưng engine vẫn có thể chọn cách khác khi thống kê dữ liệu, độ chọn lọc hoặc số hàng phù hợp. **Index tồn tại không bảo đảm planner phải dùng nó**.

### 10.3. Composite index và thứ tự cột

Với B-tree index:

~~~text
(tenant_id, student_id, updated_at DESC)
~~~

những truy vấn lọc theo **tenant_id** và **student_id** thường có lợi hơn truy vấn chỉ lọc **updated_at**, do nguyên tắc prefix/điều kiện cột dẫn đầu của index B-tree thông dụng.

Đây không phải một định luật tuyệt đối về mọi index và mọi hệ quản trị. PostgreSQL và các engine khác có những tối ưu, thống kê, bitmap scans hoặc cách đánh giá khác nhau; luôn xem query plan.

### 10.4. Selectivity

**Selectivity** mô tả một điều kiện thu hẹp tập dữ liệu nhiều đến đâu.

Nếu **tenant_id = T-01** trả 80% bảng, index có thể không rẻ hơn quét phần lớn dữ liệu. Nếu bộ khóa đầy đủ chỉ khớp một row, index thường đáng thử.

Ngoài số row, chi phí còn phụ thuộc byte, độ phân tán trên page, cache, index height, cập nhật đồng thời và yêu cầu sắp xếp.

### 10.5. Covering index

Một số engine có khả năng đưa thêm cột vào index để phục vụ truy vấn mà hạn chế phải đọc row đầy đủ. Với PostgreSQL, **INCLUDE** có thể lưu cột không dùng làm search key trong B-tree index:

~~~sql
CREATE INDEX enrollments_student_recent_idx
ON enrollments (tenant_id, student_id, updated_at DESC)
INCLUDE (course_id, progress_percent);
~~~

Đây là cú pháp **PostgreSQL**, không phải SQL tiêu chuẩn cho mọi hệ. Và **index-only scan** có thật sự tránh đọc heap hay không còn phụ thuộc visibility map, điều kiện MVCC và kế hoạch thực thi.

### 10.6. Partial index

Nếu chỉ thường xuyên truy vấn bản ghi đang hoạt động:

~~~sql
-- Minh họa PostgreSQL nếu bảng có cột is_active.
CREATE INDEX enrollments_active_course_idx
ON enrollments (tenant_id, course_id)
WHERE is_active = TRUE;
~~~

Partial index có thể nhỏ hơn một index bao phủ cả tập, nhưng chỉ hữu ích khi planner có thể chứng minh điều kiện truy vấn phù hợp với predicate của index.

### 10.7. Chỉ mục không miễn phí

Mỗi index có thể tốn:

- Dung lượng lưu trữ.
- I/O khi INSERT/UPDATE/DELETE.
- Chi phí WAL/log, replication, compaction/vacuum tùy engine.
- Cache và RAM cho index pages.
- Chi phí rebuild/migration và bảo trì.

**Không tạo một index cho từng field chỉ vì field tồn tại.** Nên xuất phát từ các truy vấn đo được và xem index có trùng chức năng nhau không.

## 11. Ví dụ PostgreSQL: thiết kế theo Q1, Q2 và W1

Phần này dùng **cú pháp PostgreSQL** để minh họa tư duy. Nó không khẳng định dự án đang dùng PostgreSQL hay cần chạy DDL ở môi trường thật.

### 11.1. Nguồn dữ liệu chuẩn hóa

~~~sql
CREATE TABLE enrollments (
    tenant_id        TEXT NOT NULL,
    student_id       TEXT NOT NULL,
    course_id        TEXT NOT NULL,
    progress_percent SMALLINT NOT NULL
        CHECK (progress_percent BETWEEN 0 AND 100),
    updated_at       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, student_id, course_id)
);
~~~

**Bất biến:**

- Một student có tối đa một enrollment trong một course thuộc cùng tenant theo mô hình ví dụ.
- Progress luôn từ 0 đến 100; không dùng 0 để biểu diễn “chưa có”.
- updated_at biểu diễn một thời điểm và ứng dụng phải xác định nguồn thời gian/version khi cập nhật.

Nếu nghiệp vụ cho phép học viên ghi danh lại nhiều lần vào cùng course, khóa chính này **không còn phù hợp**. Khi đó có thể cần **enrollment_id** riêng và trạng thái/vòng đời lần ghi danh. Khóa phải theo nghiệp vụ, không chọn chỉ để index đẹp.

### 11.2. Q1: lấy tiến độ của một học viên

~~~sql
SELECT course_id, progress_percent, updated_at
FROM enrollments
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
ORDER BY updated_at DESC
LIMIT 10;
~~~

Ứng viên index:

~~~sql
CREATE INDEX enrollments_student_recent_idx
ON enrollments (tenant_id, student_id, updated_at DESC)
INCLUDE (course_id, progress_percent);
~~~

Nếu một học viên thường có rất ít khóa học, primary-key index lọc theo **(tenant_id, student_id)** rồi sort vài row có thể đã đủ nhanh; index mới không nhất thiết đáng chi phí ghi.

### 11.3. Q2: top học viên của một khóa

~~~sql
SELECT student_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND course_id = :course_id
ORDER BY progress_percent DESC, student_id ASC
LIMIT 20;
~~~

Ứng viên index:

~~~sql
CREATE INDEX enrollments_course_top_idx
ON enrollments (
    tenant_id,
    course_id,
    progress_percent DESC,
    student_id ASC
);
~~~

Index này có thể giúp lọc theo tenant/course rồi duyệt theo thứ tự top-k. Tuy vậy:

- Nếu điểm thay đổi thường xuyên, duy trì index có thể tốn I/O.
- Tùy phân bố khóa học, một số course có quá ít row để index mới mang lại lợi ích rõ.
- Nếu bảng xếp hạng có quy tắc tie-break khác, ORDER BY và index cần được thiết kế tương ứng.
- Nếu một tiêu chí phụ thuộc dữ liệu ở bảng khác, index này không tự giải quyết toàn bộ truy vấn.

### 11.4. W1: cập nhật tiến độ đúng nghiệp vụ

~~~sql
UPDATE enrollments
SET progress_percent = :new_progress,
    updated_at = :new_time
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id;
~~~

Ví dụ giả định **:new_progress** hợp lệ 0–100 và ứng dụng đã xác nhận thứ tự/version cập nhật. Chỉ dùng updated_at như “thời gian hiện tại” không tự loại bỏ lost update khi hai writer đè nhau.

Nếu yêu cầu optimistic concurrency, có thể thêm **version** và dùng điều kiện:

~~~sql
UPDATE enrollments
SET progress_percent = :new_progress,
    updated_at = :new_time,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND student_id = :student_id
  AND course_id = :course_id
  AND version = :expected_version;
~~~

Đoạn này **chỉ hợp lệ sau khi schema đã bổ sung cột version thích hợp**; ở bước đầu bảng minh họa chưa có cột ấy. Cần kiểm tra số row được cập nhật để biết version có khớp hay không.

**Bài học:** nhiều index phục vụ Q1/Q2 có thể làm W1 đắt hơn. Chọn theo tỷ lệ đọc–ghi thực tế và SLA của cả hai phía.

### 11.5. Query plan thay vì đoán

Với PostgreSQL, có thể xem kế hoạch truy vấn:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT student_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND course_id = :course_id
ORDER BY progress_percent DESC, student_id
LIMIT 20;
~~~

**EXPLAIN ANALYZE thực thi truy vấn thật**, không chỉ phân tích tĩnh. Chỉ chạy trong môi trường và quyền phù hợp; trên câu lệnh ghi nó có thể gây side effect nếu không đặt trong giao dịch và rollback đúng.

Các chỉ số nên đọc:

- Scan type: sequential/index/bitmap và lý do phù hợp.
- Rows ước lượng so với rows thực.
- I/O/buffer hit/read.
- Sort có xuất hiện không và chi phí bao nhiêu?
- Số hàng đi qua từng node.
- Tổng thời gian và biến thiên dưới tải thực.

Không nên kết luận index mới tốt chỉ vì query plan “có Index Scan”; cần so **độ trễ đầu-cuối, throughput ghi và footprint**.

## 12. Phân vùng dữ liệu (partitioning) để giới hạn phạm vi truy vấn

Một bảng sự kiện có thể chứa hàng trăm triệu bản ghi theo thời gian:

~~~text
events:
  2026-10 -> partition tháng 10
  2026-11 -> partition tháng 11
  2026-12 -> partition tháng 12
~~~

Nếu truy vấn chỉ cần sự kiện tháng 12, một engine có **partition pruning** phù hợp có thể bỏ qua partition tháng 10 và 11.

### 12.1. Phân vùng theo thời gian

Đáng thử khi:

- Truy vấn hầu hết lọc theo khoảng thời gian.
- Dữ liệu được append liên tục.
- Có nhu cầu retention hoặc archive theo kỳ.

Ví dụ truy vấn với điều kiện nửa mở:

~~~sql
SELECT event_type, COUNT(*)
FROM learning_events
WHERE occurred_at >= :start_utc
  AND occurred_at < :end_utc
GROUP BY event_type;
~~~

Điều kiện **[start, end)** tránh việc đếm trùng sự kiện ở chính ranh giới giữa hai khoảng liên tiếp.

**Lưu ý:** partition pruning phụ thuộc định nghĩa partition, biểu thức điều kiện và engine. Nếu bọc cột thời gian trong một hàm không phù hợp, optimizer có thể khó nhận diện ranh giới.

### 12.2. Phân vùng theo tenant hoặc hash

Nếu phần lớn query luôn có tenant_id, việc đặt dữ liệu theo tenant/shard có thể giúp giảm dữ liệu truy cập chéo và áp dụng quota.

Tuy nhiên:

- Tenant lớn có thể tạo **hot partition**.
- Một báo cáo toàn hệ thống có thể phải đọc nhiều partition.
- Transaction/join xuyên partition có thể phức tạp.
- Đổi số shard cần bàn giao khóa và routing version nếu thứ tự quan trọng.

### 12.3. Partition không thay thế index

Partition giúp giới hạn **phần dữ liệu được xét**, còn index giúp định vị các row trong phạm vi ấy. Một partition còn hàng chục triệu row vẫn có thể cần index hoặc layout phục vụ scan.

### 12.4. Partition quá nhỏ

Tạo hàng trăm nghìn partition/file nhỏ có thể làm tăng:

- Metadata, catalog và thời gian lập kế hoạch.
- Số file handle và request lưu trữ.
- Chi phí compaction/maintenance.
- Overhead khi mở và đọc nhiều mảnh nhỏ.

Chọn độ hạt dựa trên query windows, kích thước dữ liệu, retention và khả năng engine; không chia càng nhỏ càng tốt.

## 13. Định dạng lưu trữ: JSON, CSV, Parquet và Arrow

Không chỉ database engine, **định dạng dữ liệu** cũng quyết định đường truy cập.

| Định dạng | Cách tổ chức nổi bật | Thích hợp | Cần lưu ý |
|---|---|---|---|
| JSON/JSON Lines | Bản ghi tự mô tả bằng tên field | API, log, trao đổi dữ liệu linh hoạt | Parse text, lặp tên field, schema/version |
| CSV | Giá trị dạng bảng theo cột/chuỗi dòng | Trao đổi đơn giản, import/export | Kiểu dữ liệu, escaping, null, header, thứ tự cột |
| Parquet | Định dạng file lưu trữ phân tích theo cột | Quét vài cột, nén, lake/warehouse | Cập nhật hàng nhỏ, row group, schema evolution |
| Apache Arrow | Biểu diễn dạng cột trong bộ nhớ và trao đổi dữ liệu | Vectorized processing, analytics interoperability | Ownership/vòng đời buffer, null bitmap, alignment |

### 13.1. JSON Lines và streaming

Trong JSON Lines, mỗi dòng thường là một JSON value độc lập. Dễ append và xử lý theo luồng, nhưng muốn tìm bản ghi theo studentId cần index hoặc quét nhiều dòng nếu không có cấu trúc phụ.

### 13.2. CSV và hợp đồng kiểu

~~~text
student_id,progress_percent
S-001,0
S-002,
~~~

Giá trị rỗng trên CSV không tự nói rõ đó là **null**, **chuỗi rỗng** hay dữ liệu lỗi. Phải có schema/encoding rule và cách escape để tái tạo chính xác.

### 13.3. Parquet và row group

Một file Parquet tổ chức dữ liệu theo **row group** và column chunks/pages. Truy vấn đọc hai cột có thể tránh tải những cột khác; metadata/statistics có thể hỗ trợ bỏ qua một số phần dữ liệu.

Nhưng Parquet không phải một key-value store chuyên lookup một bản ghi. Muốn tìm một studentId trong kho file lớn, cần clustering, statistics, index/metadata phù hợp hoặc engine quản lý bảng hỗ trợ.

### 13.4. Arrow và SoA

Arrow thường cung cấp layout dạng cột trong bộ nhớ; dữ liệu có thể được trao đổi giữa những hệ thống xử lý theo batch, giảm một số bước chuyển đổi khi định dạng và ownership tương thích.

Tuy nhiên, “Arrow = zero-copy mọi trường hợp” là một khẳng định sai. Chuyển endian, encoding, compression, serialization hoặc chuyển ownership qua thiết bị có thể vẫn cần copy.

### 13.5. File format không tự giải quyết transaction

Lưu dữ liệu bằng Parquet hay Arrow không tự cung cấp:

- Cập nhật nhiều file nguyên tử.
- Kiểm soát writer đồng thời.
- Snapshot nhất quán của cả bảng.
- Merge/upsert đúng khóa.

Những khả năng đó phụ thuộc **table format, metadata transaction layer và engine**, ví dụ cơ chế snapshot/commit cụ thể nếu có.

## 14. Thực hành chọn kiểu lưu trữ theo dữ liệu nóng và dữ liệu lạnh

Một Enrollment có thể chứa:

~~~text
Hot:
  enrollmentId, studentId, courseId,
  progressPercent, status, updatedAt

Cold:
  displayName, notes, avatarUrl, metadataBlob
~~~

Nếu 95% truy vấn chỉ cần tiến độ và trạng thái, việc đọc các trường văn bản lớn trong hot path có thể lãng phí cache/memory bandwidth.

### 14.1. Hot/cold separation

Có thể dùng:

~~~text
enrollment_hot:
  enrollment_id, student_id, course_id, progress, status, updated_at

enrollment_details:
  enrollment_id, display_name, notes, metadata
~~~

Khi cần hồ sơ đầy đủ, query join hoặc fetch thêm chi tiết.

**Đánh đổi:** khi màn hình luôn đọc cả hot và cold, tách bảng có thể tạo nhiều lần đọc/join không cần thiết. Mẫu truy cập phải quyết định.

### 14.2. Trong bộ nhớ: primitive arrays

~~~java
int[] studentIds;
int[] courseIds;
float[] progress;
long[] updatedAtEpochMillis;
~~~

Với truy vấn tính trung bình, có thể duyệt **progress[]** trực tiếp; nếu cần lọc course, đọc thêm **courseIds[]**.

Mảng primitive không cần wrapper cho từng giá trị số, giúp giảm cấp phát/indirection trong một số workload Java. Nhưng bản thân mảng vẫn được cấp phát và quản lý; phải giữ mapping ID/row nhất quán.

### 14.3. Chi phí chuyển layout

Một luồng xử lý:

~~~text
DB rows -> convert to SoA -> run one query -> convert back
~~~

có thể tốn nhiều thời gian chuyển đổi hơn phép tính. Nếu SoA được tái sử dụng cho nhiều batch hoặc một phiên bản snapshot, chi phí có thể được khấu hao.

Không chỉ benchmark kernel sau khi dữ liệu đã nằm trong RAM; cần tính cả **parse, copy, index build, GC và công bố kết quả**.

## 15. Ví dụ Python: một dữ liệu, hai đường truy vấn trong bộ nhớ

Để thấy sự khác biệt giữa **full scan** và **index lookup**, ta có thể mô phỏng bộ dữ liệu enrollment nhỏ bằng Python 3.

### 15.1. Các bản ghi nguồn

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Enrollment:
    tenant_id: str
    student_id: str
    course_id: str
    progress: int

rows = (
    Enrollment("T-01", "S-01", "C-01", 20),
    Enrollment("T-01", "S-02", "C-01", 75),
    Enrollment("T-01", "S-01", "C-02", 60),
    Enrollment("T-02", "S-01", "C-01", 90),
)
~~~

**Hợp đồng:** trong ví dụ, tổ hợp **(tenant_id, student_id, course_id)** là duy nhất và progress nằm trong 0–100. Mỗi dữ liệu dùng record immutable để tránh thay đổi sau khi index được xây.

### 15.2. Quét toàn bộ cho mỗi truy vấn

~~~python
def find_by_student_scan(rows, tenant_id, student_id):
    return tuple(
        row for row in rows
        if row.tenant_id == tenant_id
        and row.student_id == student_id
    )

assert len(find_by_student_scan(rows, "T-01", "S-01")) == 2
~~~

Thời gian quét tăng tuyến tính với số bản ghi N trong mô hình đơn giản: **O(N)** cho mỗi truy vấn, dù chỉ trả vài hàng.

### 15.3. Chỉ mục dẫn xuất theo học viên

~~~python
from collections import defaultdict

def build_student_index(rows):
    index = defaultdict(list)
    for row in rows:
        index[(row.tenant_id, row.student_id)].append(row)
    return {
        key: tuple(group)
        for key, group in index.items()
    }

by_student = build_student_index(rows)

def find_by_student_index(index, tenant_id, student_id):
    return index.get((tenant_id, student_id), ())

assert find_by_student_index(
    by_student, "T-01", "S-01"
) == find_by_student_scan(rows, "T-01", "S-01")
~~~

Chi phí:

- Xây index **O(N)** trung bình theo số bản ghi trong mô hình hash.
- Lookup key trong dict thường **O(1) trung bình**, cộng chi phí duyệt k bản ghi được trả.
- Index tốn thêm RAM cho bảng băm, tuple và tham chiếu.
- Nếu dữ liệu nguồn được cập nhật, index phải được cập nhật hoặc xây lại.

Không được khẳng định lookup hash luôn O(1) trong mọi trường hợp; collision, chi phí hash và các trường hợp xấu vẫn tồn tại.

### 15.4. Tính tổng theo course: index khác có thể hữu ích hơn

~~~python
def average_for_course(rows, tenant_id, course_id):
    total = 0
    count = 0
    for row in rows:
        if row.tenant_id == tenant_id and row.course_id == course_id:
            total += row.progress
            count += 1
    return None if count == 0 else total / count

assert average_for_course(rows, "T-01", "C-01") == 47.5
~~~

Index **by_student** không trực tiếp hỗ trợ truy vấn theo course. Một index **by_course** có thể hỗ trợ nếu truy vấn đó được gọi nhiều lần, nhưng index mới phải được duy trì song song.

### 15.5. Một nguồn sự thật và index dẫn xuất

Trong ví dụ, index giữ tham chiếu đến Enrollment immutable. Nếu cho phép sửa Enrollment tại chỗ hoặc thay row trong danh sách nguồn mà không cập nhật index, các đường đọc có thể mâu thuẫn.

Một thiết kế production cần:

- Một nơi xác định bản ghi canonical.
- Cách cập nhật và tái xây index nhất quán.
- Version hoặc snapshot nếu có concurrent reader.
- Chính sách rõ khi index đang được rebuild.

**Bài học:** index là một **projection phục vụ truy vấn**, không phải một biểu diễn tự động đồng bộ với mọi thay đổi.

## 16. Tìm kiếm, sắp xếp và top-k là những access pattern riêng

Không phải mọi truy vấn có điều kiện đều giống nhau.

### 16.1. Equality lookup

~~~text
studentId == "S-019"
~~~

Hash/key index có thể phù hợp nếu không cần thứ tự, trong khi B-tree cũng có thể trả kết quả tốt.

### 16.2. Range query

~~~text
updatedAt BETWEEN t0 AND t1
progress >= 80
~~~

Một cấu trúc có thứ tự như B-tree hoặc các zone/statistics có khả năng pruning có thể có ích; hash index theo đúng giá trị thường không phù hợp với range scan.

### 16.3. Top-k

~~~text
WHERE course_id = C-088
ORDER BY progress DESC, studentId
LIMIT 20
~~~

Nếu index đã sắp xếp theo khóa lọc và sort key, engine có thể lấy top-k mà không sort toàn bộ. Nếu điểm thay đổi liên tục, chi phí cập nhật index lại quan trọng.

### 16.4. Aggregate

~~~text
GROUP BY course_id
AVG(progress)
~~~

Quét cột theo batch có thể phù hợp hơn lookup từng record. Nếu báo cáo lặp lại liên tục và có SLA ngắn, một materialized aggregate có thể giảm chi phí đọc nhưng cần duy trì.

### 16.5. Full-text và fuzzy search

Tìm student theo một phần tên hoặc sai chính tả không giống equality lookup theo studentId. Có thể cần **full-text search index, inverted index hoặc engine tìm kiếm** với quy tắc tokenization, ngôn ngữ, ranking và freshness phù hợp.

Một B-tree index trên **display_name** không tự trở thành bộ tìm kiếm ngôn ngữ tự nhiên tốt.

## 17. Materialized view và projection: tính trước để đọc nhanh

Giả sử dashboard thường truy vấn:

~~~text
Số học viên đang học và tiến độ trung bình theo course mỗi 5 giây.
~~~

Nếu mỗi request phải quét hàng triệu enrollment, có thể dùng một bảng tổng hợp:

~~~text
course_progress_summary:
  tenant_id
  course_id
  active_students
  sum_progress
  count_progress
  refreshed_at
~~~

**Vì sao lưu sum và count?** Khi có bản ghi mới hoặc thay đổi, việc cập nhật số lượng/tổng có thể dễ bảo toàn hơn cố chỉ lưu một giá trị average đã làm tròn. Trung bình có thể được tính từ **sum/count** khi count > 0.

### 17.1. Tính toán khi ghi hay khi đọc?

**Compute-on-read:**

- Ghi đơn giản hơn, không cần cập nhật nhiều projection.
- Đọc báo cáo phải làm lại phép tổng hợp.

**Compute-on-write / incremental projection:**

- Đọc nhanh và ổn định hơn cho truy vấn lặp lại.
- Ghi phải cập nhật projection hoặc phát event để cập nhật.
- Phải xử lý retry, duplicate event, out-of-order và rebuild.

### 17.2. Thế nào là một nguồn sự thật?

Nếu nguồn là bảng **enrollments**, projection summary là dữ liệu **dẫn xuất**:

~~~text
enrollments (source of truth)
       |
       +--> summary projection
       +--> search index
       +--> analytical dataset
~~~

Khi một projection lỗi, cần khả năng kiểm tra và xây lại từ nguồn, hoặc từ event log đủ tin cậy.

### 17.3. Tính nhất quán của projection

Có thể chọn:

- **Cập nhật cùng transaction** khi engine/hợp đồng cho phép.
- **Cập nhật bất đồng bộ** với độ trễ được chấp nhận.
- **Tạo snapshot theo kỳ** và công bố revision khi đã hoàn tất.

Không nên nói dashboard “thời gian thực” nếu thực tế summary cập nhật mỗi 10 phút. Hãy công bố **as-of timestamp/revision** hoặc định nghĩa SLA độ mới cụ thể.

### 17.4. Idempotency khi xây projection

Nếu consumer nhận cùng event hai lần mà cộng **sum_progress** hai lần, summary sai.

Cần event ID, checkpoint hoặc quy tắc upsert/version đủ để áp dụng thay đổi đúng một lần về mặt ngữ nghĩa. “Exactly once end-to-end” không tự xuất hiện chỉ vì dùng queue có partition.

## 18. Cache: nhanh hơn khi truy vấn lặp lại, nhưng có chi phí nhất quán

Một cache theo khóa:

~~~text
key = (tenantId, studentId)
value = progress card
TTL = 30 giây (chỉ là ví dụ)
~~~

có thể giúp giảm request tới database. Nhưng:

- Dữ liệu có thể cũ trong thời gian TTL.
- Invalidation khi cập nhật cần đúng khóa và phạm vi tenant.
- Cache miss hàng loạt có thể gây thác tải xuống database.
- Không phải mọi loại thông tin được phép stale giống nhau.

### 18.1. Cache-aside

~~~text
Read:
  cache hit -> return
  cache miss -> DB -> populate cache -> return

Write:
  update source -> invalidate/update cache
~~~

Giữa update DB và invalidate cache có thể có race; một request đọc cũ có thể populate lại cache. Thiết kế thật có thể cần version, atomic invalidation hoặc chính sách chịu stale theo yêu cầu.

### 18.2. Đừng dùng cache để che một query plan sai

Nếu query không có index phù hợp, cache hit cao có thể che vấn đề cho tới khi cache trống hoặc workload thay đổi. Đường miss vẫn phải có hiệu năng và giới hạn tải chấp nhận được.

### 18.3. Cache key và dữ liệu nhạy cảm

Cache theo studentId mà thiếu tenantId có thể trả thông tin sai người dùng trong hệ thống multi-tenant. Cache không thay thế kiểm tra authorization; mọi đường đọc vẫn phải tôn trọng quyền truy cập.

## 19. Độ mới, snapshot và mô hình nhất quán

Chọn storage/query path còn phụ thuộc câu hỏi **trạng thái phải mới và nhất quán tới đâu**.

### 19.1. Read-your-writes

Người dùng vừa hoàn thành bài học, màn hình tiến độ có cần phản ánh ngay thao tác vừa ghi không?

Nếu yêu cầu **read-your-writes**, một analytical projection cập nhật trễ có thể không phù hợp làm nguồn đọc duy nhất ngay sau khi ghi.

### 19.2. Snapshot nhất quán

Dashboard tính tổng từ nhiều bảng. Nếu một phần truy vấn nhìn dữ liệu trước cập nhật, phần khác nhìn sau cập nhật, tổng có thể không cùng một revision.

Có thể dùng transaction snapshot, version/cutoff hoặc projection được công bố nguyên vẹn. **Một view chỉ đọc của object còn bị writer khác sửa không tự là snapshot bất biến**.

### 19.3. Eventual consistency

Nếu báo cáo cho phép chậm 5 phút, một projection bất đồng bộ có thể giảm tải OLTP. Nhưng cần hiển thị/giám sát lag và có chiến lược khi projection tụt lại nhiều hơn SLA.

### 19.4. Đúng dữ liệu trước nhanh

Một index hay cache trả kết quả sai tenant, bỏ sót thay đổi hoặc đọc các trường không cùng version là **không đạt**, dù query mất chỉ 1 ms.

Các lựa chọn biểu diễn phải giữ bất biến logic và quyền truy cập trước khi tối ưu độ trễ.

## 20. Phân tích chi phí đọc, ghi và dung lượng

Một phép chọn biểu diễn có thể nhìn bằng mô hình:

\[
C_{\mathrm{total}} \approx
f_r C_r + f_w C_w + C_{\mathrm{storage}}
+ C_{\mathrm{maintenance}} + C_{\mathrm{operational}},
\]

trong đó:

- **f_r:** tần suất đọc; **C_r:** chi phí trung bình của một kiểu đọc.
- **f_w:** tần suất ghi; **C_w:** chi phí trung bình của một kiểu ghi.
- **C_storage:** chi phí dung lượng/index/projection.
- **C_maintenance:** backfill, compaction, refresh, vacuum hoặc rebuild.
- **C_operational:** vận hành, lỗi, giám sát và khôi phục.

Đây là một **khung lập luận**, không phải công thức cho ra một đơn vị tiền tệ cụ thể khi chưa chuẩn hóa các đại lượng. Trong thực tế còn cần tính p95/p99, đỉnh tải và các ràng buộc bắt buộc chứ không chỉ giá trị trung bình.

### 20.1. Read amplification

Truy vấn cần 4 KiB dữ liệu hữu ích nhưng phải đọc 200 KiB page/index/document do layout, filter hoặc thiếu index.

Read amplification cao có thể dẫn đến:

- Tăng cache miss và I/O.
- Tăng network nếu tải nhiều dữ liệu về application rồi lọc.
- Tăng CPU parse/decompression.

### 20.2. Write amplification

Một cập nhật tiến độ nhỏ gây ghi row, nhiều index, WAL, replication và refresh projection.

Write amplification tăng khi thêm index hoặc bản sao dữ liệu, dù query đọc có thể nhanh hơn.

### 20.3. Working set

Nếu dữ liệu/index nóng vừa trong RAM/cache, độ trễ có thể rất khác khi chúng vượt quá dung lượng. Benchmark cần thử các kích thước nhỏ, trung bình và lớn, không chỉ một tập mẫu.

### 20.4. Network là một tầng vật lý

Truy vấn:

~~~sql
SELECT * FROM enrollments;
~~~

đưa nhiều cột/hàng qua network, ngay cả khi engine xử lý nhanh. Chỉ yêu cầu cột cần dùng và lọc tại nơi lưu trữ khi phù hợp có thể giảm byte truyền và chi phí deserialize.

## 21. Kiểm thử và benchmark truy vấn một cách công bằng

### 21.1. Kiểm tra kết quả trước

Khi so hai biểu diễn, cùng một truy vấn logic phải trả kết quả **tương đương theo hợp đồng**:

- Đúng tenant, studentId và courseId.
- Đúng số bản ghi và không bị trùng/mất.
- Đúng điều kiện null và giá trị 0.
- Đúng quy tắc sắp xếp khi có ties.
- Đúng snapshot/version và độ mới cho phép.
- Đúng aggregation và giới hạn sai số số thực nếu có.

Không coi phương án nhanh hơn là thắng nếu nó bỏ qua một ràng buộc nghiệp vụ.

### 21.2. Workload đại diện

Đo với:

- Tần suất Q1/Q2/Q3/W1 giống dự kiến.
- Phân phối tenant và course: nhỏ, lớn, lệch tải.
- Truy vấn phổ biến lẫn hiếm.
- Tập dữ liệu vượt cache và có lịch sử tương đương thực tế.
- Độ lớn field lạnh như notes và metadata.
- Tải đồng thời và các phiên cập nhật trong lúc đọc.

### 21.3. Tách thời gian từng bước

~~~text
Receive request
   |
   v
Parse + authorization
   |
   v
Locate rows / read blocks
   |
   v
Filter / decompress / aggregate / sort
   |
   v
Serialize response
   |
   v
Network / client consumption
~~~

Một index làm bước locate nhanh hơn nhưng serialize 10 MB JSON vẫn chậm có thể ít cải thiện độ trễ cuối.

### 21.4. Những số liệu phải giữ lại

| Nhóm | Chỉ số |
|---|---|
| Kết quả | Row count, equality/checksum, snapshot revision |
| Độ trễ | p50, p95, p99 và max có điều kiện |
| Thông lượng | Queries/s, rows/s, bytes/s |
| Database | Explain plan, rows examined, pages/buffers, sort/join cost |
| Lưu trữ | Table bytes, index bytes, compression ratio, partitions/files |
| Ghi | Commit latency, write amplification, replication/refresh lag |
| Ứng dụng | CPU, GC, allocations, deserialize time |
| Hệ thống | RSS, disk I/O, network, cache hit/miss |
| Đồng bộ | Staleness, replay lag, mismatch, retry/duplicate rate |

### 21.5. So sánh trước/sau

Một thí nghiệm có kỷ luật:

1. Ghi giả thuyết: index **(tenant, course, progress DESC)** giảm chi phí Q2.
2. Ghi baseline Q2 **và W1**, index bytes, p95.
3. Thêm index ở môi trường kiểm thử có dữ liệu và thống kê tương đương.
4. Đọc EXPLAIN và đo Q2/W1 dưới workload hỗn hợp.
5. Kiểm tra không thay đổi kết quả nghiệp vụ.
6. Giữ index chỉ khi lợi ích lớn hơn chi phí ghi/lưu trữ/vận hành.

Không sử dụng một lần chạy nhanh nhất để đại diện cho hiệu năng dài hạn.

## 22. Liên hệ với ECS, SIMD và quyền sở hữu dữ liệu

Một hệ thống mô phỏng học tập hoặc game có thể giữ dữ liệu theo ECS:

~~~text
Entity ID -> vị trí trong archetype/chunk

Chunk A:
  Position[] + Velocity[] + Progress[]

Chunk B:
  Position[] + Progress[]
~~~

### 22.1. Truy vấn theo component set

Nếu MovementSystem cần Position + Velocity, archetype/chunk chứa đúng tập component giúp bỏ qua entity không đủ component.

Đây là một dạng **lọc theo biểu diễn dữ liệu** trước khi kernel chạy, tương tự việc một database dùng index/partition để bỏ qua phần dữ liệu không liên quan.

### 22.2. Câu hỏi cần hỏi khi thêm component

- Component có được đọc trong hot path không?
- Có nên để cùng chunk với dữ liệu nóng khác?
- Thêm/xóa component có làm entity di chuyển?
- Mapping ID → chunk/offset có được cập nhật?
- Một system khác có giữ handle cũ không?

Nếu một component lớn nhưng hiếm đọc, đặt nó cùng hot chunk có thể làm tăng working set.

### 22.3. SIMD cần layout và phép toán phù hợp

Quét **float[] progress** hoặc **float[] velocity** liên tục có thể thuận lợi cho vectorization. Nhưng:

- Đặt dữ liệu trong column store không bảo đảm CPU sẽ tự dùng SIMD.
- Phép xử lý có nhiều nhánh, truy cập ngẫu nhiên hoặc batch nhỏ có thể ít lợi ích.
- Khi memory bandwidth đã bão hòa, tăng throughput phép tính không nhất thiết tăng tốc toàn hệ thống.

### 22.4. Quyền sở hữu và snapshot

Trong DOP, có thể dùng:

~~~text
Source records (immutable hoặc được version hóa)
       |
       v
Build/refresh query projection trong owned buffers
       |
       v
Verify row count / IDs / invariants
       |
       v
Publish snapshot revision R+1
       |
       v
Readers chuyển sang revision mới
~~~

Đây là cách tránh để người đọc thấy một projection SoA đang được xây dở. Việc công bố, đồng bộ và thu hồi revision cũ phải phù hợp concurrency model; **hoán đổi tham chiếu không tự giải quyết mọi vấn đề lifetime**.

## 23. Các lỗi lựa chọn biểu diễn thường gặp

### 23.1. “Chỉ cần đổi sang NoSQL là tra cứu sẽ nhanh”

Không đủ. Nếu query yêu cầu sort, range, join hoặc aggregate không có access path phù hợp, một kho key-value/document cũng có thể phải scan nhiều dữ liệu.

### 23.2. “Column store luôn nhanh hơn row store”

Không với mọi đường đọc/ghi. Lookup một record hoặc cập nhật thường xuyên có thể phù hợp hơn với một đường OLTP có index. Phải xét workload hỗn hợp.

### 23.3. “Chỉ mục càng nhiều càng tốt”

Index chiếm dung lượng, tăng chi phí ghi và maintenance. Index trùng nhau có thể tạo lợi ích ít so với chi phí.

### 23.4. “WHERE có field đó thì database sẽ dùng index”

Planner có thể chọn sequential scan vì điều kiện ít chọn lọc, bảng nhỏ hoặc ước lượng chi phí. Xem EXPLAIN và thống kê thực.

### 23.5. “Partition thay thế tất cả chỉ mục”

Partition loại bỏ một phần tập nếu filter phù hợp; trong partition lớn vẫn có thể cần index/column layout.

### 23.6. “Denormalize không có chi phí”

Một trường bị copy sang nhiều bảng/document cần quy tắc cập nhật và sửa lỗi mâu thuẫn. Dữ liệu cũ có thể tồn tại sau khi nguồn đã thay đổi.

### 23.7. “Materialized view là dữ liệu mới nhất”

Không nếu refresh trễ hoặc event processor tụt hậu. Phải công bố freshness/lag và giữ nguồn sự thật.

### 23.8. “Cache đúng vì đa số request hit”

Cache có thể trả sai tenant hoặc stale quá SLA; cache miss hàng loạt còn có thể làm nguồn quá tải.

### 23.9. “Đưa mọi field vào một object giúp locality tốt”

Không nếu hot kernel chỉ cần một vài field và dữ liệu lạnh lớn làm cache bị lấp. Cân nhắc hot/cold split hoặc SoA.

### 23.10. “Một truy vấn nhanh có nghĩa cả hệ thống nhanh”

Thêm index có thể tăng write latency; thêm projection có thể gây lag; thêm file partition có thể tăng overhead. Đo workload hỗn hợp và vận hành đầu-cuối.

### 23.11. “Đổi format không làm thay đổi ngữ nghĩa”

CSV, JSON, Parquet và Arrow có các quy tắc khác nhau về null, kiểu, độ chính xác số, timestamp, encoding và schema evolution. Phải kiểm thử chuyển đổi.

### 23.12. “Read-only view tự là snapshot”

Nếu backing data còn bị ghi, reader có thể thấy trạng thái thay đổi. Cần version/snapshot hoặc đồng bộ phù hợp.

## 24. Quy trình chọn biểu diễn trong dự án thực tế

1. **Liệt kê query thực tế:** input, filter, sort, group, join, số row và số cột cần lấy.
2. **Ghi SLA:** p95/p99, throughput, freshness, consistency và quyền truy cập.
3. **Ghi mô hình logic:** entity, ID, quan hệ, null, giá trị hợp lệ và transaction.
4. **Đo baseline:** explain plan, byte đọc, latency, write cost, allocation/GC.
5. **Phân loại access pattern:** key lookup, range, top-k, scan, aggregate, search.
6. **Chọn storage/layout:** row, column, key-value, document hoặc kết hợp theo nhu cầu.
7. **Chọn access path:** primary key, secondary/composite/partial index, clustering và partition.
8. **Giảm dữ liệu thừa:** projection chỉ chứa cột cần, hot/cold separation, compression.
9. **Chỉ nhân bản khi đáng giá:** cache, materialized view, analytical projection với một source of truth.
10. **Thiết kế đồng bộ:** update policy, idempotency, snapshot/version, freshness SLA.
11. **Kiểm tra schema evolution:** thêm/bỏ trường, backfill và khả năng đọc dữ liệu lịch sử.
12. **Benchmark tải hỗn hợp:** nhiều tenant, phân phối lệch, đọc/ghi đồng thời và dữ liệu vượt cache.
13. **Kiểm tra kết quả:** tính đúng đắn, quyền truy cập, phiên bản, dữ liệu thiếu/0/null.
14. **Ghi lại quyết định:** giả thuyết, môi trường đo, tradeoff và tín hiệu cần xem lại.

Chọn công nghệ nên là kết quả của những bước này, không phải bước đầu.

## 25. Bài tập vận dụng

### Bài 1. Chọn row hay column

Hệ thống A chủ yếu đọc hồ sơ đầy đủ của một học viên theo ID. Hệ thống B mỗi giờ tính tổng điểm theo môn từ 50 triệu bản ghi, chỉ đọc hai trường.

**Câu hỏi:** Chọn ứng viên layout ban đầu?

**Gợi ý:** A: row-oriented/index theo ID. B: column-oriented/SoA hoặc projection phân tích; benchmark theo dữ liệu thật.

### Bài 2. Thiết kế từ query

Một endpoint luôn lọc **tenant_id + student_id**, rồi sắp xếp **updated_at DESC LIMIT 10**.

**Câu hỏi:** Một composite index B-tree nào đáng thử và vì sao?

**Gợi ý:** (tenant_id, student_id, updated_at DESC), với cột SELECT bổ sung phù hợp nếu engine hỗ trợ covering index.

### Bài 3. Index không miễn phí

Ứng dụng có 40.000 UPDATE/giây nhưng nhóm thêm 20 index để phục vụ nhiều dashboard hiếm chạy.

**Câu hỏi:** Rủi ro và cách đánh giá?

**Gợi ý:** Write amplification, storage, WAL/replication, maintenance; đo workload hỗn hợp, cân nhắc projection riêng cho dashboard.

### Bài 4. Lookup và aggregate

Một key-value store tra enrollment bằng composite key rất nhanh. Sản phẩm cần báo cáo tiến độ trung bình theo course cho tất cả học viên.

**Câu hỏi:** Vì sao key-value lookup không tự giải quyết Q3?

**Gợi ý:** Cần scan, secondary index/aggregate projection hoặc analytical store.

### Bài 5. Đổi mô hình document

Document student nhúng một danh sách hàng nghìn enrollment đang tăng mỗi ngày.

**Câu hỏi:** Khi nào nên tách các enrollment thành thực thể riêng?

**Gợi ý:** Khi cập nhật phần tử độc lập nhiều, document lớn không giới hạn, query từng course, nhu cầu index/transaction hoặc giới hạn kích thước document.

### Bài 6. Normalization và denormalization

Course title thay đổi mỗi tuần, có một triệu enrollment tham chiếu tới course.

**Câu hỏi:** Vì sao sao chép title vào mọi enrollment có thể tốn kém?

**Gợi ý:** Dễ gây dữ liệu lệch và ghi lại nhiều row; có thể giữ khóa tham chiếu và join, hoặc projection đọc riêng với freshness contract.

### Bài 7. Partition theo thời gian

Một bảng sự kiện lưu ba năm dữ liệu. 90% query chỉ đọc 24 giờ gần nhất.

**Câu hỏi:** Partition theo thời gian có thể hỗ trợ gì?

**Gợi ý:** Partition pruning, retention/archive theo kỳ; vẫn cần index/layout và chú ý late-arriving events.

### Bài 8. Partition quá nhỏ

Một hệ thống tạo một file Parquet cho mỗi 10 sự kiện, dù có hàng triệu sự kiện/ngày.

**Câu hỏi:** Vấn đề chính?

**Gợi ý:** Too many small files, metadata và open/request overhead; cân nhắc batch lớn hơn, compaction/row group.

### Bài 9. Giá trị 0 và null

Một cột progress có giá trị 0 là hợp lệ, nhưng một ETL chuyển cả null thành 0.

**Câu hỏi:** Mất thông tin gì?

**Gợi ý:** Không còn phân biệt chưa có tiến độ với đã biết tiến độ bằng 0; dùng validity indicator hoặc nullable contract.

### Bài 10. Hot/cold separation

MovementSystem chỉ đọc x, y, vx, vy; mỗi entity còn có mô tả văn bản dài.

**Câu hỏi:** Bố trí nào đáng thử trong RAM?

**Gợi ý:** SoA/chunk cho các cột số nóng, metadata lạnh riêng; đo chi phí tra cứu và chuyển layout.

### Bài 11. Index sinh ra từ workload

Q2 lọc theo tenant/course, sắp xếp progress DESC và lấy top 20.

**Câu hỏi:** Đề xuất index và một tác dụng phụ?

**Gợi ý:** (tenant_id, course_id, progress DESC, student_id), nhưng cập nhật progress có thể làm chi phí duy trì index tăng.

### Bài 12. Materialized summary

Dashboard cần trung bình tiến độ theo course mỗi vài giây. Dữ liệu nguồn cập nhật liên tục.

**Câu hỏi:** Nên lưu những aggregate nào và cần hợp đồng gì?

**Gợi ý:** sum_progress và count_progress; cần incremental update/idempotency, as-of revision, lag và chiến lược rebuild.

### Bài 13. Cache stale

Người dùng vừa hoàn thành một bài, nhưng cache tiến độ giữ bản cũ 30 giây.

**Câu hỏi:** Điều này có chấp nhận được không?

**Gợi ý:** Tùy SLA. Nếu cần read-your-writes, phải invalidation/update hoặc đọc nguồn phù hợp sau write.

### Bài 14. Cache key đa tenant

Một cache dùng student_id làm khóa; hai tenant có cùng student_id.

**Câu hỏi:** Lỗi gì có thể xảy ra?

**Gợi ý:** Trả dữ liệu nhầm tenant, rủi ro bảo mật. Khóa cache phải bao hàm phạm vi tenant và authorization vẫn cần ở đường đọc.

### Bài 15. Row/column và update

Một nhóm đề xuất chuyển mọi transactional UPDATE vào file Parquet để “cùng một định dạng cho toàn hệ thống”.

**Câu hỏi:** Bạn sẽ đặt những câu hỏi nào?

**Gợi ý:** Tần suất upsert, transaction, khóa duy nhất, concurrency, write amplification, merge/compaction và freshness.

### Bài 16. Truy vấn báo cáo rất rộng

Query Q3 đọc 20 triệu hàng, chỉ dùng **course_id** và **progress_percent**, nhưng code dùng SELECT * rồi tải toàn bộ JSON về ứng dụng để tính tổng.

**Câu hỏi:** Có thể cải thiện ở những tầng nào?

**Gợi ý:** Projection chỉ hai cột, aggregate tại engine phù hợp, columnar storage, batch processing, giảm network và serialization.

### Bài 17. Hai chỉ mục có trùng không?

Một bảng có index (tenant_id, student_id) và (tenant_id, student_id, updated_at DESC).

**Câu hỏi:** Có thể xóa index ngắn hơn ngay không?

**Gợi ý:** Chưa đủ dữ liệu. Kiểm tra constraint/uniqueness, plans, index sizes, các truy vấn khác và chi phí ghi; composite index dài có thể phục vụ một số truy vấn prefix nhưng không thay thế mọi ràng buộc/chức năng.

### Bài 18. Query plan

Một B-tree index đã tồn tại nhưng EXPLAIN cho thấy sequential scan khi điều kiện chỉ lọc được 90% bảng.

**Câu hỏi:** Đây có nhất thiết là bug của optimizer không?

**Gợi ý:** Không. Quét phần lớn bảng có thể rẻ hơn đi qua index và truy cập row nhiều lần.

### Bài 19. Backfill projection

Nhóm đang xây analytics projection từ event log, một batch bị retry hai lần.

**Câu hỏi:** Điều gì có thể sai nếu consumer chỉ cộng count?

**Gợi ý:** Double count. Cần idempotency, dedup event ID/checkpoint, version và đối soát source với projection.

### Bài 20. Sắp xếp dữ liệu SoA

Các cột student_ids[], progresses[] và course_ids[] có cùng độ dài. Một worker sort progresses[] riêng.

**Câu hỏi:** Vì sao dữ liệu có thể sai dù không có out-of-bounds?

**Gợi ý:** Chỉ số i của progress không còn khớp đúng student/course. Phải sort bằng permutation áp dụng đồng bộ hoặc lưu index sắp xếp riêng.

### Bài 21. Benchmark toàn hệ thống

Một thử nghiệm báo query Q2 nhanh gấp ba nhưng không đo UPDATE, index bytes hay replication lag.

**Câu hỏi:** Còn thiếu điều gì?

**Gợi ý:** Tải đọc–ghi hỗn hợp, chi phí index/maintenance, p95/p99, storage, GC và ảnh hưởng tới freshness.

### Bài 22. Chọn giải pháp kết hợp

Một hệ thống vừa cần cập nhật một enrollment theo khóa với latency thấp, vừa cần báo cáo hàng trăm triệu event theo tháng.

**Câu hỏi:** Đề xuất kiến trúc dữ liệu sơ bộ?

**Gợi ý:** OLTP row/key-index cho current state; event append có partition theo thời gian; columnar analytical projection cho báo cáo; định nghĩa một nguồn sự thật, CDC/ETL, idempotency và SLA độ mới.

## Tổng kết

**Chọn biểu diễn lưu trữ theo nhu cầu truy vấn thực tế** nghĩa là bắt đầu từ các thao tác cụ thể: lookup một khóa, lọc khoảng, top-k, đọc toàn bản ghi, quét vài cột, join hay tổng hợp khối lượng lớn. **Row-oriented** thường phù hợp với đọc/ghi một bản ghi và transaction; **column-oriented** thường thuận lợi cho quét vài cột và aggregate; **key-value/document** phục vụ những kiểu truy cập khác. Chỉ mục, phân vùng, cache và materialized view là những đường truy cập/projection bổ sung chứ không thay thế hợp đồng dữ liệu.

Trong **DATA_ORIENTED_PROGRAMMING**, tách mô hình logic khỏi storage/wire schema và layout trong bộ nhớ giúp chọn AoS hoặc SoA theo trường được truy cập, đưa dữ liệu nóng gần nhau, tránh đọc byte thừa, hỗ trợ batch/ECS/SIMD khi phù hợp. Những biểu diễn dẫn xuất phải có **một nguồn sự thật, quy tắc đồng bộ, ownership, version và tính nhất quán** rõ ràng.

**Đúng dữ liệu và đúng quyền truy cập là điều kiện tiên quyết.** Chọn index, layout hay công nghệ sau khi biết workload, kiểm tra query plan và benchmark cả đọc, ghi, bộ nhớ, độ mới, chi phí vận hành; chỉ giữ lựa chọn khi lợi ích đầu-cuối được chứng minh trên dữ liệu đại diện.
