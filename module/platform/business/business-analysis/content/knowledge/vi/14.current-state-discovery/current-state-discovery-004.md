# Mô hình hóa SIPOC và sơ đồ quy trình tổng quan

Trước khi đi vào từng tác vụ, BA cần một bức tranh cho biết quy trình nhận gì, từ ai, tạo kết quả gì và ai dùng kết quả đó. SIPOC giúp thống nhất bức tranh này; sơ đồ quy trình tổng quan bổ sung thứ tự, nhánh và các điểm bàn giao ở mức phù hợp.

Trong module BUSINESS_ANALYSIS, hai mô hình hỗ trợ khảo sát hiện trạng và xác định phạm vi trước khi phân tích BPMN, quy tắc DMN, yêu cầu, nghiệm thu hoặc đối soát SQL. Chúng cần có ranh giới và nguồn rõ. Điền đủ năm cột SIPOC hoặc vẽ một đường từ đầu đến cuối chưa chứng minh quy trình thực tế vận hành đúng.

Sau bài học, bạn có thể:

- Xác định Supplier, Input, Process, Output và Customer theo ranh giới đã chọn.
- Phân biệt đầu vào, nguồn cung cấp, người thực hiện và bên nhận kết quả.
- Vẽ sơ đồ tổng quan có điểm bắt đầu, kết thúc và nhánh quan trọng.
- Giữ hiện trạng quan sát được khác với quy tắc phải theo hoặc quy trình mong muốn.
- Dùng mô hình để tìm khoảng thiếu dữ liệu, trách nhiệm và bước cần phân tích chi tiết.

## 1. SIPOC là gì?

SIPOC gồm năm nhóm thông tin:

| Chữ | Tên | Nghĩa trong mô hình |
|---|---|---|
| S | **Supplier — Bên cung cấp** | Vai trò, đơn vị hoặc nguồn cung cấp đầu vào qua ranh giới quy trình |
| I | **Input — Đầu vào** | Dữ liệu, hồ sơ, vật liệu, sự kiện hoặc nguồn lực cụ thể được sử dụng |
| P | **Process — Quy trình** | Các bước lớn biến đầu vào thành kết quả trong phạm vi |
| O | **Output — Đầu ra** | Kết quả, thông tin, trạng thái, hồ sơ hoặc dịch vụ được tạo ra |
| C | **Customer — Bên nhận/sử dụng kết quả** | Vai trò hoặc đơn vị nhận đầu ra để đạt mục tiêu hoặc làm bước tiếp |

“Customer” trong SIPOC có thể là bên nội bộ, không chỉ khách mua hàng. “Supplier” có thể là người gửi hồ sơ hoặc nguồn danh mục, không chỉ doanh nghiệp bán dịch vụ. Phải nêu đầu vào/đầu ra cụ thể để hiểu mối quan hệ.

Một bên có thể vừa cung cấp đầu vào vừa nhận kết quả ở cùng quy trình. Người đề nghị gửi dữ kiện và cũng nhận phản hồi thiếu hồ sơ là ví dụ bình thường, không phải lỗi mô hình.

### SIPOC không phải bảng phân công hoặc sơ đồ luồng

Năm cột mô tả quan hệ đầu vào–quy trình–đầu ra. Chúng không tự thể hiện đầy đủ ai làm bước nào, điều kiện rẽ nhánh hoặc thứ tự theo từng hồ sơ. Cần sơ đồ tổng quan và phân tích chi tiết khi câu hỏi yêu cầu.

Không mặc định mỗi hàng trong SIPOC là một bước tương ứng của một chuỗi. Nếu dùng hàng để liên kết nhóm đầu vào với đầu ra, phải ghi quy ước để người đọc không suy ra trình tự sai.

## 2. Chọn ranh giới trước khi điền năm cột

Cần xác định:

