# Tính kết quả xét tuyển theo phiên bản tiêu chí

> **Trọng tâm bài học:** Tính và giải trình kết quả xét tuyển từ bản chụp hồ sơ, phiên bản tiêu chí và kế hoạch chỉ tiêu của đúng cơ sở đào tạo, khóa và đợt xét. **Nguyên tắc cốt lõi:** Không chọn chính sách mới nhất một cách mặc định, không sửa mất lịch sử và không đồng nhất điểm đạt ngưỡng với quyền nhận suất chính thức.

## Mục tiêu học tập

Một hồ sơ có cùng điểm đầu vào nhưng có thể nhận kết quả khác nhau khi cơ sở đào tạo đổi trọng số, bảng quy đổi, điều kiện tối thiểu hoặc quy tắc xử lý đồng điểm. Vì vậy, kết quả xét tuyển phải trả lời được ba câu hỏi: **đã dùng dữ liệu nào, áp dụng bộ tiêu chí nào và vì sao hồ sơ nhận kết quả đó**.

Sau bài này, người học có thể:

- Xác định phiên bản tiêu chí áp dụng cho một đợt xét tuyển và nhóm hồ sơ.
- Tách kiểm tra điều kiện, tính điểm, xếp thứ tự và phân bổ chỉ tiêu.
- Đọc lại được phép tính, quyết định đồng điểm và kết quả khiếu nại từ dữ liệu đã chốt.
- Phân tích tác động của việc sửa điểm, đổi chính sách hoặc tính lại sau công bố.

Bài tập trung vào nghiệp vụ hồ sơ và xét tuyển trong quản lý đào tạo, không trình bày lại kỹ thuật BA cơ bản. **Toàn bộ cơ sở đào tạo, mã, điểm, chỉ tiêu và quy tắc dưới đây là giả định phục vụ học tập**, không phải quy chế tuyển sinh chung. Khi làm dự án thực tế, mỗi quy tắc phải có cơ sở đào tạo, phạm vi áp dụng, văn bản phê duyệt và phiên bản chính sách xác định.

## 1. “Kết quả xét tuyển” gồm nhiều quyết định

Không nên dùng một cờ `passed = true` để đại diện cho toàn bộ quá trình.

| Lớp quyết định | Câu hỏi nghiệp vụ | Ví dụ kết quả |
| --- | --- | --- |
| Tính hợp lệ của hồ sơ | Hồ sơ và minh chứng có đủ để xét tại thời điểm chốt không? | Đủ dữ liệu, chờ bổ sung, thiếu minh chứng bắt buộc |
| Điều kiện dự tuyển | Hồ sơ có đạt các điều kiện tối thiểu theo chính sách không? | Đủ điều kiện hoặc không đủ điều kiện, kèm mã lý do |
| Điểm xét tuyển | Điểm nào được tính theo công thức và bảng quy đổi nào? | 85,00 điểm theo phiên bản XT-CNTT-1.0 |
| Thứ tự xét | Hồ sơ đứng trước hay sau hồ sơ khác theo quy tắc so sánh nào? | Đứng sau hồ sơ có cùng tổng điểm nhưng điểm bài kiểm tra cao hơn |
| Phân bổ chỉ tiêu | Với chỉ tiêu, nguyện vọng và ràng buộc hiện tại, hồ sơ có được đề xuất nhận một suất không? | Đề xuất trúng tuyển, danh sách chờ, chưa phân bổ được |
| Quyết định chính thức | Kết quả đã được người có thẩm quyền duyệt và công bố chưa? | Chưa duyệt hoặc đã công bố |
| Xác nhận nhập học | Người được tuyển có xác nhận và hoàn tất thủ tục không? | Chưa xác nhận, đã xác nhận, từ chối hoặc hết hạn |

Một người đủ điều kiện không nhất thiết có suất. Người có điểm cao nhất trong một ngành cũng chưa chắc được phân bổ ngành đó nếu đợt xét có cơ chế ưu tiên nguyện vọng khác. Người được công bố trúng tuyển chưa đồng nghĩa đã nhập học.

Các trạng thái nên được lưu theo từng lớp quyết định hoặc có quan hệ chuyển trạng thái rõ ràng. Tránh để một giá trị “đạt” vừa có nghĩa đủ giấy tờ, vừa có nghĩa vượt ngưỡng, vừa có nghĩa đã nhập học.

## 2. Định danh đúng phạm vi của bộ tiêu chí

### 2.1. Bộ tiêu chí không chỉ là công thức

Một gói tiêu chí xét tuyển có thể gồm:

1. Điều kiện đối tượng và thời hạn tiếp nhận.
2. Danh mục minh chứng hợp lệ, yêu cầu xác minh và cách xử lý thiếu dữ liệu.
3. Công thức tính điểm, thang điểm, bảng quy đổi, quy tắc ưu tiên.
4. Ngưỡng điều kiện, ngưỡng điểm xét, cách làm tròn và giới hạn điểm.
5. Nhóm so sánh, thứ tự phá hòa và xử lý đồng điểm ở ranh giới chỉ tiêu.
6. Cơ chế xét nguyện vọng, chống nhận nhiều suất trái quy định.
7. Quy định sử dụng chỉ tiêu, danh sách chờ và các trường hợp ngoại lệ.
8. Thẩm quyền phê duyệt, công bố, điều chỉnh và giải quyết khiếu nại.

Nếu chỉ lưu tên công thức mà không lưu phiên bản bảng quy đổi chứng chỉ, kết quả vẫn chưa tái hiện được.

### 2.2. Khóa nghiệp vụ để tìm phiên bản

Tối thiểu cần xác định các chiều áp dụng sau; cơ sở đào tạo có thể bổ sung chiều khác theo quy chế của mình:

| Chiều áp dụng | Tác dụng |
| --- | --- |
| Cơ sở đào tạo | Không dùng quy chế của đơn vị A cho đơn vị B |
| Đề án hoặc kế hoạch tuyển sinh | Xác định phạm vi tuyển và căn cứ phê duyệt |
| Năm hoặc khóa tuyển sinh | Phân biệt các khóa có điều kiện khác nhau |
| Đợt xét tuyển | Tách đợt chính, bổ sung và các lần xét khác nếu có |
| Chương trình/ngành, cơ sở học, hình thức đào tạo | Xác định đúng đối tượng và nhóm chỉ tiêu |
| Phương thức xét tuyển | Không nhầm thi đánh giá, học bạ hoặc phương thức kết hợp |
| Nhóm đối tượng | Áp dụng đúng điều kiện hoặc ưu tiên được phê duyệt |
| Mốc dùng để xác định hiệu lực | Có thể là ngày nộp, thời điểm khóa hồ sơ hoặc mốc khác được quy định rõ |

**Không mặc định dùng phiên bản mới nhất tại thời điểm bấm “Tính”.** Một đợt đã khóa hồ sơ có thể vẫn phải sử dụng bản đã được duyệt cho đợt đó.

Quy tắc tìm phiên bản phải cho đúng một kết quả. Không có bản phù hợp hoặc có hai bản cùng hiệu lực mà không có quan hệ thay thế rõ ràng đều là lỗi cần chặn. Hệ thống không được tự chọn bản có số phiên bản lớn hơn để che mâu thuẫn.

