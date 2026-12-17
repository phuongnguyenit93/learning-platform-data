# Phân tích tác động của dữ liệu đến muộn và chỉnh sửa hồi tố

Một báo cáo ngày hôm qua có thể thay đổi sau khi được công bố. Có thể một đơn hàng đến chậm do nguồn gián đoạn; một trạng thái hủy được gửi muộn; hoặc một giá trị tiền đã ghi sai được sửa với hiệu lực trong quá khứ. Nếu nền tảng chỉ cập nhật dòng mới nhất mà không giữ nghĩa thời gian và dấu vết, người dùng sẽ khó biết vì sao số liệu đổi.

Trong Data Engineering, dữ liệu đến muộn và chỉnh sửa hồi tố ảnh hưởng tới mô hình fact, dimension, bảng tổng hợp và các sản phẩm downstream. Kho dữ liệu hoặc lakehouse cần có quy tắc ghi và công bố phù hợp; dbt, Spark, bộ điều phối, kiểm tra chất lượng, lineage và DataOps giúp triển khai và theo dõi việc tính lại. Công cụ không tự quyết định nên sửa báo cáo cũ, giữ nguyên phiên bản đã chốt hay ghi một điều chỉnh riêng.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt dữ liệu đến muộn, sai thứ tự, bản sao và chỉnh sửa hồi tố.
- Tách thời gian nghiệp vụ, thời gian hiệu lực và thời gian nền tảng biết dữ liệu.
- Phân tích ảnh hưởng lên fact, dimension lịch sử, tổng hợp và báo cáo đã công bố.
- Chọn chính sách chấp nhận, điều chỉnh hoặc tính lại theo yêu cầu sản phẩm.
- Xác định phạm vi nạp bù dựa trên dữ liệu và phụ thuộc bị ảnh hưởng.
- Giữ khả năng giải thích các phiên bản kết quả và kiểm tra phục hồi an toàn.

## 2. Không phải mọi dữ liệu cũ nhận hôm nay đều cùng một loại

| Tình huống | Ý nghĩa | Ví dụ |
|---|---|---|
| Đến muộn | Dữ liệu tới nền tảng sau thời điểm dự kiến hoặc sau mốc phục vụ | Đơn tạo ngày 01/05 nhưng nhận sáng 02/05 sau giờ chốt |
| Đến sai thứ tự | Thứ tự tiếp nhận khác thứ tự sự kiện hoặc phiên bản | Phiên bản 3 nhận trước phiên bản 2 |
| Bản sao gửi lại | Cùng sự kiện được nhận nhiều lần | Nguồn gửi lại sau khi không nhận xác nhận |
| Chỉnh sửa hồi tố | Thông tin được sửa với hiệu lực cho thời điểm hoặc kỳ quá khứ | Ngày 03/05 sửa số tiền của đơn ngày 01/05 |
| Thay đổi nghiệp vụ mới | Sự việc mới xảy ra hiện tại, có liên quan đối tượng cũ | Hôm nay một đơn cũ bị hủy theo một quyết định mới |

Một dòng có thể vừa đến muộn vừa là chỉnh sửa hồi tố. Cũng có thể nó chỉ là bản sao không tạo thông tin nghiệp vụ mới. Cần nhận diện theo khóa sự kiện, phiên bản và nghĩa hiệu lực, không chỉ dựa vào timestamp nhận.

Một lần hủy phát sinh hôm nay có hiệu lực hôm nay khác một bản sửa cho biết “đơn đã bị hủy từ hôm qua”. Cách ghi vào báo cáo phụ thuộc định nghĩa chỉ số. Không được tự coi mọi cập nhật đơn cũ là sửa sai quá khứ.

## 3. Các trục thời gian cần được giữ rõ

### 3.1. Những mốc thường cần phân biệt

| Mốc | Câu hỏi trả lời |
|---|---|
| Thời điểm tạo đối tượng hoặc sự kiện | Nghiệp vụ phát sinh khi nào? |
| Thời điểm hiệu lực | Từ khi nào thông tin hoặc trạng thái này có giá trị nghiệp vụ? |
| Thời điểm nguồn ghi nhận/commit | Khi nào nguồn xác nhận thay đổi, nếu giao diện cung cấp đúng nghĩa này? |
| Thời điểm tiếp nhận | Khi nào nền tảng nhận được dữ liệu? |
| Thời điểm công bố | Khi nào phiên bản kết quả được đưa cho người dùng? |
| Mốc chốt | Lần báo cáo sử dụng phần dữ liệu được xác nhận đến đâu? |