- Mục tiêu khảo sát và quyết định sử dụng kết quả.
- Đối tượng được theo dõi: hồ sơ, lần gửi hay lượt công việc.
- Sự kiện bắt đầu và các kết quả kết thúc.
- Vai trò, hệ thống và phần giao tiếp qua ranh giới.
- Mức mô hình: hiện trạng có bằng chứng, giả thuyết cần xác nhận hay trạng thái tương lai đề xuất.
- Nguồn, kỳ và thời điểm quan sát.

Ví dụ, từ **tiếp nhận một lần gửi phiếu** đến **phản hồi đầu vào hoặc giao cấp lần đầu** khác với từ lúc người đề nghị chuẩn bị đến khi tiền được thanh toán. Cùng tên phiếu không làm hai phạm vi trở thành một.

### Ranh giới quyết định vai trò Supplier/Customer

Nếu phạm vi chỉ là kiểm tra/giao duyệt, người đề nghị có thể là Supplier và người duyệt là Customer nhận công việc. Nếu phạm vi bao gồm bước quyết định duyệt, người duyệt còn là vai trò bên trong thực hiện hoạt động.

Một nguồn hoặc vai trò có thể có nhiều quan hệ, nhưng phải phân biệt chúng. Không suy ra ai là Customer chỉ từ chức danh hoặc ai là Supplier chỉ từ vị trí “đầu tiên” trên sơ đồ tổ chức.

### Đừng bắt đầu chỉ từ hồ sơ đã đủ điều kiện

Nếu mục tiêu là hiểu kiểm tra đầu vào, phải giữ cả số tiền sai và thiếu chứng từ. Chọn “phiếu hợp lệ” làm đầu vào duy nhất có thể loại nhánh quan trọng khỏi mô hình trước khi khảo sát.

Có thể phân tích riêng tập đủ điều kiện để tính một chỉ số, nhưng không lấy tập con đó thay toàn bộ ranh giới SIPOC.

## 3. Cách xây SIPOC có thể dùng để khảo sát

### Bước 1: mô tả Process và ranh giới

Viết tên quy trình bằng hành vi và đối tượng, như “tiếp nhận, kiểm tra và giao cấp duyệt phiếu đề nghị chi”. Nêu điểm đầu/cuối theo sự kiện và kết quả, tránh chỉ ghi “xử lý”.

Chia các bước lớn đủ để người đọc hình dung việc biến đổi đầu vào. Có thể bắt đầu khoảng năm bước rồi điều chỉnh theo nhu cầu; đây là gợi ý giữ tổng quan, không phải giới hạn bắt buộc.

### Bước 2: xác định Output và Customer

Hỏi kết quả cụ thể là gì, ai nhận để làm gì và thế nào là kết quả dùng được. Đầu ra có thể có nhiều nhánh: thông tin lỗi, phiếu cần bổ sung hoặc công việc đã giao.

Không ghi “hài lòng” thay cho đầu ra cụ thể nếu chưa biết ai nhận gì. Sự hài lòng có thể là kết quả cần khảo sát, chưa thay phiếu, phản hồi hay dữ liệu được tạo.

### Bước 3: xác định Input và Supplier

Với mỗi bước/kết quả, hỏi cần dữ liệu hoặc hồ sơ nào, nguồn nào cung cấp và điều kiện chất lượng nào áp dụng. Tách nguồn cung cấp khỏi chính dữ liệu.

“Phòng nhân sự” là bên có thể cung cấp; “danh mục người giữ vai trò có hiệu lực” là đầu vào. Sự tồn tại của nguồn phải được xác nhận, không tự thêm mọi phòng ban có thể nghĩ tới.

### Bước 4: ghi yêu cầu đầu vào/đầu ra quan trọng

SIPOC có thể bổ sung cột hoặc ghi chú về chất lượng, nguồn và câu hỏi. Không nhồi toàn bộ quy tắc chi tiết vào ô Process, nhưng phải giữ các điều kiện làm thay đổi kết quả hoặc dẫn tới nhánh riêng.