### 2.3. Phân biệt tiêu chí, chỉ tiêu và dữ liệu hồ sơ

Ba nhóm này cùng ảnh hưởng kết quả nhưng không phải một đối tượng:

- **Phiên bản tiêu chí:** quy định cách đánh giá và so sánh.
- **Phiên bản kế hoạch chỉ tiêu:** xác định số suất, nhóm chỉ tiêu và việc điều chuyển đã được phê duyệt.
- **Bản chụp hồ sơ:** cố định những điểm và minh chứng nào được dùng trong một lần xét.

Đổi chỉ tiêu từ 3 lên 4 có thể không làm đổi điểm, nhưng làm đổi người được phân bổ suất. Sửa điểm của một hồ sơ có thể không cần đổi công thức, nhưng cần bản chụp dữ liệu và lần tính mới. Đổi trọng số cần phiên bản tiêu chí mới, dù dữ liệu hồ sơ giữ nguyên.

## 3. Vòng đời phiên bản và nguyên tắc không sửa lịch sử

Một vòng đời có thể được thiết kế như sau:

```mermaid
flowchart TD
    A["Bản nháp tiêu chí"] --> B["Thẩm định phạm vi và quy tắc"]
    B --> C{"Được phê duyệt?"}
    C -->|Chưa đạt| A
    C -->|Đạt| D["Gán phiên bản cho đợt xét"]
    D --> E["Dùng trong lần tính và giữ bất biến"]
    E --> F{"Có thay đổi chính sách?"}
    F -->|Có| G["Tạo bản mới và quy tắc chuyển tiếp"]
    G --> B
    F -->|Không| H["Tiếp tục dùng đúng phạm vi đã duyệt"]
    E --> I["Giữ kết quả và căn cứ lịch sử"]
```

Tên trạng thái có thể khác giữa các hệ thống. Điều quan trọng là:

- Bản nháp chưa được phép tạo kết quả chính thức.
- Phiên bản đã dùng phải giữ nguyên nội dung để giải trình.
- Bản mới nêu rõ thay đổi, căn cứ duyệt, phạm vi và cách chuyển tiếp.
- “Bị thay thế” không làm mất các kết quả đã dùng bản cũ.
- Thu hồi một chính sách phải là sự kiện có thẩm quyền và phương án xử lý các kết quả liên quan, không phải xóa bản ghi.

Một gói phiên bản nên có mã, mã cơ sở đào tạo, phạm vi áp dụng, hiệu lực, người phê duyệt, văn bản tham chiếu và danh sách phiên bản phụ thuộc. Có thể bổ sung dấu kiểm tra nội dung để phát hiện thay đổi ngoài quy trình, nhưng dấu kiểm tra không thay thế quyết định phê duyệt.

### Thay đổi nào cần ghi nhận thành phiên bản mới?

| Thay đổi | Cách nhìn nghiệp vụ |
| --- | --- |
| Đổi trọng số bài kiểm tra và học bạ | Đổi tiêu chí tính điểm |
| Đổi bảng quy đổi chứng chỉ ngoại ngữ | Đổi thành phần được tham chiếu bởi bộ tiêu chí |
| Đổi cách làm tròn hoặc thời điểm làm tròn | Có thể đổi thứ tự và người nhận suất |
| Bổ sung tiêu chí phá hòa | Đổi quy tắc xếp thứ tự, không phải chỉnh giao diện |
| Sửa điểm một thí sinh sau đối soát | Đổi dữ liệu đầu vào; lưu bản sửa và căn cứ |
| Tăng chỉ tiêu đã được duyệt | Đổi phiên bản kế hoạch chỉ tiêu |
| Sửa lỗi lập trình làm sai công thức đã phê duyệt | Giữ bản chính sách, ghi phiên bản bộ tính mới và lần tính sửa lỗi |
| Sửa mô tả hiển thị không ảnh hưởng nghĩa | Vẫn lưu lịch sử chỉnh sửa; phân loại rõ không phải thay đổi quy tắc |

Không thể kết luận “chỉ sửa lỗi” từ kích thước thay đổi. Một dấu so sánh từ `>` sang `>=` có thể làm nhiều hồ sơ đổi trạng thái.

## 4. Chuẩn bị dữ liệu đủ để tính lại

### 4.1. Bản chụp dữ liệu của một lần xét

Một lần tính cần chốt ít nhất:

- Tập hồ sơ được xét, từng lần đăng ký nguyện vọng và phiên bản thông tin tương ứng.
- Điểm gốc, thang điểm, nguồn cấp điểm, trạng thái xác minh.
- Chứng chỉ, ngày hoặc mốc hiệu lực cần kiểm tra theo quy định, kết quả xác minh và bảng quy đổi.
- Nhóm ưu tiên, minh chứng được chấp nhận và mức ưu tiên được duyệt.
- Thời điểm khóa dữ liệu, các yêu cầu bổ sung và điều chỉnh đã được chấp nhận.
- Phiên bản tiêu chí, nhóm xét, kế hoạch chỉ tiêu và quy tắc nguyện vọng.
- Phiên bản bộ tính, mã lần chạy và người khởi tạo.

Bản chụp có thể là bản dữ liệu bất biến hoặc tập tham chiếu đến các bản ghi có phiên bản. Yêu cầu nghiệp vụ là sau này phải đọc đúng dữ liệu cũ, không vô tình đọc thông tin đã được sửa ở hồ sơ hiện tại.

Ví dụ, chỉ lưu `applicationId` rồi lấy điểm mới nhất từ hồ sơ khi người dùng mở màn hình kết quả sẽ khiến phép tính lịch sử thay đổi mà không có lần xét mới.

### 4.2. Chất lượng đầu vào và mã lý do

Phải tách các tình huống sau:

| Tình huống | Cách xử lý cần được chính sách quyết định |
| --- | --- |
| Điểm bằng 0, nguồn đã xác minh | Là giá trị điểm thật, không phải thiếu |
| Chưa có điểm | Chờ bổ sung hoặc không đủ điều kiện theo mốc chốt; không tự điền 0 |
| Điểm ngoài thang cho phép | Dữ liệu không hợp lệ; không đưa vào xếp thứ tự |
| Có điểm nhưng nguồn chưa xác minh | Chưa đủ căn cứ sử dụng |
| Có hai kết quả của cùng thành phần | Chọn kết quả theo quy tắc được duyệt, không tùy ý lấy điểm cao hơn |
| Thiếu minh chứng ưu tiên | Không tự cộng ưu tiên chỉ vì người nộp đã khai |
| Chứng chỉ không khớp bảng quy đổi | Không tự nội suy nếu chính sách không cho phép |

Mã lý do nên cụ thể như `MISSING_REQUIRED_EVIDENCE`, `UNVERIFIED_SCORE`, `BELOW_TEST_MINIMUM`. Mô tả cho người học và cán bộ có thể khác độ chi tiết, nhưng cùng liên kết đến căn cứ và dữ liệu đã xét.

Không phải lỗi nào cũng là “trượt”. Trước hạn bổ sung, hồ sơ có thể đang chờ xử lý. Tại lần xét cuối sau thời hạn chốt, cùng tình trạng thiếu dữ liệu có thể dẫn tới không đủ điều kiện nếu chính sách quy định như vậy.

## 5. Chuỗi xử lý từ hồ sơ đến đề xuất nhận suất

