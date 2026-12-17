# Lựa chọn di chuyển từng phần, chạy song song hoặc chuyển đổi tập trung

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt cách chia phạm vi di chuyển, cách hai hệ thống cùng tồn tại và cách chuyển tải đọc/ghi.
- So sánh di chuyển từng phần, chạy song song và chuyển đổi tập trung theo thời gian gián đoạn, độ đúng dữ liệu, chi phí và khả năng quay lui.
- Chọn chiến lược cho kho dữ liệu, lakehouse và pipeline theo lô hoặc thời gian thực.
- Xây dựng điều kiện chuyển đổi có thể đo được, thay vì quyết định chỉ dựa trên việc tác vụ nạp dữ liệu đã chạy xong.
- Nhận diện trường hợp không còn có thể quay lui đơn giản bằng cách đổi kết nối.

Trong phạm vi **DATA_ENGINEERING**, di chuyển dữ liệu không chỉ là sao chép bảng. Nó còn bao gồm logic biến đổi, lịch điều phối, quyền truy cập, hợp đồng dữ liệu, nguồn gốc dữ liệu và những người đang sử dụng kết quả. Một bản sao đầy đủ nhưng tính sai doanh thu hoặc làm dashboard trễ hạn vẫn là một lần di chuyển thất bại.

## 1. Ba tên gọi không nằm hoàn toàn trên cùng một trục

Giả sử một doanh nghiệp chuyển từ kho dữ liệu cũ sang nền tảng lakehouse. Có ít nhất ba quyết định khác nhau:

| Trục quyết định | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Chia phạm vi | Chuyển toàn bộ hay chia thành các đơn vị nhỏ? | Chuyển từng miền nghiệp vụ, từng nhóm bảng hoặc từng nhóm người dùng |
| Cùng tồn tại | Có duy trì và đối chiếu cả hệ thống cũ lẫn mới không? | Cùng tính báo cáo doanh thu trong ba chu kỳ chốt sổ |
| Chuyển quyền phục vụ | Khi nào tải đọc/ghi hoặc lịch xử lý được chuyển sang đích? | Đổi một lần trong cửa sổ bảo trì hoặc đổi lần lượt từng nhóm khách hàng |

Vì vậy, ba lựa chọn thường được gọi là:

1. **Di chuyển từng phần**: chia phạm vi thành các đợt có thể kiểm soát.
2. **Chạy song song**: duy trì hai đường xử lý trong một thời gian để kiểm chứng hoặc giảm rủi ro.
3. **Chuyển đổi tập trung**: chuyển một phạm vi đã xác định trong một cửa sổ chung, thường gọi là *big-bang cutover*.

Chúng có thể kết hợp. Bạn có thể chuyển từng miền dữ liệu, chạy song song trong mỗi miền, rồi thực hiện một lần chuyển đổi tập trung cho các bảng phụ thuộc chặt chẽ bên trong miền đó.

> “Tập trung” trong bài này nói về thời điểm chuyển quyền phục vụ, không có nghĩa phải đợi đến cửa sổ chuyển đổi mới bắt đầu sao chép toàn bộ lịch sử.

### Ba trạng thái cần gọi tên rõ

- **Đã sao chép**: dữ liệu lịch sử đã được nạp vào đích.
- **Đã bắt kịp**: đích đã xử lý tới một mốc thay đổi xác định của nguồn.
- **Đã chuyển đổi**: người dùng hoặc tác vụ sản xuất đã sử dụng đích theo phạm vi được duyệt.

Không được coi ba trạng thái này là một. Việc hoàn tất backfill không chứng minh rằng đích đã nhận đủ những thay đổi phát sinh trong lúc backfill chạy.

## 2. Xác định thứ gì thực sự được di chuyển

Trước khi chọn chiến lược, lập bản đồ phụ thuộc từ nguồn đến sản phẩm dữ liệu:

```mermaid
flowchart LR
    S[Hệ thống nguồn] --> I[Thu thập theo lô hoặc CDC]
    I --> R[Dữ liệu thô]
    R --> T[Biến đổi bằng dbt hoặc Spark]
    T --> M[Mô hình phục vụ]
    M --> B[Dashboard và báo cáo]
    M --> A[Ứng dụng và API]
    O[Điều phối, kiểm tra chất lượng, lineage] -.-> I
    O -.-> T
    O -.-> M
```

CDC là cơ chế thu thập thay đổi từ nguồn. Nó giúp duy trì độ mới trong quá trình di chuyển, nhưng không tự bảo đảm kết quả ở đích đúng về nghiệp vụ.

Một đơn vị di chuyển tốt cần có:

- Đầu vào và đầu ra nhận diện được.
- Người chịu trách nhiệm nghiệp vụ và kỹ thuật.
- Tập phụ thuộc đủ nhỏ để kiểm thử.
- Cách đo độ đúng, độ mới và hiệu năng.
- Điểm chuyển đổi và phương án phục hồi rõ ràng.

Ví dụ, “toàn bộ bảng bắt đầu bằng `sales_`” chưa chắc là một đơn vị tốt. Một bảng doanh thu có thể phụ thuộc tỷ giá, danh mục khách hàng và quy tắc ghi nhận doanh thu nằm ở miền khác.

### Phụ thuộc có thể phá vỡ kế hoạch chia nhỏ

Giả sử `fact_order` chuyển sang đích nhưng `dim_customer` vẫn ở nguồn. Nếu dashboard nối hai bảng ở hai thời điểm khác nhau, kết quả có thể sai dù từng bảng đều vượt kiểm tra số dòng.

Các cách xử lý gồm:

- Chuyển cả nhóm phụ thuộc trong cùng một đợt.
- Sao chép các chiều dùng chung sang đích trước, với quy tắc phiên bản rõ ràng.
- Cung cấp lớp tương thích có kiểm soát trong thời gian chuyển tiếp.
- Chấp nhận một giới hạn nghiệp vụ tạm thời đã được chủ sở hữu phê duyệt.

Không nên mặc định truy vấn liên thông giữa hai nền tảng sẽ giải quyết mọi vấn đề. Nó có thể tạo thêm chi phí, độ trễ, sai khác quyền truy cập và rủi ro đọc dữ liệu không cùng mốc.

## 3. Chiến lược A: Di chuyển từng phần

### 3.1 Cách vận hành

Phạm vi được chia thành các đợt, còn gọi là *wave*. Mỗi đợt đi qua chu trình:

1. Chuẩn bị schema, quyền truy cập và hợp đồng dữ liệu.
2. Nạp dữ liệu lịch sử.
3. Bắt kịp thay đổi phát sinh.
4. Đối chiếu chất lượng và chạy thử tải đọc.
5. Chuyển nhóm người dùng hoặc tác vụ thuộc phạm vi đó.
6. Theo dõi ổn định trước khi mở rộng đợt tiếp theo.

Có thể chia theo miền nghiệp vụ, vùng địa lý, tenant, nhóm pipeline hoặc nhóm người dùng. Tiêu chí chia phải phù hợp với phụ thuộc thực tế, không chỉ phù hợp với cấu trúc thư mục.

### 3.2 Khi nào phù hợp?

- Có thể tách các miền hoặc nhóm người dùng tương đối độc lập.
- Tổ chức muốn học từ một phạm vi nhỏ trước khi mở rộng.
- Rủi ro tập trung vào một lần chuyển toàn hệ thống quá cao.
- Khối lượng lịch sử lớn, cần nạp theo nhiều khoảng thời gian.
- Đội vận hành đủ khả năng quản lý trạng thái chuyển tiếp trong nhiều tuần hoặc nhiều tháng.

Lợi ích lớn nhất là **giới hạn vùng ảnh hưởng**. Nếu đợt đầu có lỗi, bạn chưa làm gián đoạn toàn bộ nền tảng.

### 3.3 Chi phí và rủi ro

- Phải duy trì hai nền tảng hoặc nhiều đường kết nối lâu hơn.
- Logic chuyển tiếp dễ tồn tại quá hạn và trở thành nợ kỹ thuật.
- Có thể phát sinh mô hình “nửa cũ, nửa mới” khó giải thích.
- Những bảng dùng chung trở thành nút thắt.
- Tiêu chuẩn giữa các đợt dễ lệch nhau nếu không có mẫu kiểm tra thống nhất.

Một dashboard dùng đồng thời dữ liệu cũ và mới cần ghi rõ nguồn và mốc thời gian của từng chỉ số. Nếu không, người dùng có thể tưởng đó là một tập dữ liệu nhất quán.

### 3.4 Thiết kế đợt đầu

Đợt đầu nên có rủi ro giới hạn nhưng vẫn đại diện cho vấn đề thật. Không chọn một bảng tĩnh quá đơn giản rồi suy ra toàn bộ hệ thống đã sẵn sàng.

Một đợt thí điểm hữu ích có thể chứa:

- Dữ liệu đủ lớn để kiểm tra thời gian nạp và tối ưu file.
- Ít nhất một phép biến đổi nghiệp vụ quan trọng.
- Một trường hợp cập nhật, xóa hoặc dữ liệu đến muộn.
- Một sản phẩm dữ liệu có chủ sở hữu sẵn sàng đối chiếu.

Với lakehouse, cần đánh giá cả cấu trúc bảng và hành vi ghi thực tế. Khả năng giao dịch của một định dạng bảng không đồng nghĩa mọi bảng, mọi dashboard và hệ thống nguồn cùng chia sẻ một giao dịch xuyên nền tảng.

## 4. Chiến lược B: Chạy song song

### 4.1 Hai đường xử lý, nhưng không nhất thiết hai nơi nhận ghi

Hình thức thường dùng trong nền tảng phân tích là:

```text
                      ┌─ Pipeline cũ ─ Kho cũ ─ Kết quả tham chiếu
Nguồn có thẩm quyền ──┤
                      └─ Pipeline mới ─ Đích mới ─ Kết quả đối chiếu
```

Hệ thống cũ vẫn phục vụ sản xuất. Hệ thống mới chạy ở chế độ kiểm chứng, đôi khi gọi là *shadow*. Khi đạt tiêu chí, tải đọc mới được chuyển sang đích.

Điều này khác với **ghi kép** (*dual-write*) từ ứng dụng vào hai hệ thống:

```text
Ứng dụng ── ghi A thành công
         └─ ghi B thất bại
```

Nếu không có giao dịch chung hoặc cơ chế xử lý bất đồng rõ ràng, ghi kép có thể tạo dữ liệu lệch ngay từ đầu. Không nên thêm một lần ghi thứ hai rồi coi đó là phương án dự phòng hoàn chỉnh.

Nếu buộc phải ghi kép, cần xác định:

- Nơi nào là nguồn có thẩm quyền cho từng loại dữ liệu.
- Cách retry mà không tạo bản ghi trùng.
- Cách phát hiện một bên ghi thành công, một bên thất bại.
- Thứ tự sự kiện và cách xử lý cập nhật cạnh tranh.
- Cách đối chiếu, sửa lệch và kết thúc trạng thái ghi kép.

Trong nhiều bài toán phân tích, một nguồn ghi có thẩm quyền kết hợp cơ chế phân phối thay đổi được kiểm soát dễ quản lý hơn việc ứng dụng tự ghi hai nơi.

### 4.2 Khi nào phù hợp?