### Bước 5: đi qua trường hợp thực tế

Lấy hồ sơ bình thường, không hợp lệ, thiếu dữ liệu và còn chờ. Kiểm tra mô hình có phản ánh đúng bên cung cấp, đầu vào, hoạt động và kết quả đã quan sát không. Ghi khác biệt với quy tắc; đừng sửa nguồn để khớp mô hình đẹp.

### Bước 6: rà soát với vai trò phù hợp

Người trực tiếp giúp kiểm tra cách làm; chủ quy trình xác nhận ranh giới/thẩm quyền theo phân công; người hiểu dữ liệu xác nhận nguồn. Một người có thể giữ nhiều vai trò nhưng cần rõ họ xác nhận phần nào.

## 4. Tình huống phiếu đề nghị chi

### 4.1. Quy tắc giả lập bắt buộc

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đủ hồ sơ thuộc giám đốc. Phiếu 25 triệu thiếu hồ sơ phải trả lại, chưa chọn cấp. Không làm tròn ngầm số không nguyên để chuyển tiếp.

Bài chưa có danh mục chứng từ, người kiểm tra, nguồn người giữ vai trò, cách sửa/gửi lại hoặc ủy quyền. Các thành phần đó phải được xác nhận nếu ảnh hưởng phạm vi. Không tự coi có tệp là đủ hoặc nguồn vai trò luôn đầy đủ.

### 4.2. Ranh giới dùng trong ví dụ

Chọn phạm vi từ **tiếp nhận một lần gửi phiếu** đến **phản hồi đầu vào chưa hợp lệ, trả lại để bổ sung hoặc giao cấp lần đầu**. Đây là phạm vi tổng quan của ví dụ, không tự bao gồm quyết định duyệt/thanh toán.

Nếu cùng hồ sơ gửi lại sau bổ sung, đó là lần tương tác tiếp theo cần mã liên hệ. Có thể giữ vòng này trong mô hình hành trình chi tiết sau đó; SIPOC không tự quy định toàn bộ vòng đời gửi lại.

Người duyệt bắt đầu xử lý được liên hệ làm dữ liệu phép đo, dù hành vi quyết định duyệt chưa nằm trong phạm vi khảo sát chức năng chính. Nguồn và trách nhiệm cung cấp mốc phải được làm rõ.

## 5. SIPOC mẫu theo ranh giới phiếu chi

Bảng dưới là **khung dự thảo theo dữ kiện nghiệp vụ**, chưa khẳng định một tổ chức thật đang vận hành đúng như vậy. Khi xây hiện trạng, từng thành phần cần nguồn quan sát/xác nhận.

| Thành phần | Nội dung dự thảo | Câu hỏi phải làm rõ |
|---|---|---|
| Supplier | Người đề nghị; vai trò/nguồn cung cấp danh mục chứng từ; nguồn người giữ vai trò nếu giao người cụ thể; nguồn quy tắc có thẩm quyền | Các nguồn có tồn tại, ai sở hữu và phạm vi hiệu lực ra sao? |
| Input | Dữ kiện phiếu, số tiền, chứng từ; tiêu chí đủ hồ sơ; quy tắc ngưỡng; danh mục người nhận khi cần | Kiểu/đơn vị, mã hồ sơ, nguồn và cách biểu diễn chưa biết/thiếu là gì? |
| Process | 1. Tiếp nhận. 2. Kiểm tra số tiền. 3. Kiểm tra chứng từ khi tiền hợp lệ. 4. Xác định/giao cấp khi đủ điều kiện. 5. Ghi và cung cấp kết quả phù hợp | Ai thực hiện, nhánh nào kết thúc sớm, bằng chứng giao là gì? |
| Output | Kết quả tiền không hợp lệ; phiếu trả lại bổ sung; phiếu đã giao theo cấp thực tế; thông tin/sự kiện phục vụ theo dõi | Nội dung phản hồi, mã liên hệ và dữ liệu kết quả có đủ không; giao có đúng quy tắc không? |
| Customer | Người đề nghị dùng phản hồi để làm tiếp; cấp/người nhận dùng phiếu để bắt đầu xử lý; vai trò theo dõi/đối soát dùng dữ liệu nếu thuộc giao tiếp | Ai nhận kết quả nào và phạm vi được dùng là gì? |