### Bước 1: Khóa phạm vi và chọn phiên bản

Xác định cơ sở đào tạo, khóa tuyển sinh, đợt, chương trình, phương thức và nhóm xét. Tìm đúng phiên bản đã được phê duyệt; chốt kế hoạch chỉ tiêu và dữ liệu đầu vào.

Nếu danh sách ứng viên vẫn thay đổi trong khi tính, cần cơ chế khóa hoặc phiên bản tập dữ liệu. Một lần chạy không được lấy nửa đầu danh sách trước cập nhật và nửa sau danh sách sau cập nhật.

### Bước 2: Kiểm tra khả năng sử dụng dữ liệu

Kiểm tra cấu trúc, thang điểm, nguồn và minh chứng. Hồ sơ thiếu dữ liệu được đưa vào nhánh riêng, không lẫn với hồ sơ đã có điểm hợp lệ.

### Bước 3: Kiểm tra điều kiện tối thiểu

Ví dụ, một bộ tiêu chí giả định yêu cầu điểm bài kiểm tra ít nhất 50 và điểm học bạ quy đổi ít nhất 60. Người có bài kiểm tra 49 không được dùng điểm ưu tiên để vượt qua điều kiện này, trừ khi chính bộ tiêu chí quy định ngoại lệ.

Điều kiện được kiểm tra trên điểm gốc hay điểm quy đổi phải được viết rõ. Không lấy tổng điểm sau làm tròn để thay thế một điều kiện trên thành phần đầu vào.

### Bước 4: Tính điểm và ghi vết phép tính

Ghi từng thành phần được dùng, trọng số, điểm cộng, giới hạn và thời điểm làm tròn. Sử dụng số thập phân hoặc biểu diễn có độ chính xác tương đương cho nghiệp vụ; không để sai số nhị phân quyết định người nhận suất.

Một công thức phải nói rõ:

- Đơn vị và miền giá trị của từng thành phần.
- Có làm tròn thành phần hay chỉ làm tròn tổng.
- Cộng ưu tiên trước hay sau giới hạn điểm.
- Dùng điểm trước hay sau làm tròn để so ngưỡng và xếp thứ tự.

### Bước 5: Lọc ngưỡng xét và tạo thứ tự trong đúng nhóm

Chỉ so sánh các hồ sơ thuộc cùng nhóm theo quy tắc được duyệt. Hai phương thức có thang điểm cùng là 100 chưa chắc được phép gộp thành một danh sách.

Nếu có phá hòa, phải xác định thứ tự ưu tiên từng tiêu chí. Không dùng thời gian nộp hồ sơ, số thứ tự cơ sở dữ liệu hoặc mã hồ sơ làm tiêu chí tuyển sinh khi chúng chưa được phê duyệt.

### Bước 6: Phân bổ chỉ tiêu và nguyện vọng

Với một nhóm, một nguyện vọng và không có ràng buộc liên nhóm, có thể lấy lần lượt theo thứ tự đến đủ chỉ tiêu.

Với nhiều nguyện vọng hoặc nhiều phương thức, bước này phức tạp hơn:

- Một người có thể có nhiều hồ sơ/nguyện vọng nhưng chỉ được giữ số suất theo quy định.
- Một suất bị từ chối hoặc chuyển đi chỉ được giải phóng tại mốc nghiệp vụ được phép.
- Danh sách chờ phải xác định phạm vi, thứ tự và hiệu lực.
- Việc chuyển chỉ tiêu giữa nhóm phải có căn cứ riêng.
- Cần biết việc phân bổ ở nhóm A có buộc tính lại nhóm B hay không.

Không thể dùng một thuật toán “mỗi ngành tự lấy người đầu danh sách” nếu chính sách yêu cầu mỗi người chỉ giữ một nguyện vọng. Cần mô hình phân bổ toàn đợt đúng với quy tắc được phê duyệt.

### Bước 7: Kiểm tra, duyệt và công bố

Kết quả tính là đầu ra đề xuất. Trước khi công bố, kiểm tra chỉ tiêu, trùng người, đồng điểm chưa giải quyết và tính thống nhất phiên bản. Chỉ các vai trò có thẩm quyền mới chuyển sang quyết định chính thức.

## 6. Sản phẩm mẫu: cùng hồ sơ, hai phiên bản

### 6.1. Bối cảnh giả định

Cơ sở đào tạo **GD-MINH-HOA** xét chương trình **CNTT**, khóa tuyển sinh **2027**, đợt **R1**, phương thức kết hợp, nhóm **G-CNTT**.

- Mỗi ứng viên trong ví dụ chỉ có một nguyện vọng.
- Kế hoạch chỉ tiêu **QT-R1-01** có 3 suất cho nhóm.
- Bản chụp **HS-R1-S01** được tạo sau hạn bổ sung minh chứng.
- K, H và E đều là điểm đã chuẩn hóa trên thang 0–100.
- K là điểm bài kiểm tra đầu vào; H là điểm học bạ đã quy đổi; E là điểm chứng chỉ ngoại ngữ theo bảng **QD-E-01**.
- P là điểm ưu tiên đã xác minh, trong khoảng 0–3.
- Cả ba thành phần K, H, E và minh chứng tương ứng đều bắt buộc.

Các quy tắc chung của hai phiên bản:

1. K phải từ 50 trở lên, H phải từ 60 trở lên.
2. Chỉ hồ sơ đủ dữ liệu và đạt điều kiện mới có điểm xét chính thức trong lần tính.
3. Tổng sau cộng P bị giới hạn tối đa 100.
4. Chỉ làm tròn một lần ở cuối, đến hai chữ số thập phân, theo HALF_UP: chữ số tiếp theo từ 5 trở lên thì tăng chữ số giữ lại.
5. Điểm đã làm tròn phải từ 80,00 trở lên mới được xếp thứ tự nhận suất.
6. So sánh lần lượt: điểm cuối giảm dần, K giảm dần, H giảm dần, E giảm dần.
7. Nếu vẫn bằng nhau tại ranh giới chỉ tiêu, dừng phân bổ phần suất tranh chấp để xử lý theo thẩm quyền. Ví dụ không cho phép tự tuyển vượt 3 suất.

Hai công thức:

| Phiên bản | Công thức trước giới hạn và làm tròn |
| --- | --- |
| XT-CNTT-1.0 | 0,60 × K + 0,30 × H + 0,10 × E + P |
| XT-CNTT-1.1 | 0,50 × K + 0,40 × H + 0,10 × E + P |

Giả sử 1.0 là bản được gán cho R1. Bản 1.1 đã được phê duyệt để **mô phỏng tác động**, chưa được phép thay thế 1.0 trong kết quả công bố của R1. Việc có bản 1.1 không tự tạo quyền áp dụng hồi tố.

### 6.2. Dữ liệu đầu vào đã chốt

| Hồ sơ | K | H | E | P | Tình trạng |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 90 | 80 | 80 | 0,00 | Đủ minh chứng, đã xác minh |
| B | 85 | 85 | 80 | 1,00 | Đủ minh chứng, đã xác minh |
| C | 80 | 90 | 80 | 2,00 | Đủ minh chứng, đã xác minh |
| D | 82 | 88 | 80 | 1,40 | Đủ minh chứng, đã xác minh |
| E | 49 | 100 | 100 | 3,00 | Đủ minh chứng, đã xác minh |
| F | 90 | 90 | Thiếu | 0,00 | Thiếu minh chứng E tại hạn chốt |