- Số liệu cần độ tin cậy cao, như báo cáo tài chính hoặc vận hành cốt lõi.
- Logic biến đổi mới khác đáng kể với logic cũ.
- Cần chứng minh tính tương đương qua nhiều chu kỳ dữ liệu.
- Cần đo hiệu năng với tải đại diện trước khi chuyển người dùng.
- Đội dự án có ngân sách cho tính toán, lưu trữ và đối chiếu bổ sung.

### 4.3 Đối chiếu thế nào cho đúng?

Không chỉ so tổng số dòng. Một bộ đối chiếu nên bao gồm:

| Nhóm kiểm tra | Ví dụ |
|---|---|
| Đầy đủ | Số bản ghi theo ngày, tenant, trạng thái đơn hàng |
| Định danh | Khóa duy nhất, bản ghi thiếu hoặc xuất hiện thêm |
| Giá trị | Tổng tiền, số lượng, giá trị nhỏ nhất/lớn nhất theo nhóm |
| Quan hệ | Khóa ngoại, bản ghi mồ côi, chiều lịch sử dùng sai phiên bản |
| Ngữ nghĩa | Cách tính hủy đơn, hoàn tiền, doanh thu thuần |
| Độ mới | Độ trễ đầu cuối và mốc dữ liệu đã được phục vụ |
| Vận hành | Retry, phục hồi lỗi, cảnh báo, thời gian xử lý |
| Truy cập | Quyền theo vai trò, dữ liệu nhạy cảm, nhật ký truy cập |

Phải so sánh dữ liệu **tại cùng một ranh giới nhất quán**. Ví dụ:

- Hai kết quả cùng tính trên một snapshot có mốc nguồn được ghi lại.
- Hai pipeline đã xử lý đầy đủ tới cùng một offset hoặc mốc commit có ý nghĩa tương đương.
- Một phân vùng theo lô đã được đóng và có quy trình riêng cho điều chỉnh đến muộn.

Chỉ dùng điều kiện `event_time <= T` chưa đủ nếu một bên chưa nhận được sự kiện đến muộn. Với nhiều phân vùng hoặc nhiều nguồn, có thể phải lưu một tập mốc, không phải một con số duy nhất.

### 4.4 Vì sao song song vẫn có thể cho kết quả sai?

Hai pipeline có thể cùng sai vì dùng chung quy tắc nghiệp vụ lỗi. Chúng cũng có thể khác nhau một cách có chủ đích, chẳng hạn đích sửa quy tắc làm tròn hoặc loại bỏ bản ghi trùng trước đây.

Do đó, phân loại sai khác:

1. **Lỗi di chuyển**: mất dữ liệu, áp dụng thay đổi sai, mapping sai kiểu.
2. **Khác biệt kỹ thuật có giải thích**: thứ tự dòng, biểu diễn timestamp, sai số số thực.
3. **Thay đổi nghiệp vụ có phê duyệt**: định nghĩa chỉ số mới.
4. **Lỗi vốn có ở hệ thống cũ**: được xác minh bằng dữ kiện độc lập.

Không tăng ngưỡng cho qua chỉ để hai phía “trông giống nhau”. Sai khác được chấp nhận phải có lý do, phạm vi, người phê duyệt và cách kiểm chứng.

### 4.5 Khi nào dừng chạy song song?

Đặt điều kiện kết thúc ngay từ đầu, ví dụ:

- Vượt kiểm tra trong các chu kỳ đại diện, gồm kỳ cao điểm và kỳ điều chỉnh.
- Không còn sai khác chưa giải thích ở chỉ số trọng yếu.
- Mốc độ mới, hiệu năng và phục hồi đạt mục tiêu.
- Người phụ trách nghiệp vụ ký chấp nhận.
- Có kế hoạch chuyển người dùng và ngừng hệ thống cũ.

Một khoảng chạy song song dài không tự tạo niềm tin nếu không có bộ kiểm tra và người xử lý sai khác. Nó chỉ làm tăng chi phí.

## 5. Chiến lược C: Chuyển đổi tập trung

### 5.1 Cách vận hành

Trong một phạm vi đã định, toàn bộ quyền phục vụ được đổi trong một cửa sổ chung. Quy trình có thể là:

1. Chuẩn bị đích và nạp trước phần lớn dữ liệu.
2. Thông báo phạm vi tạm ngừng và khóa thay đổi cấu hình liên quan.
3. Tạm dừng ghi hoặc giữ thay đổi trong hàng đợi theo thiết kế.
4. Ghi nhận mốc cuối cùng của nguồn.
5. Đồng bộ phần thay đổi còn lại tới mốc đó.
6. Chạy kiểm tra bắt buộc.
7. Ra quyết định tiếp tục hoặc hủy chuyển đổi.
8. Chuyển lịch xử lý, kết nối và tải đọc/ghi thuộc phạm vi.
9. Theo dõi sau chuyển đổi rồi kết thúc cửa sổ.

Không phải lần chuyển đổi nào cũng cần dừng hệ thống giao dịch nguồn. Với kho phân tích, có thể chỉ tạm dừng lịch xuất bản dữ liệu hoặc giữ phiên bản phục vụ cũ trong khi chuẩn bị phiên bản mới. Phải ghi chính xác phần nào dừng và ai bị ảnh hưởng.

### 5.2 Khi nào phù hợp?

- Phạm vi nhỏ hoặc các thành phần phụ thuộc rất chặt.
- Không có cách chia đợt an toàn.
- Thời gian gián đoạn được chấp nhận và có thể diễn tập.
- Không đủ nguồn lực duy trì hai hệ thống lâu dài.
- Đã nạp trước dữ liệu và kiểm chứng rằng phần việc cuối vừa cửa sổ bảo trì.