Không gọi đầu ra hiện trạng là “phiếu luôn giao đúng” khi chưa kiểm tra. Có thể ghi điều kiện đầu ra cần đạt là giao đúng cấp, sau đó đối chiếu thực tế. Cách này giữ khác biệt giữa kết quả quan sát và chất lượng mong muốn.

### Liên kết đầu ra với bên sử dụng

| Đầu ra | Bên nhận | Việc tiếp theo cần hỗ trợ |
|---|---|---|
| Kết quả tiền chưa hợp lệ | Người đề nghị | Hiểu dữ kiện chưa đạt; cách sửa/gửi lại cần xác nhận |
| Phiếu cần bổ sung | Người đề nghị | Biết phần cần bổ sung theo danh mục được xác nhận |
| Phiếu giao lần đầu | Vai trò/người nhận theo nguồn | Bắt đầu xử lý công việc thuộc thẩm quyền |
| Sự kiện và dữ kiện theo dõi | Chủ quy trình/người đối soát theo phân công | Tính lại chỉ số, tìm sai lệch và nêu phần chưa có dữ liệu |

Nhóm báo cáo không tự cần toàn bộ chứng từ gốc chỉ vì nhận dữ liệu theo dõi. Phải làm rõ mục đích và trường cần dùng; không mở rộng phạm vi dữ liệu hoặc quyền theo suy đoán.

## 6. Vẽ sơ đồ quy trình tổng quan

Một sơ đồ tổng quan cần có điểm đầu, các bước lớn, nhánh trọng yếu và điểm cuối. Dùng tên hành vi cụ thể, nhãn điều kiện rõ và nguồn/trạng thái mô hình.

Hình dưới diễn đạt **logic chuẩn để đối chiếu** với dữ kiện đã cho. Nó không tự là bằng chứng hiện trạng:

```mermaid
flowchart TD
    A([Nhận một lần gửi phiếu]) --> B[Kiểm tra số tiền]
    B --> C{Số nguyên dương?}
    C -- Không --> D[Chưa chuyển duyệt: tiền không hợp lệ]
    C -- Có --> E[Kiểm tra chứng từ]
    E --> F{Đủ chứng từ?}
    F -- Thiếu --> G[Trả lại bổ sung, chưa chọn cấp]
    F -- Đủ --> H[Xác định cấp theo ngưỡng]
    H --> I[Thực hiện giao theo nguồn và trách nhiệm được xác nhận]
    I --> J([Ghi nhận kết quả giao lần đầu])
    D --> K([Kết thúc lần tiếp nhận theo phạm vi])
    G --> K
```

Điều kiện ở H là dưới 20 triệu thuộc trưởng bộ phận, từ 20 triệu thuộc giám đốc. Chi tiết người nhận, nguồn lỗi hoặc chưa xác định được chứng từ còn phải làm rõ. Sơ đồ chỉ có nhánh đủ/thiếu vì bài cung cấp các kết quả đó trong ca mẫu; nó chưa chốt hành vi cho mọi trạng thái chưa biết.

Đây là flowchart minh họa, không phải BPMN chuẩn. Nếu dùng BPMN, phải chọn ký pháp đúng và bổ sung trách nhiệm/sự kiện phù hợp. Dù dùng hình thức nào, kiểm tra nội dung vẫn cần thiết.

### Sơ đồ hiện trạng phải giữ sai lệch đã có bằng chứng