Hồ sơ E không đạt điều kiện K. Hồ sơ F không đủ dữ liệu bắt buộc tại hạn chốt. Cả hai không được tham gia xếp thứ tự; không được ghi F có E = 0 để tiếp tục tính.

### 6.3. Kết quả theo phiên bản 1.0

Ví dụ phép tính:

- A: 0,60 × 90 + 0,30 × 80 + 0,10 × 80 = **86,00**.
- B: 0,60 × 85 + 0,30 × 85 + 0,10 × 80 + 1,00 = **85,50**.
- C: 0,60 × 80 + 0,30 × 90 + 0,10 × 80 + 2,00 = **85,00**.
- D: 0,60 × 82 + 0,30 × 88 + 0,10 × 80 + 1,40 = **85,00**.

| Thứ tự phân bổ | Hồ sơ | Điểm cuối | Căn cứ thứ tự | Kết quả đề xuất |
| --- | --- | ---: | --- | --- |
| 1 | A | 86,00 | Điểm cuối cao nhất | Đề xuất trúng tuyển |
| 2 | B | 85,50 | Điểm cuối cao hơn C, D | Đề xuất trúng tuyển |
| 3 | D | 85,00 | Bằng điểm C nhưng K = 82 > 80 | Đề xuất trúng tuyển |
| 4 | C | 85,00 | Đứng sau D theo tiêu chí K | Danh sách chờ số 1 |
| Không xếp | E | Không có | K = 49 < 50 | Không đủ điều kiện |
| Không xếp | F | Không có | Thiếu E bắt buộc tại hạn chốt | Không đủ điều kiện |

C có học bạ cao hơn D nhưng không được dùng H để đảo thứ tự, vì chính sách so K trước H. Cũng không thể kết luận “từ 85,00 đều trúng tuyển”: tại mức điểm đó chỉ còn một suất và có hai hồ sơ.

### 6.4. Mô phỏng theo phiên bản 1.1

Giữ nguyên HS-R1-S01 và QT-R1-01, chỉ đổi phiên bản công thức:

| Thứ tự phân bổ | Hồ sơ | Phép tính | Điểm cuối | Kết quả mô phỏng |
| --- | --- | --- | ---: | --- |
| 1 | C | 40 + 36 + 8 + 2 | 86,00 | Đề xuất trúng tuyển |
| 2 | D | 41 + 35,20 + 8 + 1,40 | 85,60 | Đề xuất trúng tuyển |
| 3 | B | 42,50 + 34 + 8 + 1 | 85,50 | Đề xuất trúng tuyển |
| 4 | A | 45 + 32 + 8 | 85,00 | Danh sách chờ số 1 |

E và F vẫn không đủ điều kiện vì điều kiện đầu vào không đổi.

Bản 1.1 làm C nhận suất thay A. Báo cáo tác động phải chỉ ra sự thay đổi này và nguyên nhân, không chỉ báo “đã tính xong 6 hồ sơ”.

**Không được lấy điểm 86,00 của A theo 1.0 để so với điểm 86,00 của C theo 1.1.** Đó là hai lần đánh giá khác nhau. Muốn công bố theo 1.1 phải có quyết định cho phép áp dụng cho R1, xác định tập hồ sơ phải tính lại và quy trình xử lý kết quả trước đó.

### 6.5. Bộ đầu ra và điều kiện nghiệm thu đầu-cuối

Với dữ kiện 6.1–6.2, lần tính đề xuất **RUN-R1-001** dùng 1.0 kết thúc bằng danh sách ở 6.3, không phải danh sách mô phỏng ở 6.4. Bộ bàn giao gồm đủ: danh sách sáu hồ sơ và mã lý do; bốn vết tính cho A, B, C, D; thứ tự A → B → D → C; ba đề xuất nhận suất; một người chờ; gói phiên bản HS-R1-S01, XT-CNTT-1.0, QD-E-01, QT-R1-01, ENGINE-01. Mẫu bản ghi D ở mục 7 là một phần của bộ đầu ra này.

| Mã | Given — bối cảnh | When — thao tác | Then — đầu ra bắt buộc |
| --- | --- | --- | --- |
| AC-01 | R1 đã gán 1.0; có 1.1 chỉ dùng mô phỏng | Khởi tạo lần tính đề xuất | Dùng 1.0 và lưu toàn bộ gói phiên bản; không tự đổi sang 1.1 |
| AC-02 | E có K = 49; F thiếu E bắt buộc tại hạn chốt | Kiểm tra đầu vào và điều kiện | E, F không được xếp; lưu hai lý do khác nhau, không gán điểm 0 cho F |
| AC-03 | C, D cùng 85,00; D có K cao hơn | Phân bổ theo QT-R1-01 có 3 suất | A, B, D nhận đề xuất; C chờ số 1; tổng đề xuất không vượt 3 |
| AC-04 | Có đủ kết quả nhưng chưa được duyệt | Hoàn tất RUN-R1-001 | Lưu trạng thái NOT_APPROVED; không phát thông báo trúng tuyển chính thức |
| AC-05 | Người có thẩm quyền kiểm tra đủ phiên bản, chỉ tiêu và không có xung đột | Phê duyệt theo quy trình của GD-MINH-HOA | Ghi quyết định, người duyệt, thời điểm, kết quả có hiệu lực; chỉ sau đó mới cho phép công bố |
| AC-06 | C và D bằng cả điểm cuối, K, H, E trong một ca biên độc lập | Xử lý suất cuối | Chặn suất tranh chấp và chuyển xử lý có thẩm quyền; không phá hòa bằng mã hồ sơ |

AC-05 là điều kiện để đi tiếp, không khẳng định ví dụ đã được phê duyệt. Sau công bố, nghiệp vụ xác nhận nhập học nhận đúng kết quả có hiệu lực và ngữ cảnh chương trình theo khóa; nó không tự tạo lần đăng ký học phần.

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Cố định gói đầu vào thay vì đọc dữ liệu sống:** giúp người rà soát tái hiện đúng điểm và căn cứ của RUN-R1-001, dù hồ sơ hiện tại đã được sửa.
2. **Tách điều kiện, điểm, phân bổ và phê duyệt:** F thiếu dữ liệu không bị hiểu thành điểm thấp; C đạt 85,00 không bị hiểu thành đã có suất; đề xuất của D không bị hiểu thành quyết định công bố.
3. **Tách mô phỏng 1.1 khỏi kết quả 1.0:** báo cáo được người được thêm là C và người bị thay là A, nhưng không tự đổi quyền nhập học hay gửi thông báo. Mọi thay thế cần căn cứ chuyển tiếp và lần tính riêng.

Nhánh AC-06 kiểm chứng rằng bộ đầu ra phải biểu diễn được kết quả “chưa phân bổ được”, thay vì ép mọi hồ sơ thành trúng hoặc trượt. Các ca biên này độc lập với dữ liệu gốc; không sửa C, D trong HS-R1-S01 để tạo ngoại lệ.

## 7. Thiết kế bản ghi kết quả có thể giải trình

Một bản ghi cho D ở lần tính theo 1.0 có thể mang cấu trúc nghiệp vụ sau:

```yaml
institutionId: GD-MINH-HOA
admissionCycle: KHOA-2027
roundId: R1
rankingGroupId: G-CNTT
applicationId: D
applicationSnapshotId: HS-R1-S01
criteriaVersionId: XT-CNTT-1.0
conversionVersionId: QD-E-01
quotaPlanVersionId: QT-R1-01
calculationRunId: RUN-R1-001
calculationEngineVersion: ENGINE-01
runPurpose: PROPOSED_OFFICIAL
eligibility: ELIGIBLE
scoreTrace:
  K: "82"
  H: "88"
  E: "80"
  priority: "1.40"
  testContribution: "49.20"
  transcriptContribution: "26.40"
  languageContribution: "8.00"
  rawTotal: "85.00"
  cappedTotal: "85.00"
  finalScore: "85.00"
  rounding: HALF_UP_2_DECIMALS_AT_END
allocationOrder: 3
comparisonReason: SAME_FINAL_SCORE_HIGHER_K_THAN_C
allocationOutcome: PROPOSED_ADMITTED
approvalState: NOT_APPROVED
```

Các mã và cấu trúc trên chỉ minh họa, không phải lược đồ bắt buộc. Trong hệ thống thực, thông tin chung của lần chạy có thể nằm ở bản ghi cha thay vì lặp trên từng hồ sơ.

Cần bổ sung ở cấp lần chạy:

- Người tạo, thời điểm tạo, trạng thái hoàn thành hoặc lỗi.
- Dấu kiểm tra tập đầu vào và gói quy tắc để phát hiện sửa đổi.
- Tổng hồ sơ đầu vào, số đủ điều kiện, số dưới ngưỡng, số chờ và số được đề xuất.
- Liên kết quyết định phê duyệt hoặc lý do hủy lần chạy.
- Quan hệ `supersedesRunId` nếu lần chạy mới thay kết quả có hiệu lực trước đó.

Không cập nhật trực tiếp `RUN-R1-001.finalScore` khi phát hiện điểm sai. Giữ bản cũ, tạo bản chụp và lần chạy mới, rồi xác định kết quả nào đang có hiệu lực.

Màn hình dành cho người nộp chỉ cần hiển thị thông tin được phép, như điểm thành phần của họ, công thức, phiên bản, trạng thái và hướng dẫn khiếu nại. Dữ liệu của người khác dùng để đối chiếu nội bộ không nên tự động trở thành dữ liệu công khai.

## 8. Tính lại: phải biết điều gì đã đổi

### 8.1. Phân biệt bốn loại yêu cầu

| Yêu cầu | Đầu vào thay đổi | Có được thay kết quả hiện hành ngay không? |
| --- | --- | --- |
| Chạy lại để kiểm tra kỹ thuật | Không đổi dữ liệu, tiêu chí, chỉ tiêu, bộ tính | Không tạo quyết định tuyển sinh mới; kiểm tra tính tái lập |
| Mô phỏng chính sách | Đổi tiêu chí hoặc chỉ tiêu trong môi trường mô phỏng | Không; không gửi thông báo như kết quả chính thức |
| Điều chỉnh dữ liệu được chấp nhận | Có điểm hoặc minh chứng sửa đổi | Phải theo quy trình điều chỉnh của cơ sở đào tạo |
| Áp dụng chính sách sửa đổi | Đổi gói tiêu chí có phê duyệt và quy tắc chuyển tiếp | Chỉ sau kiểm tra phạm vi, tác động và phê duyệt kết quả mới |

Cùng bản chụp, gói tiêu chí, chỉ tiêu, quy tắc phân bổ và bộ tính phải cho cùng đầu ra. Nếu không, có thể đang đọc dữ liệu sống, phụ thuộc thứ tự nhập hoặc dùng quy tắc so sánh không xác định.

### 8.2. Sửa một hồ sơ có thể ảnh hưởng cả nhóm

Giả sử điểm của C được điều chỉnh sau khi khiếu nại được chấp nhận. Có thể tính lại điểm riêng của C để xem chênh lệch, nhưng **không thể kết luận người giữ suất chỉ từ hồ sơ C**.

Cần tính lại nhóm so sánh G-CNTT trên tập dữ liệu tương ứng. Nếu đợt có nhiều nguyện vọng hoặc chỉ tiêu liên thông, phạm vi tác động có thể lan sang nhóm khác.

Báo cáo chênh lệch nên gồm:

- Hồ sơ nào đổi điều kiện, điểm, thứ tự hoặc quyền nhận suất.
- Người được thêm vào và người bị thay thế trong đề xuất.
- Các thông báo, quyết định hoặc trạng thái xác nhận đã tồn tại.
- Việc có cần tạm dừng công bố hoặc xử lý nhập học không, theo thẩm quyền.
- Phiên bản nào đang có hiệu lực sau khi điều chỉnh được duyệt.

Không mặc định thu hồi quyết định đã công bố chỉ vì một lần mô phỏng cho kết quả khác.

### 8.3. Hai người tranh suất cuối

Giả sử hai tác vụ cùng duyệt các kết quả có liên quan đến một suất cuối. Cả hai đều đọc “còn 1 suất” không có nghĩa cả hai đều được cấp suất.

Ràng buộc nghiệp vụ cần bảo vệ:

- Không có hai kết quả chính thức hiện hành cùng chiếm một suất nếu chính sách chỉ cho một.
- Không vượt chỉ tiêu của đúng phiên bản kế hoạch.
- Nếu kết quả đã được chốt bởi tác vụ khác, tác vụ sau phải bị từ chối hoặc đánh giá lại trên trạng thái mới.
- Thao tác thử lại sau lỗi không tạo thêm một quyết định hoặc thông báo trùng.

Cơ chế khóa hoặc kiểm tra phiên bản khi lưu là giải pháp kỹ thuật. Điều BA cần xác định là đâu là thời điểm giữ suất, khi nào giải phóng, hành động nào được thử lại và ai xử lý xung đột.

## 9. Các ngoại lệ cần có quyết định rõ

### Đồng điểm toàn bộ ở ranh giới

Nếu D và C bằng cả điểm cuối, K, H, E, bộ tiêu chí minh họa chưa chọn được một người cho suất cuối. Phải ghi nhận xung đột và dừng quyết định suất đó. Không dùng mã hồ sơ hoặc thao tác thủ công không có căn cứ để phá hòa.

Nếu cơ sở đào tạo cho phép nhận toàn bộ người đồng điểm hoặc dùng tiêu chí bổ sung, quy định đó phải nằm trong chính sách và kế hoạch chỉ tiêu được phê duyệt. Không suy ra quyền tuyển vượt từ việc hệ thống có thể tăng số suất.

### Danh sách chờ

Theo 1.0, C là người chờ đầu tiên. Điều này chỉ có nghĩa trong phạm vi G-CNTT, RUN-R1-001 và chính sách danh sách chờ tương ứng.

Nếu D không xác nhận, cần xác định khi nào suất được trả về, C còn đủ điều kiện không, danh sách chờ còn hiệu lực không và đã có điều chỉnh kết quả nào chưa. Không tái tính điểm bằng phiên bản mới nhất rồi gọi đó là tiếp tục danh sách chờ cũ.

### Khiếu nại và phúc khảo

Cần phân biệt:

- Khiếu nại việc áp dụng sai tiêu chí, quy đổi hoặc ưu tiên.
- Yêu cầu sửa dữ liệu hồ sơ, chẳng hạn điểm nhập sai.
- Phúc khảo bài kiểm tra đầu vào, do quy trình đánh giá đầu vào quản lý.

Mỗi loại có cơ quan quyết định, chứng cứ và đầu ra khác nhau. Yêu cầu đang tiếp nhận chưa phải điểm chính thức đã sửa. Kết quả phúc khảo được chấp nhận là một nguồn dữ liệu mới có phiên bản, không phải lý do sửa mất dấu điểm cũ.

### Xét nhiều phương thức

Một người đạt ở hai phương thức không mặc nhiên được giữ hai suất. Cần quy định cách nhận diện cùng người, chọn phương thức hoặc nguyện vọng, và trả suất về đúng nhóm.

Nếu dùng một thang quy đổi chung để so phương thức, phải lưu đúng phiên bản bảng quy đổi và phạm vi được phép dùng. Không coi cùng tên “điểm xét tuyển” là bằng chứng hai số có thể so trực tiếp.

### Chỉ tiêu thay đổi sau khi tính

Tăng số suất có thể chỉ làm thay đổi phân bổ, không đổi điểm. Tuy nhiên, phải lưu kế hoạch chỉ tiêu mới và lần phân bổ mới. Danh sách chờ được chuyển lên phải được duyệt theo quy trình, không sửa cờ trúng tuyển hàng loạt ngoài lịch sử.

## 10. Liên kết với nhập học và chương trình của từng khóa

Đầu ra tuyển sinh phải chuyển được ngữ cảnh **cơ sở đào tạo → chương trình → khóa → phiên bản chương trình áp dụng** sang quy trình nhập học. Không chọn chương trình học mới nhất chỉ vì ứng viên nhập học muộn.

Phiên bản tiêu chí tuyển sinh và phiên bản chương trình đào tạo là hai chính sách khác nhau:

- Tiêu chí tuyển sinh xác định cách đánh giá hồ sơ để được tuyển.
- Chương trình áp dụng cho khóa xác định cấu trúc học tập và các yêu cầu học vụ sau đó.
- Công nhận tín chỉ là quyết định riêng trên kết quả học trước đó, theo chính sách và chương trình đích; điểm tuyển sinh không tự chuyển thành tín chỉ.

Những khái niệm dễ nhầm ở điểm bàn giao:

| Khái niệm | Phân biệt trong nghiệp vụ |
| --- | --- |
| Chương trình theo khóa | Bộ yêu cầu đào tạo áp dụng cho khóa, không phải bộ tiêu chí xét tuyển |
| Học phần | Đơn vị kiến thức trong chương trình, có thể có điều kiện tiên quyết |
| Lớp học phần | Một lần mở học phần với lịch, giảng viên và sức chứa cụ thể |
| Kỳ học | Khoảng tổ chức hoạt động đào tạo; không đồng nhất với đợt xét tuyển |
| Lần đăng ký học phần | Một lần người học đăng ký; không phải nguyện vọng dự tuyển |
| Lần thi học phần | Một lần đánh giá gắn với việc học học phần; không tự đồng nhất với bài kiểm tra đầu vào K |

Ví dụ, người đã trúng tuyển và nhập học vẫn phải được kiểm tra điều kiện tiên quyết theo chương trình của khóa khi đăng ký học phần; trùng lịch được kiểm tra trên lớp học phần và kỳ học cụ thể. Tranh suất cuối và danh sách chờ ở lớp học phần là quy trình khác với tranh chỉ tiêu tuyển sinh. Học lại và phúc khảo kết quả học phần cũng không được suy từ lịch sử xét tuyển.

Nếu cơ sở đào tạo thực sự dùng một điều kiện học thuật làm điều kiện đầu vào, phải có quy định tuyển sinh tương ứng. Không tự đưa kiểm tra tiên quyết của học phần vào công thức xét tuyển.

## 11. Bộ kiểm chứng nghiệp vụ cho lần tính

| Ca kiểm chứng | Dữ kiện hoặc thao tác | Kết quả mong đợi trong chính sách minh họa |
| --- | --- | --- |
| Chọn phiên bản | R1 đã gán 1.0, có bản 1.1 dùng mô phỏng | Lần chính thức vẫn dùng 1.0 |
| Ngưỡng thành phần | K = 50, H = 60, có đủ minh chứng | Đạt hai điều kiện tối thiểu; chưa khẳng định tổng điểm đạt 80 |
| Dưới ngưỡng | K = 49, P = 3 | Không đủ điều kiện; ưu tiên không bù điều kiện K |
| Thiếu dữ liệu | Không có E tại hạn chốt | Không tự thay E bằng 0; không tham gia xếp thứ tự |
| Ngưỡng tổng | Điểm cuối đúng 80,00 | Được vào nhóm so sánh; chưa chắc có suất |
| Làm tròn nửa đơn vị | Tổng sau giới hạn là 80,005 | Điểm cuối 80,01 theo HALF_UP |
| Không làm tròn sớm | K = 80,01; H = 80,01; E = 80,05; P = 0 | Tổng 80,014, điểm cuối 80,01; không phải 80,02 |
| Đồng điểm có phá hòa | C và D theo 1.0 | D đứng trước C vì K cao hơn |
| Đồng điểm chưa phân giải | Bằng cả điểm cuối, K, H, E tại suất cuối | Chặn quyết định phần suất tranh chấp |
| Tái lập | Chạy lại cùng toàn bộ phiên bản và dữ liệu | Điểm, lý do và phân bổ không đổi |
| Mô phỏng | Chạy 1.1 trên HS-R1-S01 | Không ghi đè RUN-R1-001 hoặc phát thông báo chính thức |
| Trùng người | Một người xuất hiện ở nhiều phương thức | Áp dụng ràng buộc giữ suất của toàn đợt, không cấp trùng ngoài quy định |
| Cạnh tranh khi duyệt | Hai tác vụ sử dụng cùng một suất còn lại | Chỉ quyết định hợp lệ được chốt, không vượt chỉ tiêu |
| Thử lại thao tác | Gửi lại yêu cầu duyệt đã thành công | Không sinh quyết định và thông báo trùng |
| Điều chỉnh sau công bố | Có điểm sửa đã được chấp nhận | Có lần tính mới, báo cáo tác động và quyết định hiệu lực |