Một cột `updated_at` không mặc nhiên biểu diễn tất cả các mốc trên. Cần đọc hợp đồng nguồn và xác minh semantics của trường.

### 3.2. Hai câu hỏi về quá khứ

Có hai nhu cầu khác nhau:

1. **Theo hiểu biết hiện tại, điều gì có hiệu lực trong quá khứ?**
2. **Tại lần công bố trước đây, nền tảng đã biết điều gì?**

Một lịch sử chỉ giữ thời gian hiệu lực có thể hỗ trợ câu hỏi thứ nhất nhưng chưa đủ câu hỏi thứ hai nếu các phiên bản đã bị ghi đè. Khi cần cả hai, có thể sử dụng mô hình hai trục thời gian: thời gian hiệu lực nghiệp vụ và thời gian hệ thống ghi nhận hoặc biết thông tin.

Không phải mọi bảng đều cần mô hình hai trục. Có thể giữ sự kiện gốc, phiên bản nguồn và các bản công bố đủ để đáp ứng nhu cầu. Điều quan trọng là xác định câu hỏi phải trả lời, rồi chứng minh dữ liệu được giữ đủ trong thời hạn chính sách cho phép.

### 3.3. Ngày báo cáo không bằng ngày nhận

Một đơn tạo lúc 23:58 theo giờ nghiệp vụ nhưng nhận lúc 00:05 hôm sau thường vẫn thuộc ngày tạo nếu chỉ số được định nghĩa theo ngày tạo. Phân vùng lớp gốc theo ngày nhận có thể phù hợp vận hành, nhưng không thay đổi ngày nghiệp vụ của đơn.

Nếu tìm dữ liệu muộn chỉ trong phân vùng ngày nghiệp vụ, có thể không thấy nó ở lớp gốc. Cần hiểu cả cách tổ chức vật lý và thời gian dùng để báo cáo.

## 4. Ví dụ xuyên suốt: một ngày báo cáo qua nhiều mốc chốt

### 4.1. Quy tắc của ví dụ

Một doanh nghiệp tính **giá trị đặt hàng của các đơn có trạng thái paid tại mốc chốt**, phân theo ngày tạo đơn. Tên này không đồng nghĩa doanh thu kế toán. Ví dụ chưa xét giao hàng, hoàn tiền, thuế hoặc các quy tắc ghi nhận kế toán.

Quy ước:

- Tất cả thời điểm trong bảng dùng múi giờ `Asia/Ho_Chi_Minh`; tiền tính bằng VND.
- Mã đơn duy nhất trong nguồn đang xét.
- Nguồn cung cấp `source_version` tăng theo từng đơn; bản cập nhật là trạng thái đầy đủ của đơn, không phải số gia để cộng.
- Cùng sự kiện có thể được gửi lại; phải chống trùng theo định danh nguồn phù hợp.
- Ngày tạo đơn không đổi trong ví dụ.
- Mỗi mốc chốt chỉ dùng dữ liệu đã nhận **trước** mốc đó; dòng nhận đúng mốc thuộc lần chốt sau theo quy tắc nửa mở.
- Những phiên bản dưới đây đều đã có hiệu lực trước các mốc báo cáo sử dụng chúng; không có thay đổi được hẹn hiệu lực trong tương lai.

### 4.2. Chuỗi dữ liệu nhận

| Đơn | Phiên bản | Ngày giờ tạo | Trạng thái | Giá trị | Hiệu lực của thông tin | Nền tảng nhận |
|---:|---:|---|---|---:|---|---|
| 101 | 1 | 01/05 10:00 | paid | 100.000 | 01/05 10:00 | 01/05 10:01 |
| 102 | 1 | 01/05 18:00 | paid | 200.000 | 01/05 18:00 | 02/05 09:00 |
| 103 | 1 | 01/05 20:00 | paid | 150.000 | 01/05 20:00 | 01/05 20:01 |
| 103 | 2 | 01/05 20:00 | canceled | 150.000 | 01/05 22:00 | 02/05 11:00 |
| 101 | 2 | 01/05 10:00 | paid | 120.000 | 01/05 10:00 | 03/05 09:00 |