Nếu một hồ sơ đủ điều kiện đúng 20 triệu đã giao trưởng bộ phận, hình hiện trạng có thể giữ bước tổng quát “xác định/giao cấp thực tế” và chú thích ca sai. Ở mức chi tiết, mô tả chính xác điều kiện/cách làm đã quan sát nếu có nguồn.

Không vẽ nhánh “từ 20 triệu luôn giám đốc” trong hình gắn nhãn hiện trạng rồi bỏ qua hồ sơ sai. Hình chuẩn để đối chiếu và hình hiện trạng có vai trò khác nhau; phải ghi rõ.

## 7. Dùng SIPOC để phát hiện việc cần khảo sát tiếp

| Dấu hiệu | Câu hỏi tiếp theo | Sản phẩm có thể cần |
|---|---|---|
| Input ghi “hồ sơ đầy đủ” nhưng chưa có tiêu chí | Đầy đủ theo danh mục nào, ai xác nhận? | Glossary, từ điển, bộ quy tắc |
| Supplier ghi “hệ thống” không rõ nguồn | Hệ thống nào tạo dữ kiện, có hiệu lực tại mốc nào? | Sơ đồ bối cảnh, đặc tả giao tiếp |
| Process chỉ “xử lý” | Vai trò, thứ tự, nhánh và bàn giao là gì? | BPMN/luồng chi tiết |
| Output “thành công” | Kết quả nghiệp vụ nào được xác nhận? | Hậu điều kiện, tiêu chí nghiệm thu |
| Customer là “mọi người” | Ai dùng đầu ra để quyết định/làm gì? | Phân tích bên liên quan và phạm vi dữ liệu |
| Không có đầu mối theo dõi | Ai xử lý phiếu còn chờ, sai cấp hoặc thiếu dấu thời gian? | Trách nhiệm vận hành và nguồn dữ liệu |

Không nhất thiết tạo mọi sản phẩm ở cột cuối. Chọn theo câu hỏi cần giải đáp và mức chi tiết của người dùng kết quả.

### Kiểm tra điều kiện đầu vào mà không loại hiện tượng khỏi mô hình

Có thể ghi yêu cầu chất lượng của số tiền là nguyên dương, đồng thời giữ nhánh đầu vào sai trong hiện trạng. Nếu chỉ ghi Input “tiền hợp lệ” và không có nhánh kiểm tra, mô hình có thể che việc quy trình thực sự phải xử lý dữ liệu chưa đạt.

Tương tự, Output cần đúng cấp là tiêu chí; dữ liệu giao thực tế là bằng chứng để kiểm tra, không được giả định luôn khớp.

## 8. Thực hành: lập SIPOC từ mẫu quan sát

### Đề bài

Dùng quy tắc ở phần 4. Bảng dưới là **quan sát giả lập** của quy trình từ nhận lần gửi đến phản hồi hoặc giao cấp lần đầu. Mỗi phiếu có một lần gửi trong mẫu, không có bản ghi trùng. Các mốc cùng ngày, cùng múi giờ; chốt lúc **10:30**.

Trong tình huống này có vai trò tiếp nhận kiểm tra, nguồn tiêu chí chứng từ và ứng dụng giao việc; đây là dữ kiện bổ sung cho bài, không suy ra mọi tổ chức đều có cùng cơ cấu.

| Phiếu | Số tiền, đồng | Kết quả quan sát |
|---|---:|---|
| P01 | 19.000.000 | Tiếp nhận đã kiểm tra tiền hợp lệ, hồ sơ đủ; giao trưởng bộ phận 09:00; bắt đầu lượt 09:15 |
| P02 | 25.000.000 | Tiền hợp lệ, hồ sơ thiếu; trả lại bổ sung, chưa chọn cấp |
| P03 | 0 | Phát hiện tiền không hợp lệ, phản hồi đầu vào; chưa chọn/giao cấp |
| P04 | 20.000.000 | Tiền hợp lệ, hồ sơ đủ; thực tế giao trưởng bộ phận 09:05; bắt đầu 09:25 |
| P05 | 18.000.000 | Tiền hợp lệ, hồ sơ đủ; đến 10:30 vẫn chưa giao, trạng thái đang mở được nguồn xác nhận |