Đối chiếu tổng số cũng cần tách lớp. Trong ví dụ 1.0: 6 hồ sơ đầu vào = 4 đủ điều kiện + 2 không đủ điều kiện; trong 4 hồ sơ được xếp có 3 đề xuất trúng tuyển + 1 chờ. Không cộng “đủ điều kiện” và “đề xuất trúng tuyển” như hai nhóm độc lập vì nhóm sau nằm trong nhóm trước.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| R1 đang gán 1.0 nhưng nút tính tự lấy 1.1 | Tra theo số phiên bản lớn nhất thay vì phạm vi hiệu lực; A mất đề xuất nhận suất trái quy trình | Sai: `latestCriteria`. Đúng: tra theo cơ sở, khóa, đợt, nhóm và quyết định áp dụng; chặn khi không có hoặc có nhiều bản phù hợp |
| Ghi F có E = 0 rồi tính tiếp | Trộn dữ liệu thiếu với điểm 0 có thật; hồ sơ có thể bị xếp sai và mất lý do xử lý | Giữ E ở trạng thái thiếu, ghi mã lý do và mốc chốt; chỉ dùng bản chụp mới khi bổ sung được chấp nhận |
| Kết luận mọi hồ sơ từ 85,00 đều trúng tuyển | Dùng điểm như quyết định phân bổ, bỏ qua chỉ tiêu và phá hòa; C, D cùng bị cấp suất cuối | Tách lọc ngưỡng và cấp suất; so điểm cuối rồi K, H, E; theo 1.0 chỉ D giữ đề xuất suất thứ ba |
| Làm tròn từng thành phần trước khi cộng | Thay đổi trình tự phép tính đã duyệt; trường hợp 80,014 có thể bị tính thành 80,02 | Dùng số thập phân đủ chính xác, cộng rồi giới hạn và HALF_UP một lần ở cuối; kiểm thử đầu ra đúng 80,01 |
| Chỉnh trọng số ngay trong XT-CNTT-1.0 đã dùng | Xem sửa chính sách như sửa dữ liệu; kết quả lịch sử không thể tái lập | Khóa nội dung bản đã dùng, tạo phiên bản mới có phạm vi và căn cứ duyệt; mô phỏng và báo cáo tác động trước khi thay thế |
| Chỉ tính lại điểm C sau khi K được sửa và tự gắn cờ trúng tuyển | Bỏ qua thứ tự tương đối và tác động đến D; tổng số suất hoặc quyền lợi có thể sai | Tạo bản chụp mới, tính lại toàn nhóm liên quan, nêu rõ C vào và D chuyển chờ, duyệt quyết định hiệu lực trước khi công bố |
| Hai cán bộ cùng thấy còn một suất rồi đều duyệt | Không bảo vệ thời điểm chốt suất; vượt QT-R1-01 và gửi hai thông báo không hợp lệ | Kiểm tra lại chỉ tiêu và phiên bản trạng thái tại lúc chốt; tác vụ thua xung đột phải đánh giá lại, thử lại không sinh quyết định trùng |

## Bài thực hành

Giữ nguyên chính sách 1.0, HS-R1-S01 và chỉ tiêu 3 suất, trừ thay đổi được nêu riêng ở từng câu. **Các câu độc lập, không cộng dồn thay đổi.**

1. **Cơ bản — giải thích suất cuối:** C cho rằng H của mình cao hơn D nên phải nhận suất cuối. Lập bảng so sánh điểm cuối, K, H, E của C và D theo đúng thứ tự tiêu chí, rồi viết hai câu giải thích căn cứ D đứng trước và trạng thái của C.
2. **Thay đổi chỉ tiêu:** Kế hoạch chỉ tiêu mới QT-R1-02 được duyệt từ 3 lên 4, tiêu chí và dữ liệu không đổi. Xuất bảng điểm, thứ tự và đề xuất nhận suất của bốn hồ sơ được xếp; liệt kê ít nhất bốn dấu vết cần lưu và chỉ ra điểm của C có đổi không.
3. **Điều chỉnh điểm:** Có quyết định chấp nhận sửa K của C từ 80 lên 84, các giá trị khác giữ nguyên. Tính điểm mới, thứ tự của nhóm và người bị thay thế trong đề xuất. Đầu ra gồm phép tính, danh sách nhận suất/chờ và phạm vi phải tính lại; không giả định quyết định công bố cũ đã bị thu hồi.
4. **Ngoại lệ bổ sung muộn:** F nộp thêm E = 90 sau thời điểm chốt. Chưa có quyết định chấp nhận bổ sung; không có dữ kiện về quyền bổ sung muộn. Lập bảng quyết định hai nhánh “chưa được chấp nhận” và “được chấp nhận theo chính sách”, gồm quyền tính lại, bản chụp dùng, phạm vi so sánh và quyền thay kết quả. Ở nhánh được phép, tính điểm F và đề xuất mới để minh họa tác động, chưa coi là quyết định chính thức.
5. **Thiết kế kiểm soát thay chính sách:** Một cán bộ đề nghị đổi trọng số ngay trong bản 1.0 đã dùng để kết quả giống mô phỏng 1.1. Viết ba điều kiện nghiệm thu Given–When–Then để chặn sửa lịch sử, tách mô phỏng và kiểm soát thay kết quả. Kèm một đoạn giải thích vì sao đây không phải cập nhật dữ liệu thông thường.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Bảng so sánh theo thứ tự là: điểm cuối C = D = 85,00; K: C = 80, D = 82; H: C = 90, D = 88; E: C = D = 80. D đứng trước ngay ở K nên không dùng H để đảo thứ tự. Theo 1.0, C ở danh sách chờ số 1, còn D có đề xuất nhận suất thứ ba. Cần chỉ ra căn cứ 1.0 và điểm của chính C; dữ liệu của D chỉ trình bày trong phạm vi được phép công khai.
2. Bảng kết quả: A — 86,00 — thứ 1 — nhận đề xuất; B — 85,50 — thứ 2 — nhận đề xuất; D — 85,00 — thứ 3 — nhận đề xuất; C — 85,00 — thứ 4 — nhận đề xuất. Điểm C không đổi vì chỉ thay chỉ tiêu. Lưu QT-R1-02 và căn cứ duyệt, HS-R1-S01, XT-CNTT-1.0 và QD-E-01, mã lần phân bổ mới, quan hệ với lần cũ và quyết định duyệt kết quả; không sửa cờ trúng tuyển ngoài lịch sử.
3. C mới có 0,60 × 84 + 0,30 × 90 + 0,10 × 80 + 2 = **87,40**. Thứ tự mới là C, A, B, D; đề xuất nhận suất là C, A, B; D chuyển sang chờ. Cần bản chụp mới chứa K đã được chấp nhận và tính lại G-CNTT, vì thay điểm C tác động người giữ suất. Kết quả đang công bố, nếu có, chỉ thay đổi qua quy trình điều chỉnh được duyệt.
4. Bảng quyết định: **chưa chấp nhận** — giữ HS-R1-S01 và F không đủ dữ liệu, không thay kết quả; **được chấp nhận theo chính sách** — tạo bản chụp mới tham chiếu quyết định, tính lại G-CNTT với đủ các hồ sơ liên quan, kiểm tra tác động và chờ duyệt. Ở nhánh sau, F có 0,60 × 90 + 0,30 × 90 + 0,10 × 90 = **90,00**; thứ tự là F, A, B, D, C. Đề xuất nhận suất là F, A, B; D chờ số 1 và C chờ số 2. E vẫn bị loại do K. Phải xác định quy định bổ sung muộn, thẩm quyền, hiệu lực và cách xử lý kết quả đã công bố; việc F tự nộp thêm chưa tạo quyền thay người giữ suất.
5. Ba điều kiện có thể viết: (a) **Given** 1.0 đã dùng, **When** sửa trọng số trực tiếp, **Then** từ chối sửa và hướng dẫn tạo bản mới; (b) **Given** 1.1 chỉ được mô phỏng, **When** chạy trên HS-R1-S01, **Then** lưu lần mô phỏng riêng, giữ RUN-R1-001 và không gửi thông báo chính thức; (c) **Given** có bản mới được phép áp dụng cho R1 kèm chuyển tiếp, **When** yêu cầu thay kết quả, **Then** bắt buộc lần tính mới, báo cáo tác động và quyết định duyệt trước hiệu lực. Trọng số là nội dung chính sách; sửa ngay bản cũ làm mất căn cứ, phá tái lập và bỏ qua chuyển tiếp, không phải sửa điểm của một hồ sơ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng có thang 100 vẫn chưa đủ căn cứ để xếp chung hai phương thức tuyển sinh?
2. Khi tìm thấy hai phiên bản cùng khớp phạm vi và hiệu lực, hệ thống có nên lấy bản có số lớn hơn không?
3. Phiên bản bộ tính khác phiên bản tiêu chí ở điểm nào nếu phát hiện lỗi lập trình làm sai công thức đã được duyệt?
4. Vì sao một dấu kiểm tra dữ liệu không thay thế được quyết định phê duyệt kết quả?
5. Nếu phát lại yêu cầu duyệt sau khi mất kết nối, cần giữ bất biến nghiệp vụ nào?
6. Vì sao điểm xét tuyển không tự trở thành tín chỉ trong chương trình của khóa nhập học?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thang số giống nhau chưa chứng minh cùng cách quy đổi, nhóm so sánh và chỉ tiêu. Chỉ gộp khi chính sách cho phép, có bảng quy đổi và phạm vi được duyệt; nếu không sẽ so các số không tương đương.
2. Không. Cần chặn lần tính và làm rõ quan hệ thay thế hoặc phạm vi hiệu lực, vì số phiên bản không quyết định quyền áp dụng cho một đợt.
3. Tiêu chí mô tả quy tắc đã phê duyệt; bộ tính thực thi quy tắc đó. Khi chỉ sửa lỗi triển khai, giữ căn cứ chính sách, lưu phiên bản bộ tính mới và lần tính sửa lỗi để giải thích vì sao đầu ra khác, không viết lại lịch sử.
4. Dấu kiểm tra giúp phát hiện thay đổi trong gói dữ liệu nhưng không chứng minh người có thẩm quyền đã kiểm tra chỉ tiêu, xung đột và cho phép công bố. Phải giữ cả bằng chứng toàn vẹn lẫn quyết định nghiệp vụ.
5. Một yêu cầu duyệt đã thành công không được tạo thêm quyết định, chiếm suất hay phát thông báo trùng. Phải nhận diện kết quả đã chốt, kiểm tra trạng thái hiện hành và trả lại kết quả tương ứng thay vì cấp suất lần nữa.
6. Điểm xét tuyển dùng cho quyền dự tuyển và phân bổ suất. Công nhận tín chỉ đánh giá kết quả học trước đó theo chính sách riêng và phiên bản chương trình đích của khóa; trúng tuyển không thay thế quyết định này.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần tính xác định được cơ sở đào tạo, khóa, đợt, phương thức và nhóm so sánh.
- [ ] Tra ra đúng một phiên bản tiêu chí được phép áp dụng; không có cơ chế tự chọn bản mới nhất khi xung đột.
- [ ] Bản chụp lưu đủ điểm, nguồn và minh chứng; phân biệt giá trị 0, dữ liệu thiếu và chưa xác minh.
- [ ] Vết tính ghi đủ quy đổi, trọng số, ưu tiên, giới hạn, thời điểm và cách làm tròn; ca 80,014 cho kết quả 80,01.
- [ ] Kiểm chứng riêng điều kiện thành phần và ngưỡng tổng; không dùng ưu tiên để bù K dưới ngưỡng trong chính sách 1.0.
- [ ] Bộ so sánh dùng đúng thứ tự điểm cuối, K, H, E; ca bằng toàn bộ tại suất cuối bị chặn theo quy tắc minh họa.
- [ ] Tổng đề xuất không vượt đúng phiên bản chỉ tiêu; các yêu cầu duyệt đồng thời không cùng chiếm một suất.
- [ ] Danh sách chờ có phạm vi, thứ tự và hiệu lực; việc trả suất không tự dùng chính sách mới nhất.
- [ ] Chạy mô phỏng không đổi kết quả hiện hành và không phát thông báo chính thức; chạy lại cùng gói đầu vào tái lập cùng kết quả.
- [ ] Điểm sửa sau khiếu nại/phúc khảo được chấp nhận tạo bản chụp và lần tính mới, kèm báo cáo người được thêm/bị thay và quyết định hiệu lực.
- [ ] Bản đề xuất, quyết định công bố và xác nhận nhập học được phân biệt; thử lại không sinh quyết định hoặc thông báo trùng.
- [ ] Bàn giao sang nhập học giữ đúng chương trình áp dụng theo khóa, không biến điểm tuyển sinh thành tín chỉ và không công khai dữ liệu ứng viên khác ngoài quyền được phép.