Lợi ích là trạng thái đích sau chuyển đổi thường rõ ràng hơn, ít thời gian sống trong mô hình hỗn hợp. Đổi lại, sai sót có vùng ảnh hưởng lớn hơn và áp lực xử lý trong cửa sổ cao hơn.

### 5.3 Những gì phải diễn tập

- Thời gian áp dụng phần thay đổi cuối trong điều kiện tải đại diện.
- Thời gian chạy bộ kiểm tra bắt buộc.
- Thao tác đổi kết nối, lịch điều phối, quyền và cấu hình.
- Cache hoặc phiên truy vấn còn dùng cấu hình cũ.
- Kịch bản hủy chuyển đổi trước điểm không thể quay lui.
- Kịch bản phục hồi nếu lỗi xuất hiện sau khi đích nhận thay đổi mới.

Không cộng thời gian theo tốc độ lý tưởng của từng tác vụ. Hãy đo đường găng từ các lần diễn tập và chừa khoảng dự phòng cho biến động.

## 6. Ma trận so sánh để ra quyết định

| Tiêu chí | Từng phần | Song song | Tập trung |
|---|---|---|---|
| Bản chất | Chia phạm vi chuyển đổi | Cùng tồn tại để kiểm chứng/phục vụ | Chuyển một phạm vi trong một cửa sổ |
| Vùng ảnh hưởng | Giới hạn theo đợt nếu tách phụ thuộc tốt | Chưa ảnh hưởng tải thật khi chỉ chạy shadow | Lớn trong phạm vi chuyển cùng lúc |
| Thời gian trạng thái hỗn hợp | Thường dài | Có chủ đích trong giai đoạn đối chiếu | Có thể ngắn sau chuyển đổi |
| Chi phí trùng lặp | Có thể kéo dài nhiều đợt | Thường cao trong thời gian chạy đôi | Có thể thấp hơn nếu giai đoạn chồng lấp ngắn |
| Bài toán khó | Phụ thuộc xuyên đợt | So sánh cùng mốc và xử lý sai khác | Hoàn thành đúng cửa sổ và phục hồi |
| Quay lui | Theo đợt nếu quyền ghi còn được kiểm soát | Đơn giản hơn khi đích chưa là nơi nhận ghi | Phụ thuộc dữ liệu phát sinh sau chuyển đổi |
| Phù hợp điển hình | Nhiều miền có thể tách | Chỉ số quan trọng, cần chứng minh tương đương | Phạm vi gắn chặt, cửa sổ đủ và đã diễn tập |

Đây không phải bảng chấm điểm tuyệt đối. Cần loại các phương án vi phạm ràng buộc cứng trước, rồi mới tối ưu chi phí và thời gian.

### Một quy trình lựa chọn thực dụng

**Bước 1: Chốt các ràng buộc không được vi phạm.**

- Thời gian gián đoạn tối đa.
- Mức mất dữ liệu được chấp nhận.
- Mốc độ mới của dữ liệu.
- Quy định bảo mật, nơi lưu dữ liệu và thời gian lưu giữ.
- Ngân sách và ngày hệ thống cũ phải ngừng.

**Bước 2: Kiểm tra khả năng chia phạm vi.**

Nếu không thể tách phụ thuộc, hãy xem nhóm phụ thuộc đó là một đơn vị nguyên khối. Vẫn có thể chia các đơn vị nguyên khối khác nhau thành nhiều đợt.

**Bước 3: Đánh giá độ tin cậy của kết quả mới.**

Logic biến đổi thay đổi nhiều hoặc chỉ số quan trọng cần nhiều bằng chứng hơn. Chạy song song giúp thu thập bằng chứng, nhưng phải thiết kế ranh giới so sánh trước.

**Bước 4: Xác định quyền ghi và phục hồi.**

Nếu đích nhận ghi mới mà nguồn không nhận lại, phương án “đổi kết nối về nguồn” không còn đủ. Đây là một ràng buộc kiến trúc, không phải chi tiết vận hành có thể để cuối dự án.

**Bước 5: Chọn phương án kết hợp nhỏ nhất đáp ứng các ràng buộc.**

Ví dụ: từng miền dữ liệu → chạy shadow ba chu kỳ → chuyển tải đọc của miền trong một cửa sổ → quan sát → sang miền kế tiếp.

## 7. Tính khả thi bằng số liệu

### 7.1 Thời gian nạp lịch sử

Giả sử bài tập dùng đơn vị thập phân:

- Dữ liệu cần nạp: 12 TB = 12.000 GB.
- Thông lượng đầu cuối đo được: 300 GB/giờ.
- Tốc độ này đã gồm đọc nguồn, truyền, biến đổi và ghi đích.

Ước lượng:

```text
Thời gian backfill = 12.000 / 300 = 40 giờ
```

Không lấy băng thông mạng danh nghĩa làm thông lượng đầu cuối. Nguồn có thể bị giới hạn truy vấn, còn đích có thể chậm do ghi nhiều file nhỏ hoặc thao tác merge.

Nếu chỉ có cửa sổ dừng 45 phút, rõ ràng không thể đợi đến lúc dừng mới nạp 12 TB. Có thể nạp trước lịch sử và đồng bộ thay đổi, hoặc chia nhỏ phạm vi.

### 7.2 Khả năng bắt kịp thay đổi

Giả sử:

- Nguồn phát sinh thay đổi: 20 GB/giờ.
- Đích áp dụng thay đổi: 80 GB/giờ.
- Backlog tại thời điểm đo: 120 GB.
- Hai tốc độ dùng cùng cách đo dung lượng thay đổi và được giả định ổn định.

Khi nguồn vẫn hoạt động:

```text
Tốc độ giảm backlog = 80 - 20 = 60 GB/giờ
Thời gian bắt kịp ước lượng = 120 / 60 = 2 giờ
```

Nếu nguồn đã dừng ghi:

```text
Thời gian áp dụng backlog = 120 / 80 = 1,5 giờ = 90 phút
```

Vì vậy, dừng ngay khi còn 120 GB backlog sẽ không vừa cửa sổ 45 phút, chưa kể kiểm tra và đổi cấu hình.

Nếu tốc độ áp dụng không lớn hơn tốc độ phát sinh, backlog không giảm trong điều kiện giả định đó. Cần tăng năng lực xử lý, giảm tải, chia phạm vi hoặc dùng một khoảng tạm dừng phù hợp. Chờ lâu hơn không tự giải quyết vấn đề.

Các phép tính trên chỉ là mô hình lập kế hoạch. Cập nhật cùng một khóa nhiều lần, giao dịch lớn, xóa hàng loạt hoặc thay đổi schema có thể làm tốc độ thực tế khác xa phép chia dung lượng đơn giản.

### 7.3 Ngân sách cửa sổ chuyển đổi

Giả sử cửa sổ gián đoạn tối đa là 45 phút. Kế hoạch dành:

| Công việc trên đường găng | Thời gian giả định đã diễn tập |
|---|---:|
| Áp dụng phần thay đổi cuối | 15 phút |
| Kiểm tra bắt buộc | 10 phút |
| Chuyển lịch và kết nối | 5 phút |
| Quan sát ban đầu | 5 phút |
| Dự phòng biến động | 10 phút |
| Tổng | 45 phút |

Nếu muốn dành tối đa 15 phút để áp dụng thay đổi và nguồn đã dừng ghi, backlog cần không vượt:

```text
80 GB/giờ × 15/60 giờ = 20 GB
```

Đây là một điều kiện đầu vào, không phải bảo đảm hoàn thành. Cần thêm điều kiện không có giao dịch tồn đọng lớn, không có lỗi schema và đích đủ năng lực theo kết quả diễn tập.

Nếu cửa sổ còn phải chứa cả thời gian quay lui, phải dành ngân sách riêng cho quay lui và quyết định hủy sớm hơn. Không được dùng hết 45 phút để thử chuyển đổi rồi mới bắt đầu phục hồi.

## 8. Điểm cắt nhất quán và quyền ghi

### 8.1 Ranh giới giữa snapshot và thay đổi

Một mẫu di chuyển thường gặp:

```text
1. Xác lập snapshot nhất quán và mốc nguồn tương ứng.
2. Nạp dữ liệu lịch sử từ snapshot.
3. Thu thập và lưu giữ thay đổi theo giao thức đã chọn.
4. Áp dụng thay đổi để đích bắt kịp.
5. Xác minh đích đã xử lý đầy đủ tới mốc chuyển đổi.
```

Thứ tự chi tiết phụ thuộc nguồn và công cụ. Không tự suy ra rằng đọc bảng trước rồi bật CDC sau sẽ không mất thay đổi.

Cần giải thích được:

- Sự kiện nào thuộc snapshot, sự kiện nào thuộc phần thay đổi.
- Có thể phát sinh khoảng trống hoặc trùng lặp ở ranh giới không.
- Cách áp dụng lại mà không làm sai trạng thái đích.
- Cách giữ thứ tự cho cùng một khóa hoặc giao dịch.
- Cách truyền thao tác xóa và thay đổi schema.
- Thời hạn lưu log có đủ cho toàn bộ backfill và thời gian xử lý sự cố không.

Một timestamp tự đặt như “lúc bắt đầu job” không mặc nhiên tương đương mốc commit của nguồn.

### 8.2 Đừng chỉ kiểm tra độ trễ

Độ trễ gần bằng không có thể xuất hiện khi bộ thu thập đang lỗi và không nhận sự kiện mới. Cần theo dõi cùng lúc:

- Tiến độ nguồn và đích.
- Số lượng sự kiện nhận và áp dụng.
- Lỗi, hàng đợi và các bản ghi bị cách ly.
- Heartbeat hoặc tín hiệu nguồn vẫn hoạt động.
- Mốc đối chiếu cuối đã xác nhận.

Với dữ liệu có giao dịch nhiều bảng, “bảng A bắt kịp” và “bảng B bắt kịp” chưa đủ nếu hệ thống đích công bố hai bảng ở trạng thái khác nhau. Có thể cần mốc công bố chung hoặc snapshot phục vụ theo phiên bản.

### 8.3 Một nơi có thẩm quyền ghi cho từng phạm vi

Trong suốt quá trình di chuyển, nên có bảng trạng thái như sau:

| Phạm vi | Nguồn ghi có thẩm quyền | Nơi phục vụ đọc | Mốc đối chiếu | Người chịu trách nhiệm |
|---|---|---|---|---|
| Miền đơn hàng trước cutover | Hệ thống nguồn hiện tại | Kho cũ | Mốc đã ghi nhận | Nhóm dữ liệu đơn hàng |
| Miền đơn hàng chạy shadow | Hệ thống nguồn hiện tại | Kho cũ; đích chỉ kiểm thử | Mốc chung của hai phía | Nhóm di chuyển |
| Miền đơn hàng sau cutover phân tích | Hệ thống nguồn hiện tại | Đích mới | Mốc xuất bản đích | Nhóm vận hành đích |

Ở ví dụ này, di chuyển kho phân tích không thay nơi nhận giao dịch gốc. Nếu nhiệm vụ còn chuyển cả hệ thống ghi, cần một kế hoạch chuyển quyền ghi riêng.

## 9. Thiết kế quay lui trước khi chuyển đổi

Phân biệt:

- **Quay lui chuyển đổi**: đưa người dùng hoặc lịch tác vụ về hệ thống cũ.
- **Khôi phục dữ liệu**: phục hồi trạng thái từ bản sao lưu, snapshot hoặc log.
- **Sửa tiến**: giữ đích là hệ thống chính rồi sửa lỗi và tái xử lý có kiểm soát.

### Trường hợp quay lui tương đối đơn giản

Đích chỉ nhận dữ liệu sao chép và chưa có thay đổi độc lập. Nguồn vẫn được cập nhật, pipeline cũ còn hoạt động và có đủ năng lực. Có thể chuyển tải đọc về hệ thống cũ sau khi kiểm tra điều kiện phục vụ.

Ngay cả trường hợp này vẫn phải xét tác dụng phụ: báo cáo đã xuất, thông báo đã gửi hoặc tác vụ downstream đã chạy không tự biến mất khi đổi kết nối.

### Trường hợp quay lui không còn đơn giản

Đích đã nhận các thay đổi mà nguồn chưa có. Chuyển người dùng về nguồn có thể làm mất khả năng nhìn thấy những thay đổi đó.

Trước khi cho phép đích nhận ghi độc lập, cần chọn một trong các hướng có kiểm chứng:

- Đồng bộ ngược với quy tắc xung đột rõ ràng.
- Dừng ghi, trích xuất phần chênh lệch và áp dụng về nguồn theo quy trình.
- Khôi phục và phát lại dữ liệu theo một kế hoạch đã diễn tập.
- Dùng sửa tiến nếu đó là phương án ít rủi ro hơn và được chấp thuận.

Không hứa “quay lui trong 5 phút” chỉ vì thao tác đổi chuỗi kết nối mất 5 phút.

### RPO và RTO trong bối cảnh di chuyển

- **RPO**: mức mất dữ liệu có thể chấp nhận, thường được diễn đạt bằng một khoảng thời gian.
- **RTO**: mục tiêu thời gian để khôi phục mức dịch vụ đã xác định.

Cần chỉ rõ chúng áp dụng cho dịch vụ nào. Kho phân tích cho phép trễ 30 phút không có nghĩa hệ thống giao dịch được phép mất 30 phút dữ liệu.

## 10. Dùng DataOps để kiểm soát chuyển đổi

Trong một dự án có dbt, Spark và bộ điều phối tác vụ, các công cụ hỗ trợ các phần khác nhau:

- **dbt**: quản lý mô hình biến đổi, kiểm tra dữ liệu, quan hệ phụ thuộc và tài liệu.
- **Spark**: xử lý backfill hoặc biến đổi quy mô lớn, với cấu hình đọc/ghi và xử lý lại phù hợp.
- **Bộ điều phối**: thể hiện phụ thuộc tác vụ, lịch chạy, retry, timeout và điều kiện công bố.
- **Quan sát và lineage**: truy vết dữ liệu từ nguồn đến sản phẩm, tìm người bị ảnh hưởng khi có sai khác.

Không công cụ nào tự quyết định dữ liệu đã đủ đúng để chuyển hệ thống. Cần biến tiêu chí chấp nhận thành các cổng kiểm tra có người sở hữu.

### Một manifest cho mỗi lần diễn tập hoặc cutover

Ví dụ cấu trúc tài liệu, không phải cấu hình có thể chạy trực tiếp:

```yaml
migration_run: orders-wave-02-rehearsal
scope:
  - orders
  - order_lines
  - customer_dimension_dependency
source_boundary: "<mốc snapshot/commit và giao thức xác định>"
target_boundary: "<mốc áp dụng đã xác minh>"
transform_version: "<phiên bản logic đã cố định>"
acceptance:
  missing_primary_keys: 0
  duplicate_primary_keys: 0
  unexplained_revenue_difference: 0
  freshness_target_minutes: 5
decision:
  result: "<go hoặc no-go>"
  technical_owner: "<người chịu trách nhiệm>"
  business_owner: "<người chấp nhận số liệu>"
rollback:
  latest_safe_decision_time: "<mốc đã diễn tập>"
  new_writes_policy: "<cách xử lý thay đổi phát sinh>"
```

Các ngưỡng trong ví dụ là giả định cho một tình huống học tập. Dự án thật phải xác định chúng theo hợp đồng dữ liệu và mục tiêu dịch vụ.

### Ví dụ SQL đối chiếu theo nhóm

Giả sử hai tập dữ liệu đã được đóng tại cùng mốc, có cùng quy tắc tiền tệ và cùng schema:

```sql
-- SQL minh họa: nguồn và đích đã được đưa vào hai bảng đối chiếu.
-- Tiền dùng kiểu decimal; tổng bằng 0 không thay thế kiểm tra null riêng.
WITH old_summary AS (
    SELECT
        business_date,
        COUNT(*) AS row_count,
        COALESCE(SUM(net_amount), 0) AS net_amount
    FROM old_orders_at_boundary
    GROUP BY business_date
),
new_summary AS (
    SELECT
        business_date,
        COUNT(*) AS row_count,
        COALESCE(SUM(net_amount), 0) AS net_amount
    FROM new_orders_at_boundary
    GROUP BY business_date
)
SELECT
    COALESCE(o.business_date, n.business_date) AS business_date,
    o.row_count AS old_count,
    n.row_count AS new_count,
    o.net_amount AS old_amount,
    n.net_amount AS new_amount
FROM old_summary o
FULL OUTER JOIN new_summary n
    ON o.business_date = n.business_date
WHERE o.business_date IS NULL
   OR n.business_date IS NULL
   OR o.row_count <> n.row_count
   OR o.net_amount <> n.net_amount;
```