Chưa có bằng chứng nguyên nhân P04 sai hoặc P05 chờ trước giao. Chưa có danh mục chứng từ chi tiết, thời hạn hỗ trợ hoặc cơ chế ủy quyền để tự bổ sung vào lời giải.

Hãy thực hiện:

1. Viết ranh giới cùng đơn vị của SIPOC và phần không được tuyên bố đã khảo sát.
2. Lập năm nhóm S–I–P–O–C, liên kết ít nhất ba đầu ra với bên sử dụng.
3. Vẽ sơ đồ hiện trạng tổng quan phản ánh nhánh tiền sai, thiếu hồ sơ, giao và đang mở; ghi ca P04 là sai lệch so quy tắc.
4. Phân biệt mô hình hiện trạng với logic chuẩn; nêu điều P04 chứng minh và chưa chứng minh.
5. Tính chờ lượt giao đầu và tỷ lệ sai cấp của tập đủ điều kiện đã giao; không bỏ nhóm trước giao đang mở khỏi báo cáo tình trạng.
6. Nêu ít nhất năm câu hỏi để đi từ SIPOC tới đặc tả/mô hình chi tiết.
7. Chỉ ra hai cách làm SIPOC có thể che vấn đề và cách sửa.

## 9. Tự đối chiếu: SIPOC và luồng hiện trạng

Ranh giới phù hợp là một lần tiếp nhận đến phản hồi tiền sai, trả lại hồ sơ hoặc giao cấp đầu; P05 chưa đạt điểm cuối tại mốc chốt. Chưa khảo sát quyết định duyệt, thanh toán, hạch toán hoặc toàn bộ việc chuẩn bị trước gửi.

Một SIPOC từ dữ kiện có thể ghi:

| Thành phần | Nội dung có căn cứ trong mẫu |
|---|---|
| S | Người đề nghị cung cấp phiếu/dữ kiện/chứng từ; nguồn tiêu chí cung cấp căn cứ kiểm tra; nguồn người nhận nếu có cần làm rõ thêm |
| I | Số tiền tính bằng đồng, chứng từ và tiêu chí, quy tắc phân cấp, mã phiếu và dữ liệu giao |
| P | Tiếp nhận → kiểm tra tiền → kiểm tra chứng từ khi tiền hợp lệ → trả lại hoặc xác định/giao cấp thực tế → ghi/tra kết quả |
| O | P03 có phản hồi tiền sai; P02 trả bổ sung; P01/P04 có lượt giao; P05 còn mở chưa có đầu ra kết thúc |
| C | Người đề nghị nhận phản hồi; người được giao nhận công việc; vai trò theo dõi/đối soát dùng dữ kiện kết quả theo phạm vi cần xác nhận |

P05 là đối tượng đang ở trong quy trình, không phải một đầu ra hoàn tất. Có thể cung cấp **thông tin trạng thái đang mở** cho theo dõi nếu nguồn/giao tiếp có; đừng biến nó thành phiếu đã giao.

Sơ đồ hiện trạng có thể dùng các bước lớn ở bảng, nhánh dừng tiền sai và trả bổ sung. Với bước giao, ghi “cấp thực tế theo nhật ký” và chú thích: P04 giao TBP dù đúng ngưỡng phải là giám đốc. P05 đánh dấu đang chờ trước giao tại 10:30, không vẽ một đường kết thúc như thể đã hoàn tất.

### P04 cho biết điều gì?

P04 chứng minh một ca giao lần đầu khác cấp chuẩn trong mẫu. Nó chưa chứng minh mọi phiếu từ 20 triệu đều giao sai, nguyên nhân là so “trên” thay “từ”, thiếu đào tạo hay lỗi danh mục. Những khả năng đó cần nguồn và trường hợp bổ sung.