Năm là năm giả định cố định của bộ bài, có thể dùng 2025 khi tạo fixture SQL. Dòng cuối là sửa giá trị có hiệu lực hồi tố cho đơn 101. Dòng hủy đơn 103 cũng tới muộn so với thời điểm hiệu lực.

### 4.3. Kết quả qua các lần chốt

| Mốc chốt | Trạng thái được chọn | Số đơn paid đã biết | Tổng giá trị paid |
|---|---|---:|---:|
| 02/05 08:00 | 101 v1; 103 v1 | 2 | 250.000 |
| 02/05 10:00 | 101 v1; 102 v1; 103 v1 | 3 | 450.000 |
| 02/05 12:00 | 101 v1; 102 v1; 103 v2 | 2 | 300.000 |
| 03/05 10:00 | 101 v2; 102 v1; 103 v2 | 2 | 320.000 |

Số liệu tăng rồi giảm không tự chứng minh pipeline không ổn định. Mỗi kết quả phản ánh thông tin đã biết tại một mốc khác nhau. Cần công bố đúng phạm vi và lưu được dấu vết để giải thích:

```text
250.000 + 200.000 - 150.000 + 20.000 = 320.000 VND
```

Các số gia trên là phần chênh giữa những kết quả, không có nghĩa phải thực hiện công bố bằng cách cộng số gia vào bảng mà không có chống trùng. Có thể tính lại phạm vi rồi thay thế nhất quán để giảm rủi ro áp dụng hai lần.

250.000 không được tuyên bố là tổng đầy đủ mọi đơn của ngày nếu chưa có bằng chứng nguồn đã đủ. Kết quả cuối của bảng ví dụ cũng chỉ “cuối” trong bộ dữ kiện đã cho; dữ liệu thật có thể còn thay đổi theo chính sách.

## 5. Tác động lên fact giao dịch và bảng trạng thái

### 5.1. Fact đến muộn

Một giao dịch mới tới muộn có thể cần thêm vào kỳ nghiệp vụ cũ. Kiểm tra xem nó đã được nhận trước đó chưa, có phải bản sao không và phạm vi tổng hợp nào chịu ảnh hưởng.

Chỉ quét dữ liệu có ngày nghiệp vụ bằng ngày hiện tại sẽ bỏ sót. Một cơ chế tăng dần dựa trên tiến độ nhận có thể phát hiện bản ghi mới, sau đó xác định ngày nghiệp vụ phải tính lại.

### 5.2. Phiên bản cũ đến sau phiên bản mới

Nếu phiên bản 2 của đơn đã được chấp nhận rồi phiên bản 1 mới đến, bảng trạng thái hiện tại không được lùi về phiên bản 1 chỉ vì nó được nhận sau.

Cần dùng thứ tự phiên bản nguồn được xác nhận, cùng chính sách xung đột. Nếu hai payload khác nhau có cùng phiên bản đáng lẽ duy nhất, không chọn tùy ý bằng thời gian nhận.

### 5.3. Sửa giá trị không phải thêm giao dịch mới

Trong ví dụ, đơn 101 đổi 100.000 thành 120.000. Với bảng trạng thái mới nhất, giá trị mới thay cho cũ. Cộng cả hai thành 220.000 sẽ sai.

Nếu nguồn cung cấp sổ điều chỉnh có dấu, mỗi dòng có thể thực sự là một giao dịch điều chỉnh. Khi đó grain và cách cộng khác với bản trạng thái đầy đủ. Phải đọc semantics nguồn trước khi quyết định `UPDATE`, hợp nhất hay cộng dồn.

### 5.4. Sửa ngày hoặc chiều phân tích có thể tác động nhiều phạm vi

Nếu ngày tạo bị sửa từ ngày 01 sang ngày 02, cần loại đóng góp khỏi ngày cũ và thêm vào ngày mới. Nếu kênh bán bị sửa, cần cập nhật cả nhóm cũ lẫn nhóm mới.