## Kết luận

Một kết quả xét tuyển đáng tin cậy là tổ hợp của **đúng cơ sở đào tạo, đúng phạm vi chính sách, đúng dữ liệu đã chốt, đúng phép tính và đúng quyết định phân bổ**. Phiên bản tiêu chí không chỉ phục vụ lưu trữ; nó quyết định ai đủ điều kiện, ai đứng trước và ai được đề xuất nhận suất.

Khi có thay đổi, hãy chỉ ra phần đã đổi và người bị tác động, giữ nguyên kết quả lịch sử, tạo lần tính mới và đi qua đúng thẩm quyền. Đó là nền tảng để giải trình kết quả tuyển sinh và bàn giao chính xác sang nhập học, chương trình theo khóa và các quy trình học vụ tiếp theo.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu cách công bố và quản lý căn cứ xét tuyển, không xác nhận công thức giả định XT-CNTT-1.0/1.1. Khi áp dụng thực tế, đối chiếu văn bản gốc, văn bản sửa đổi và đề án/quy chế của đúng cơ sở đào tạo tại kỳ tuyển sinh liên quan; không coi một văn bản đơn lẻ là toàn bộ quy định đang áp dụng.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2022/TT-BGDĐT, Quy chế tuyển sinh đại học, tuyển sinh cao đẳng ngành Giáo dục Mầm non.** Tra cứu quy định về phương thức, đề án, tiêu chí xét tuyển và trách nhiệm tổ chức tuyển sinh để xác định căn cứ cho từng gói chính sách. Tra theo số hiệu tại [Cổng Bộ GDĐT](https://moet.gov.vn).
2. **Bộ Giáo dục và Đào tạo — Thông tư 06/2025/TT-BGDĐT sửa đổi, bổ sung Quy chế ban hành kèm Thông tư 08/2022/TT-BGDĐT.** Đối chiếu nội dung sửa đổi và điều khoản áp dụng để phân biệt bản quy định gốc với quy định đã thay đổi, trước khi đặc tả phạm vi phiên bản cho từng đợt. Tra bản gốc theo số hiệu tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn).
3. **UCAS — UCAS Tariff.** Tra cứu cách biểu diễn điểm quy đổi từ các văn bằng và quan hệ với yêu cầu đầu vào của từng nhà cung cấp đào tạo; dùng làm đối chiếu quốc tế về giới hạn của một thang điểm, không áp thang UCAS vào xét tuyển Việt Nam. Tìm “UCAS Tariff” tại [UCAS](https://www.ucas.com).