Giả định `business_date` không null phải được kiểm tra riêng. Đoạn SQL này chỉ tìm sai khác tổng hợp theo ngày; nó không phát hiện mọi sai khác ở cấp bản ghi. Hai lỗi ngược chiều có thể triệt tiêu tổng tiền. Cần thêm kiểm tra khóa, null, giá trị từng bản ghi theo phạm vi rủi ro, quan hệ giữa bảng và định nghĩa nghiệp vụ.

Nếu dùng hash để hỗ trợ đối chiếu, phải chuẩn hóa null, kiểu số, timezone và cách mã hóa. Hash trùng không phải bằng chứng tuyệt đối rằng mọi dữ liệu đều đúng.

## 11. Kịch bản minh họa: Chuyển kho báo cáo sang lakehouse

### 11.1 Dữ kiện giả định

Một doanh nghiệp có:

- 12 TB dữ liệu lịch sử.
- Ba miền: bán hàng, kho vận và marketing.
- Bán hàng và kho vận dùng chung chiều sản phẩm.
- Marketing có thể tách tương đối độc lập.
- Dashboard bán hàng phải mới không quá 5 phút.
- Cửa sổ chuyển tải đọc tối đa 45 phút.
- Ngân sách chỉ đủ duy trì xử lý đôi trong 4 tuần.
- Hệ thống giao dịch nguồn không thay đổi trong dự án này.

### 11.2 Lựa chọn đề xuất

**Chia theo miền, chạy song song có giới hạn, chuyển tải đọc theo từng đợt.**

Lý do:

1. Không thể nạp 12 TB trong cửa sổ 45 phút, nên phải nạp trước.
2. Marketing đủ độc lập để thử quy trình với vùng ảnh hưởng nhỏ.
3. Bán hàng và kho vận cần thống nhất chiều sản phẩm trước khi tách đợt.
4. Độ mới 5 phút đòi hỏi kiểm chứng luồng cập nhật, không chỉ nạp lịch sử.
5. Ngân sách 4 tuần buộc giai đoạn chạy song song có điều kiện kết thúc rõ ràng.
6. Vì không chuyển nơi ghi giao dịch, tránh thêm ghi kép ở ứng dụng chỉ để di chuyển kho phân tích.

### 11.3 Trình tự khả thi

- **Chuẩn bị**: chốt hợp đồng dữ liệu, kiểm kê người dùng, cố định phiên bản biến đổi và kiểm tra quyền.
- **Nền dùng chung**: đưa chiều sản phẩm và các phụ thuộc liên quan sang đích, kiểm chứng cách quản lý lịch sử.
- **Đợt marketing**: backfill, bắt kịp, đối chiếu, chuyển nhóm dashboard và theo dõi.
- **Đợt bán hàng/kho vận**: lựa chọn chuyển chung hoặc tách sau khi chứng minh được ranh giới phụ thuộc.
- **Kết thúc**: xác minh mọi người dùng đã chuyển, giữ khả năng phục hồi theo thời hạn đã duyệt, sau đó mới ngừng lịch cũ và xử lý dữ liệu cũ theo chính sách.

Không thể khẳng định toàn bộ việc này sẽ hoàn thành trong 4 tuần nếu chưa đo khối lượng công việc và chu kỳ nghiệp vụ. Nếu bằng chứng cần thiết không thể thu đủ trong ngân sách, phải giảm phạm vi, điều chỉnh lịch hoặc xin thay đổi ràng buộc, thay vì hạ tiêu chuẩn một cách âm thầm.

## 12. Các lỗi lựa chọn thường gặp

### “Ít downtime nhất chắc chắn tốt nhất”

Một phương án giảm downtime bằng ghi kép nhưng không xử lý lệch dữ liệu có thể gây hậu quả lớn hơn một cửa sổ tạm dừng đã được kiểm soát.

**Cách sửa:** đánh giá cùng lúc độ đúng, khả năng phục hồi và chi phí vận hành.

### “Chạy song song là có dự phòng”

Nếu hệ thống cũ đã bị dừng cập nhật, không còn đủ năng lực hoặc không ai kiểm tra, nó không phải phương án quay lui đáng tin cậy.

**Cách sửa:** diễn tập việc phục vụ bằng nguồn cũ trong phạm vi và thời hạn đã cam kết.

### “Chuyển từng bảng nên rủi ro luôn nhỏ”

Các bảng có phụ thuộc chặt có thể khiến một lần chuyển nhỏ tạo lỗi trên nhiều sản phẩm dữ liệu.

**Cách sửa:** chia theo đơn vị nghiệp vụ và đồ thị phụ thuộc, không chỉ số lượng bảng.

### “Row count bằng nhau là xong”

Bản ghi có thể bị đổi giá trị, sai khóa, sai timezone hoặc sai phép nối mà tổng số dòng vẫn giữ nguyên.

**Cách sửa:** đối chiếu nhiều lớp, có kiểm tra nghiệp vụ và cùng mốc dữ liệu.

### “Sau cutover mới bổ sung cảnh báo”

Nếu không nhìn thấy backlog, dữ liệu bị cách ly hoặc lỗi quyền trước đó, bạn có thể phát hiện sự cố qua người dùng đầu tiên.

**Cách sửa:** đưa quan sát, chất lượng và diễn tập phục hồi vào tiêu chí sẵn sàng.

### “Copy thêm dữ liệu không ảnh hưởng bảo mật”

Bản sao ở đích có thể vô tình mở rộng quyền truy cập hoặc giữ dữ liệu quá hạn.

**Cách sửa:** kiểm tra phân quyền, che dữ liệu, nhật ký và thời hạn lưu giữ trong cả giai đoạn song song lẫn ngừng hệ thống cũ.

## 13. Bài tập thực hành

### Đề bài