Chỉ tính lại nhóm mới sẽ để lại đóng góp cũ, tạo tổng thừa. Cần biết giá trị trước và sau hoặc có khả năng tái tính những phạm vi liên quan từ nguồn đủ.

## 6. Tác động lên dimension và liên kết theo thời gian

### 6.1. Dimension đến sau fact

Một đơn có thể tới trước hồ sơ khách hàng hoặc sản phẩm. Các phương án có thể gồm:

- Chờ trong thời hạn được xác định trước công bố.
- Giữ fact với trạng thái chưa liên kết, sau đó cập nhật khi có dữ liệu.
- Dùng thành viên “chưa xác định” hoặc một bản ghi chờ được thiết kế.
- Cách ly phần dữ liệu cần xử lý nếu chưa đáp ứng điều kiện bắt buộc.

Không nên bỏ fact mà không theo dõi. Nếu dùng placeholder, cần quy tắc thay thế và truy vết; không tạo thêm một khách hàng mới cho mỗi lần thử lại của cùng mã nguồn.

### 6.2. Thuộc tính lịch sử được biết muộn

Xét ví dụ độc lập: khách hàng C7 chuyển từ vùng North sang South có hiệu lực lúc 00:00 ngày 10/05. Nền tảng chỉ nhận thông tin ngày 12/05.

Nếu báo cáo theo vùng có hiệu lực tại lúc đặt:

- Đơn ngày 09/05 thuộc North.
- Đơn ngày 11/05 thuộc South theo thông tin đúng đã biết sau ngày 12/05.

Một báo cáo công bố ngày 11/05 có thể đã gán đơn vào North vì lúc đó chưa biết thay đổi. Muốn giải thích cả kết quả cũ và kết quả điều chỉnh, cần giữ mốc biết hoặc phiên bản công bố tương ứng.

Dùng vùng hiện tại South cho mọi đơn quá khứ sẽ sửa sai cả đơn ngày 09/05. Dùng thời điểm nhận 12/05 làm thời điểm hiệu lực cũng không phản ánh đúng yêu cầu “vùng tại lúc đặt”.

### 6.3. Chỉnh sửa hồi tố có thể phải chia lại khoảng hiệu lực

Giả sử sau đó nguồn xác nhận chuyển vùng thực ra có hiệu lực từ 08/05 thay vì 10/05. Mô hình lịch sử phải điều chỉnh ranh giới liên quan và xác định các fact trong khoảng bị ảnh hưởng.

Cần kiểm tra:

- Khoảng có đúng quy tắc `[valid_from, valid_to)` không?
- Có bị chồng lấn hoặc tạo khoảng trống ngoài chính sách không?
- Fact đã gắn khóa phiên bản cũ có cần sửa không?
- Báo cáo nào dùng thuộc tính tại thời điểm sự kiện, báo cáo nào dùng thuộc tính hiện tại?
- Có phải giữ phiên bản ánh xạ đã biết ở lần công bố cũ không?

Một cơ chế theo dõi thay đổi dimension không tự giải quyết hồi tố nếu nó chỉ dùng thời điểm nền tảng phát hiện làm hiệu lực. Cần kiểm tra nguồn thực sự cung cấp mốc nào và mô hình đang hứa trả lời câu hỏi nào.

## 7. Tác động lên tổng hợp, chỉ số và sản phẩm downstream

### 7.1. Không phải chỉ số nào cũng sửa bằng một số gia đơn giản

- Tổng tiền có thể cập nhật theo chênh lệch nếu biết đúng giá trị cũ/mới và chống áp dụng trùng.
- Số đếm có thể tăng hoặc giảm khi bản ghi chuyển nhóm hoặc trạng thái.
- `COUNT(DISTINCT ...)` cần biết quan hệ thành viên; không luôn trừ một đơn vị khi loại một dòng.
- Trung bình cần giữ tổng và số lượng phù hợp hoặc tính lại phạm vi.
- Các chỉ số top, phân vị hoặc tập hợp có thể cần tái tính phức tạp hơn.