Logic chuẩn vẫn là giám đốc cho đúng 20 triệu đủ hồ sơ. Hiện trạng cần thể hiện thực tế sai, không tự đổi quy tắc theo ca đó và cũng không xóa ca đó để sơ đồ trông tuân thủ.

## 10. Tự đối chiếu: chỉ số và câu hỏi chi tiết

Định nghĩa làm việc:

- **Chờ lượt giao đầu:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu báo riêng tuổi chờ tại mốc chốt.
- **Tỷ lệ sai cấp giao đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu khác cấp chuẩn, chia tổng phiếu hợp lệ, đủ chứng từ đã giao đầu trong cùng tập, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu một lần; giao lại hoặc bản ghi trùng không tự tạo phiếu mới.

Trong mẫu, tập đủ điều kiện đã giao là P01 và P04:

```text
P01 chờ = 15 phút
P04 chờ = 20 phút
Chờ trung bình tập đã giao/bắt đầu = (15 + 20) / 2 = 17,5 phút
Tỷ lệ sai cấp giao đầu = 1 / 2 × 100% = 50%
```

P04 vẫn có chờ lượt đầu dù sai cấp. Chưa có mốc đúng người có thẩm quyền bắt đầu sau chuyển lại nên không suy ra khoảng đó. P05 chưa giao, chưa có chờ **sau giao** để tính; vẫn phải báo một phiếu đủ điều kiện đang chờ ở khâu trước giao. Đề chưa cho mốc bắt đầu khoảng trước giao, nên không tự tính tuổi của nó.

P02/P03 không thuộc mẫu số do chưa đủ điều kiện. Không đưa 0 vào cột chờ của cả ba phiếu rồi chia năm để làm trung bình thấp hơn. Các kết quả chỉ mô tả mẫu, chưa là tỷ lệ hoặc dữ liệu nền toàn tổ chức.

### Câu hỏi cho bước tiếp

Có thể cần làm rõ:

- Danh mục đủ chứng từ do ai sở hữu, phiên bản và điều kiện nào áp dụng?
- Tiền được nhận/kiểm tra qua những kênh nào; dữ liệu thiếu/sai có kết quả gì?
- Nguồn người giữ vai trò và điều kiện hiệu lực ra sao, khác cấp chuẩn ở đâu?
- Cơ chế hoặc thao tác nào tạo kết quả giao P04, có dấu vết nào xác nhận?
- P05 đang chờ ai hoặc dữ kiện nào; vì sao, theo bằng chứng nào?
- “Đã giao” và “bắt đầu” có nghĩa cụ thể, nguồn, khóa và múi giờ nào?
- Trả lại/gửi lại có giữ mã phiếu và tạo lượt mới như thế nào?
- Ai được tra trạng thái, ai giải thích và ai xử lý sai lệch?
- Có dữ liệu cả kỳ và nhóm khác để lượng hóa mức độ không?

Không phải mọi câu hỏi cần tạo một tài liệu riêng. Có thể bổ sung trực tiếp vào mô hình, glossary, bảng quy tắc hoặc nguồn đặc tả chung, với quan hệ và trạng thái rõ.

### Hai cách che vấn đề cần tránh

Ghi Input là “phiếu đã hợp lệ và đủ hồ sơ” có thể làm P02/P03 biến mất khỏi phạm vi dù mục tiêu khảo sát là kiểm tra đầu vào. Sửa bằng cách mô tả dữ kiện nhận, điều kiện kiểm tra và nhánh kết quả.

Ghi Output là “phiếu giao đúng cấp” như một sự thật có thể che P04. Sửa bằng cách phân biệt phiếu/cấp giao thực tế với điều kiện chất lượng cần đạt; giữ ca sai và câu hỏi nguyên nhân. Tương tự, không loại P05 chỉ vì chưa có đầu ra hoàn tất.