Một nhóm cần chuyển phạm vi đơn hàng sang kho dữ liệu mới. Các số dưới đây là giả định riêng của bài tập:

- Dữ liệu lịch sử: 6 TB = 6.000 GB.
- Tốc độ nạp lịch sử đầu cuối: 250 GB/giờ.
- Tốc độ phát sinh thay đổi: 15 GB/giờ.
- Tốc độ áp dụng thay đổi ở đích: 75 GB/giờ.
- Backlog sau backfill: 90 GB.
- Thời gian gián đoạn tối đa: 40 phút.
- Kiểm tra bắt buộc, đổi kết nối và quan sát ban đầu cần tổng cộng 18 phút.
- Phải giữ riêng 10 phút dự phòng.
- Đích chưa nhận ghi độc lập; hệ thống nguồn vẫn là nơi ghi có thẩm quyền.
- Đơn hàng và chi tiết đơn hàng phải có cùng mốc công bố; danh mục sản phẩm đã được sao chép và kiểm chứng.
- Để đơn giản, bỏ qua biến động tốc độ và thời gian thiết lập trong phần tính toán.

Hãy:

1. Tính thời gian nạp lịch sử.
2. Tính thời gian bắt kịp từ backlog 90 GB khi nguồn còn hoạt động.
3. Tính ngân sách còn lại cho đồng bộ cuối trong cửa sổ 40 phút.
4. Tính backlog tối đa theo ngân sách đó nếu đã dừng ghi.
5. Đề xuất cách kết hợp ba chiến lược, nêu điều kiện go/no-go.
6. Giải thích điều gì thay đổi nếu đích bắt đầu nhận ghi độc lập.

### Tự đối chiếu

**1. Nạp lịch sử:**

```text
6.000 / 250 = 24 giờ
```

Không thể thực hiện toàn bộ trong cửa sổ 40 phút.

**2. Bắt kịp khi nguồn còn hoạt động:**

```text
Tốc độ giảm backlog = 75 - 15 = 60 GB/giờ
Thời gian ước lượng = 90 / 60 = 1,5 giờ
```

**3. Ngân sách đồng bộ cuối:**

```text
40 - 18 - 10 = 12 phút
```

**4. Backlog tối đa khi đã dừng ghi:**

```text
75 × 12/60 = 15 GB
```

Đây là ngưỡng lý thuyết theo giả định. Trong kế hoạch thật nên dùng kết quả diễn tập, biên an toàn và giới hạn giao dịch lớn. Khoản dự phòng 10 phút cũng không tự đồng nghĩa đã đủ để quay lui; nếu cần quay lui trong cùng cửa sổ, phải xác định thời gian và điểm quyết định tương ứng.

**5. Phương án có thể chấp nhận:**

- Nạp trước lịch sử.
- Chạy song song để đối chiếu đơn hàng và chi tiết đơn hàng tại cùng mốc.
- Nếu tổng dự án còn các miền độc lập, chuyển phạm vi đơn hàng như một đợt riêng.
- Trong đợt đó, chuyển quyền phục vụ chung cho nhóm phụ thuộc khi đạt điều kiện.
- Chỉ go khi backlog, bộ kiểm tra, độ mới, quyền truy cập và năng lực phục vụ đều đạt; hủy nếu một điều kiện bắt buộc không đạt.
- Chuẩn bị quay tải đọc về nguồn cũ, đồng thời kiểm soát các tác vụ downstream đã phát sinh.

**6. Khi đích nhận ghi độc lập:**

Không còn được mặc định chỉ đổi kết nối về nguồn là đủ. Phải quản lý phần ghi mới, khả năng đồng bộ ngược, xung đột và phương án sửa tiến hoặc phục hồi. Nếu chưa có lời giải được kiểm chứng, không nên cho phép chuyển quyền ghi.

## 14. Checklist trước quyết định cuối

- [ ] Đã xác định phạm vi, chủ sở hữu và đồ thị phụ thuộc.
- [ ] Đã chọn rõ cách chia đợt, thời gian cùng tồn tại và cách cutover.
- [ ] Có một nơi ghi có thẩm quyền cho từng phạm vi.
- [ ] Snapshot và thay đổi nối tiếp nhau không có khoảng trống chưa giải thích.
- [ ] Có cách xử lý bản ghi trùng, xóa, đến muộn và thay đổi schema.
- [ ] Backlog có thể giảm và thời hạn lưu log đủ cho xử lý sự cố.
- [ ] Bộ đối chiếu dùng cùng mốc và có kiểm tra ngữ nghĩa nghiệp vụ.
- [ ] Độ mới, hiệu năng, bảo mật và quyền truy cập đã được thử.
- [ ] Cửa sổ chuyển đổi, dự phòng và thời gian quay lui đã được tính riêng.
- [ ] Điểm không thể quay lui đơn giản được gọi tên rõ.
- [ ] Có người ra quyết định go/no-go và thời hạn ra quyết định.
- [ ] Có điều kiện kết thúc chạy song song và ngừng hệ thống cũ.
- [ ] Lineage, tài liệu, lịch điều phối và trách nhiệm vận hành được cập nhật.

## Kết luận

Di chuyển từng phần giúp giới hạn phạm vi thay đổi. Chạy song song tạo bằng chứng trước khi chuyển. Chuyển đổi tập trung gom việc đổi quyền phục vụ vào một cửa sổ rõ ràng. Phương án tốt thường kết hợp cả ba theo phụ thuộc và ràng buộc thực tế.

Hãy chọn chiến lược dựa trên **độ đúng có thể chứng minh, thời gian có thể đo và khả năng phục hồi đã diễn tập**, không chỉ dựa trên tốc độ sao chép hay một khẩu hiệu “không downtime”.