Nếu không có đủ thông tin để đảo tác động cũ, tính lại phạm vi từ dữ liệu chuẩn có thể an toàn hơn. Cần cân đối chi phí, độ trễ và khả năng kiểm chứng.

### 7.2. Chỉnh sửa một ngày có thể ảnh hưởng nhiều kỳ

Sửa dữ liệu ngày 01/05 có thể làm đổi tổng tuần, tháng, cửa sổ 7 ngày, chỉ số tăng trưởng, tập khách hàng đủ điều kiện hoặc đặc trưng mô hình. Phạm vi downstream không nhất thiết chỉ là phân vùng ngày 01/05.

Lineage cho biết mô hình nào phụ thuộc, nhưng còn cần hiểu ngữ nghĩa phạm vi. Một mô hình dùng cửa sổ 7 ngày có thể bị tác động ở nhiều ngày đầu ra sau ngày được sửa.

### 7.3. Cache, bản xuất và ứng dụng cần được xem xét

Cập nhật bảng gốc chưa bảo đảm dashboard, bản xuất hoặc dữ liệu phục vụ ứng dụng đã thay đổi. Cần biết các lớp làm mới theo lịch nào, có cần mất hiệu lực cache hoặc phát hành phiên bản mới không.

Nếu dữ liệu đã được dùng để ra quyết định, hệ thống không thể “thu hồi” quyết định chỉ bằng sửa bảng. Người sở hữu sản phẩm cần xác định mức thay đổi nào phải được thông báo và cách người dùng nhận biết phiên bản điều chỉnh.

### 7.4. Dữ liệu cho mô hình có rủi ro dùng thông tin tương lai

Một thuộc tính được biết sau thời điểm dự đoán nhưng có hiệu lực hồi tố không tự được phép xuất hiện trong tập huấn luyện giả lập tại thời điểm dự đoán đó. Nếu dùng mọi chỉnh sửa đã biết hiện nay mà bỏ qua mốc biết, có thể đưa thông tin tương lai vào đánh giá.

Nhu cầu tái hiện dữ liệu “sẵn có tại thời điểm quyết định” cần cả thông tin hiệu lực và khả năng biết. Đây là một lý do quan trọng để xác định đúng các trục thời gian, không chỉ giữ trạng thái đã sửa mới nhất.

## 8. Chính sách công bố cần được thống nhất

| Hướng xử lý | Khi có thể phù hợp | Điều phải làm rõ |
|---|---|---|
| Giữ kết quả tạm thời và cập nhật trong một thời hạn | Người dùng cần thông tin sớm và chấp nhận thay đổi | Nhãn tạm thời, thời hạn, cách sửa và mức đầy đủ |
| Chốt sau khoảng chờ | Có thể đợi để nhận thêm dữ liệu trễ | Cơ sở chọn khoảng chờ, phần vẫn đến sau và độ trễ phục vụ |
| Tính lại lịch sử theo thông tin mới | Cần báo cáo quá khứ theo hiểu biết hiện tại | Phiên bản, phạm vi và người dùng bị ảnh hưởng |
| Giữ bản công bố, phát hành bản điều chỉnh | Cần đối chiếu với số liệu đã từng được công bố | Cách chọn phiên bản và ngăn cộng cả bản cũ/mới |
| Ghi điều chỉnh vào kỳ riêng | Chỉ số được định nghĩa có kỳ điều chỉnh | Quy tắc gán kỳ, dấu và cách đối soát với kỳ gốc |
| Cách ly để xác minh | Thông tin xung đột hoặc chưa đủ căn cứ | Chủ sở hữu, thời hạn và ảnh hưởng tới mức phục vụ |

Không có chính sách mặc định phù hợp mọi chỉ số. Một mô hình có thể đồng thời có bảng restated theo hiểu biết mới nhất và bảng lưu các phiên bản đã công bố, nhưng cần giao diện rõ để người dùng không nhầm.

Điều kiện quyền truy cập và lưu giữ vẫn áp dụng cho lịch sử và bản sao. Nhu cầu điều tra không tự cho phép giữ mọi dữ liệu vô thời hạn.

## 9. Xử lý tăng dần có kiểm soát

### 9.1. Tách phát hiện thay đổi khỏi phạm vi tính lại

Một thiết kế có thể:

```mermaid
flowchart LR
    A[Đọc thay đổi theo tiến độ nguồn hoặc nhận] --> B[Chống trùng và chọn phiên bản]
    B --> C[Xác định khóa và phạm vi nghiệp vụ bị ảnh hưởng]
    C --> D[Tính lại đầu ra ứng viên]
    D --> E[Kiểm tra và đối soát]
    E --> F[Công bố phiên bản hoặc thay phạm vi]
    F --> G[Làm mới downstream và ghi metadata]
```

Ví dụ, dòng nhận ngày 03/05 của đơn 101 làm ngày tạo 01/05 bị ảnh hưởng. Pipeline nhận biết thay đổi mới theo tiến độ nạp, rồi tính lại đúng ngày nghiệp vụ thay vì chỉ tính ngày 03/05.

### 9.2. Khoảng đọc lại hữu hạn có giới hạn

Một pipeline có thể đọc lại ba ngày gần nhất để bắt dữ liệu trễ thường gặp. Nếu một chỉnh sửa của hai tháng trước xuất hiện, cửa sổ ba ngày theo ngày nghiệp vụ không tự tìm thấy nó.

Khoảng đọc lại cần có cơ sở phân bố trễ và yêu cầu. Cần đường xử lý ngoại lệ hoặc cơ chế nhận thay đổi đủ để phát hiện chỉnh sửa ngoài cửa sổ. Nếu nguồn không giữ hoặc không cung cấp thay đổi đó, phải nêu giới hạn; không thể cam kết đủ bằng một cửa sổ chọn tùy ý.

### 9.3. Watermark của streaming không quyết định chính sách báo cáo một mình

Watermark có thể giúp quản lý tiến độ thời gian sự kiện và giải phóng trạng thái theo cơ chế engine. Dữ liệu sau ngưỡng có thể bị loại, đưa vùng riêng hoặc yêu cầu điều chỉnh, tùy thiết kế.

Nếu engine bỏ một sự kiện khỏi phép tính cửa sổ, doanh nghiệp vẫn cần biết sự kiện đó có ảnh hưởng báo cáo đã công bố không. Nên theo dõi số lượng, giá trị và phạm vi bị xử lý theo đường muộn. Cấu hình kỹ thuật không thay thế quyết định nghiệp vụ về việc bỏ qua dữ liệu.

### 9.4. Thay thế phạm vi hoặc áp điều chỉnh phải idempotent

Nếu tính lại ngày, có thể ghi ứng viên rồi thay thế ngày theo cơ chế giao dịch hoặc commit bảng được hỗ trợ. Nếu áp số gia, cần định danh điều chỉnh và cơ chế ngăn áp hai lần.

Một lần thử lại sau lỗi phải không cộng thêm 20.000 cho đơn 101 lần nữa. Với luồng hoặc Spark, checkpoint thành công chưa tự bảo đảm mọi tác động ngoài phạm vi cơ chế là exactly once. Với warehouse hoặc lakehouse, cần kiểm tra phạm vi giao dịch, tranh chấp và phiên bản đang công bố.

## 10. Khôi phục một trạng thái theo mốc biết

SQL minh họa dưới đây dùng PostgreSQL và giả định bảng `order_versions` chứa các cột theo hợp đồng ví dụ. Đầu vào đã được kiểm tra xung đột và chống trùng; `source_version` xác định thứ tự mỗi đơn.

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2025-05-02 08:00:00+07:00' AS cutoff_at,
        TIMESTAMPTZ '2025-05-01 00:00:00+07:00' AS day_start_at,
        TIMESTAMPTZ '2025-05-02 00:00:00+07:00' AS day_end_at
),
known_versions AS (
    SELECT v.*
    FROM order_versions AS v
    CROSS JOIN params AS p
    WHERE v.ingested_at < p.cutoff_at
),
ranked AS (
    SELECT
        v.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, order_id
            ORDER BY source_version DESC
        ) AS version_rank
    FROM known_versions AS v
)
SELECT
    COUNT(*) AS paid_order_count,
    COALESCE(SUM(r.amount_vnd), 0) AS paid_order_amount_vnd