## 11. Liên kết SIPOC với các phân tích tiếp theo

| Nhu cầu làm rõ | Phân tích tiếp có thể dùng |
|---|---|
| Trình tự, vai trò, nhánh và bàn giao | BPMN hoặc quy trình chi tiết |
| Điều kiện, ngưỡng và kết quả | Quy tắc, bảng quyết định hoặc DMN |
| Ý nghĩa dữ liệu/định danh | Glossary, từ điển dữ liệu và ERD mức phù hợp |
| Giao tiếp qua hệ thống | Sơ đồ bối cảnh, trường trao đổi, sự kiện và trách nhiệm |
| Hành vi cần đáp ứng | Yêu cầu, use case/story và tiêu chí nghiệm thu |
| Mức chờ/sai lệch | Đặc tả chỉ số, kiểm tra nguồn và SQL đối soát |
| Ranh giới thay đổi | Phân tích chênh lệch, phương án và phạm vi theo quyết định |

SIPOC giúp đặt câu hỏi đúng, không thay bằng chứng của các phân tích đó. Cần biết đầu ra nào thực sự được dùng và khoảng thiếu nào ảnh hưởng quyết định, thay vì tạo một bộ mô hình đầy đủ hình thức.

Trong hoàn tiền độc lập, Supplier có thể gửi yêu cầu và Customer cần kết quả tiền đã hoàn. Nhật ký nhận chưa là giao dịch thành công. Với đơn 900.000 đồng và hai khoản 300.000/200.000, yêu cầu thứ hai gửi trùng, chỉ sổ đã đối soát đầy đủ xác nhận hai khoản thành công mới cho căn cứ tổng 500.000 và phần chưa hoàn 400.000 theo phép trừ. Không để chữ Output “đã xử lý” che khác biệt nhận yêu cầu và hoàn tiền.

Trong API giao hàng, đối soát theo mã vận đơn–mã sự kiện và giữ thời điểm nghiệp vụ/nhận. Nguồn và đích có thể có cùng số dòng mà vẫn có gửi trùng, sai thứ tự hoặc khóa chưa nhận. SIPOC cần chỉ rõ kết quả bàn giao được xác nhận ở đâu, tránh coi đã gửi là đã nhận đủ hoặc đã hoàn tất nghiệp vụ.

Các ví dụ độc lập không được cộng số liệu vào tập phiếu chi. Chúng minh họa cùng nguyên tắc: đầu vào/đầu ra phải có nghĩa đủ cụ thể để kiểm tra.

## 12. Kiểm tra trước khi bàn giao SIPOC và sơ đồ tổng quan

- Mục tiêu, đơn vị, điểm đầu/cuối và kỳ quan sát có rõ không?
- Supplier có gắn với đầu vào cụ thể, Customer có gắn với kết quả sử dụng không?
- Vai trò cung cấp, thực hiện và nhận có bị trộn do chức danh không?
- Process có đủ bước lớn và nhánh trọng yếu, tránh ô “xử lý chung” không?
- Đầu vào không hợp lệ, trả lại và hồ sơ đang mở có được phản ánh không?
- Điều kiện đầu vào/đầu ra có nguồn hoặc câu hỏi rõ không?
- Mô hình hiện trạng, logic chuẩn và phương án tương lai có được phân biệt không?
- Số liệu có đúng sự kiện, tập đo và giới hạn không?
- Các giao tiếp và phần chưa có bằng chứng có chủ đề khảo sát tiếp không?

SIPOC và sơ đồ tổng quan dùng được giúp các bên thống nhất đoạn quy trình đang nói tới, nguồn cần khảo sát và kết quả phải kiểm tra. Khi giữ rõ ranh giới, quan hệ và trạng thái bằng chứng, BA có thể đi vào chi tiết mà không mất bức tranh toàn cục hoặc che các sai lệch hiện trạng.