FROM ranked AS r
CROSS JOIN params AS p
WHERE r.version_rank = 1
  AND r.order_created_at >= p.day_start_at
  AND r.order_created_at <  p.day_end_at
  AND r.status = 'paid';
```

Câu lệnh trả 2 đơn và 250.000 VND với dữ kiện ở phần 4. Đổi mốc chốt tạo các phiên bản kết quả tương ứng trong bảng đối chiếu.

Câu lệnh này không phải truy vấn hai trục thời gian tổng quát. Nó tái tạo trạng thái mới nhất đã biết tại cutoff trong những điều kiện cụ thể của ví dụ. Nếu có thay đổi hiệu lực tương lai, nhiều giai đoạn hiệu lực hoặc một câu hỏi về trạng thái tại thời điểm nghiệp vụ khác, cần điều kiện thời gian và mô hình bổ sung phù hợp.

Cũng cần phân biệt `ingested_at` bất biến của lần tiếp nhận được giữ với thời điểm một tác vụ replay hôm nay. Nếu ghi đè mọi `ingested_at` thành giờ replay, khả năng tái hiện mốc biết cũ sẽ bị mất.

## 11. Quy trình phân tích và sửa dữ liệu hồi tố

1. **Phân loại thay đổi.** Bản sao, phiên bản cũ, sự kiện mới, sửa giá trị hay sửa hiệu lực?
2. **Xác định bằng chứng.** Nguồn nào, định danh nào, thứ tự và thời gian nào đáng tin?
3. **Tìm phạm vi trước/sau.** Khóa, ngày, nhóm và khoảng hiệu lực nào bị ảnh hưởng?
4. **Tìm phụ thuộc downstream.** Bảng tổng hợp, cửa sổ, dashboard, bản xuất và ứng dụng nào cần làm mới?
5. **Chọn cách công bố.** Thay thế, phát hành phiên bản, điều chỉnh hay chờ xác minh theo chính sách?
6. **Tính ứng viên và kiểm tra.** Đối soát số lượng, giá trị, khóa, phiên bản và các quy tắc thời gian.
7. **Công bố có kiểm soát.** Tránh xung đột với lịch thường kỳ và không cho phiên bản cũ ghi đè mới ngoài chủ đích.
8. **Ghi dấu vết.** Lưu nguyên nhân, phiên bản, phạm vi, chênh lệch và bằng chứng kiểm tra.
9. **Theo dõi kết quả.** Xác nhận downstream đã nhận phiên bản đúng và xử lý thông báo theo trách nhiệm được giao.

Các bước có thể được tự động hóa theo mức rủi ro và tần suất. Không phải mọi điều chỉnh nhỏ đều cần một quy trình thủ công dài, nhưng những điều kiện bắt buộc không được bỏ qua chỉ vì thay đổi đến thường xuyên.

## 12. Bài tập phân tích tác động

### 12.1. Đề bài

Dùng chuỗi đơn ở phần 4. Các câu hỏi bổ sung có dữ kiện sau:

- Báo cáo ngày 01/05 đầu tiên công bố lúc 08:00 ngày 02/05 theo mốc chốt 08:00.
- Nhóm có bảng tổng hợp ngày, tổng tháng và chỉ số tổng giá trị 7 ngày trượt, mỗi đầu ra ngày D bao gồm D và 6 ngày trước đó.
- Một tác vụ tự động chỉ tính lại những ngày nghiệp vụ từ ngày chạy trừ 2 đến ngày chạy, theo lịch đã quy định.
- Ngày 20/05 xuất hiện một chỉnh sửa có hiệu lực cho đơn ngày 01/05; chưa có cơ chế xử lý ngoài cửa sổ trên.

Hãy:

1. Giải thích bốn giá trị 250.000, 450.000, 300.000 và 320.000 VND qua các mốc chốt.
2. Phân biệt thay thế 100.000 bằng 120.000 với cộng thêm một giao dịch 120.000.
3. Nếu chỉ sửa bảng tổng hợp ngày 01/05, những đầu ra nào trong dữ kiện có thể vẫn sai?
4. Xác định các ngày đầu ra 7 ngày trượt có thể bị ảnh hưởng bởi một thay đổi giá trị ngày 01/05.
5. Cửa sổ đọc lại hiện tại có tự xử lý chỉnh sửa nhận ngày 20/05 không?
6. Muốn giải thích con số đã công bố lúc 08:00 ngày 02/05 sau khi đã điều chỉnh, cần giữ gì?
7. Nêu ba kiểm tra quan trọng trước khi công bố phiên bản điều chỉnh.

### 12.2. Phần tự đối chiếu

**Câu 1:** 250.000 là 101 v1 cộng 103 v1. Nhận thêm 102 làm tổng thành 450.000. Nhận trạng thái hủy có hiệu lực quá khứ của 103 loại 150.000, còn 300.000. Sửa giá trị 101 từ 100.000 lên 120.000 làm tăng 20.000, thành 320.000.

**Câu 2:** Nguồn cung cấp trạng thái đầy đủ của cùng đơn, nên phiên bản mới thay giá trị cũ. Cộng cả 100.000 và 120.000 sẽ tính cùng đơn hai lần. Nếu nguồn cung cấp số gia điều chỉnh, phải có hợp đồng khác và định danh điều chỉnh riêng.

**Câu 3:** Tổng tháng, các cửa sổ 7 ngày chứa 01/05 và mọi lớp cache hoặc bản xuất chưa làm mới có thể vẫn dùng giá trị cũ. Phạm vi chính xác phụ thuộc lineage và cách triển khai; không chỉ bảng ngày.

**Câu 4:** Với định nghĩa cửa sổ D cùng 6 ngày trước, thay đổi ngày 01/05 có thể ảnh hưởng đầu ra từ **01/05 đến 07/05**, gồm cả hai ngày. Ngày 08/05 chỉ bao gồm 02/05 đến 08/05 nên không chứa 01/05. Đây là tác động theo dữ kiện cửa sổ, không phải mọi chỉ số trượt đều có cùng phạm vi.

**Câu 5:** Không. Ngày 20/05, cửa sổ ngày nghiệp vụ 18/05 đến 20/05 không gồm 01/05. Cần phát hiện thay đổi qua tiến độ nguồn/nhận hoặc đường ngoại lệ, rồi xác định và tính lại phạm vi cũ. Nếu nguồn không cung cấp được thay đổi, đó là giới hạn cần làm rõ.

**Câu 6:** Cần giữ phần đầu vào hoặc snapshot phù hợp, mốc chốt, phiên bản logic, quy tắc múi giờ, định danh và thứ tự phiên bản, cùng bằng chứng lần công bố. Có thể giữ bản kết quả đã công bố để đối chiếu. Chỉ giữ trạng thái mới nhất mà không lịch sử thường không đủ tái hiện con số cũ.

**Câu 7:** Kiểm tra chọn phiên bản đúng và không trùng; đối soát chênh lệch tiền theo đơn; xác nhận phạm vi trước/sau và downstream; kiểm tra ngày hoặc hiệu lực biên; kiểm tra idempotency khi chạy lại; xác nhận phiên bản công bố không bị ghi lùi. Chọn các kiểm tra gắn với cơ chế và rủi ro của sản phẩm.

## 13. Câu hỏi tự kiểm tra

- Vì sao ngày nhận mới không tự biến một sự kiện thành nghiệp vụ của ngày nhận?
- Một bảng lịch sử hiệu lực đã đủ để biết người dùng từng thấy gì chưa?
- Khi sửa kênh của một đơn, vì sao phải xét cả nhóm cũ và nhóm mới?
- Một dimension đến muộn có thể làm thay đổi chỉ số mà fact không đổi như thế nào?
- Vì sao một khoảng watermark hoặc cửa sổ đọc lại không tự giải quyết mọi chỉnh sửa quá khứ?
- Khi nào nên tính lại một phạm vi thay vì cố áp số gia, và cần bằng chứng gì để lựa chọn?

Dữ liệu đến muộn và hồi tố là một phần của vòng đời dữ liệu, cần được thể hiện trong mô hình và chính sách công bố. Khi thời gian, phiên bản, phạm vi ảnh hưởng và provenance được giữ rõ, Data Engineer có thể cập nhật kết quả có kiểm soát, đồng thời giải thích được dữ liệu hiện tại và những gì đã từng được công bố.