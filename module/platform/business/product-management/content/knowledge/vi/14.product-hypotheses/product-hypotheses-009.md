# Quản lý experiment backlog và kết quả học hỏi

> **Trọng tâm bài học:** Quản lý experiment backlog để nối giả định rủi ro với phép kiểm chứng, bằng chứng và quyết định sản phẩm có thể truy vết. **Nguyên tắc cốt lõi:** Ưu tiên câu hỏi có thể thay đổi quyết định, chốt quy tắc trước khi chạy và chỉ đóng vòng học hỏi khi kết luận có giới hạn cùng hành động tiếp theo đã được ghi rõ.

## Mục tiêu học tập

- Phân biệt experiment backlog với danh sách ý tưởng và product backlog.
- Chuyển một giả định rủi ro thành thẻ thử nghiệm có câu hỏi, phương pháp, bằng chứng và quy tắc quyết định.
- Ưu tiên thử nghiệm theo giá trị học hỏi, thời điểm cần quyết định và tổng chi phí.
- Quản lý trạng thái, phụ thuộc, giới hạn công việc đang chạy và các lần thay đổi thiết kế.
- Ghi nhận cả kết quả thuận lợi, bất lợi, chưa rõ và không hợp lệ; chuyển chúng thành hành động có người chịu trách nhiệm.

## 1. Experiment backlog quản lý điều gì?

Một nhóm sản phẩm có thể chạy nhiều thử nghiệm nhưng vẫn lặp lại cùng một sai lầm: kiểm tra ý tưởng dễ làm thay vì giả định quan trọng, chỉ nhớ các kết quả thuận lợi, rồi đưa tính năng vào roadmap mà không biết bằng chứng nào đã dẫn tới quyết định đó. Quản lý experiment backlog giúp biến hoạt động kiểm chứng thành một chuỗi quyết định có căn cứ.

Trong quản lý sản phẩm, backlog này kết nối việc xác định vấn đề người dùng, kiểm chứng giả thuyết, lựa chọn giá trị cung cấp, ưu tiên tính năng và điều chỉnh hướng phát triển. Đích đến không phải một danh sách thử nghiệm đã hoàn thành. Đích đến là giảm những bất định có thể khiến nhóm đầu tư sai và lưu lại điều đã học để các quyết định sau tốt hơn.

**Experiment backlog** là danh sách có thứ tự các hoạt động kiểm chứng dự kiến, cùng những thử nghiệm đang thực hiện và hồ sơ kết quả có liên kết. Mỗi mục phục vụ một câu hỏi mà câu trả lời có thể làm thay đổi một quyết định sản phẩm.

Từ “experiment” trong thực hành khám phá sản phẩm thường được dùng theo nghĩa rộng, bao gồm phỏng vấn có cấu trúc, kiểm tra khả dụng, thử cung cấp dịch vụ thủ công, thử thông điệp hoặc thử nghiệm A/B. Các phương pháp này cung cấp loại bằng chứng khác nhau. Khi đánh giá tác động nhân quả, không được mặc định mọi hoạt động khám phá đều là thí nghiệm có đối chứng.

| Công cụ | Đơn vị được quản lý | Câu hỏi trung tâm | Ví dụ |
|---|---|---|---|
| Danh sách ý tưởng | Một khả năng hoặc đề xuất | Có thể làm gì? | Thêm nhắc việc tự động |
| Backlog giả định | Một điều đang được tin là đúng | Điều gì cần đúng để hướng này thành công? | Người dùng bỏ dở vì không biết bước tiếp theo |
| Experiment backlog | Một hoạt động kiểm chứng có giới hạn | Học điều gì bằng cách nào trước quyết định nào? | Kiểm tra xem nhắc bước tiếp theo có tăng hoàn thành hay không |
| Product backlog | Một thay đổi có thể triển khai | Cần xây dựng hoặc sửa điều gì? | Xây luồng nhắc việc và tùy chọn tắt |
| Kho bằng chứng và học hỏi | Quan sát, dữ liệu, kết luận có phạm vi | Đã biết gì, còn chưa biết gì? | Hiệu quả chỉ được quan sát ở nhóm tự thiết lập lần đầu |

Các công cụ có thể nằm chung trong một hệ thống, nhưng cần giữ rõ quan hệ giữa chúng:

```mermaid
flowchart TD
    A["Mục tiêu sản phẩm"] --> B["Vấn đề hoặc cơ hội"]
    B --> C["Giả định rủi ro"]
    C --> D["Chọn phép kiểm chứng phù hợp"]
    D --> E["Bằng chứng và giới hạn"]
    E --> F["Quyết định có chủ sở hữu"]
    F --> G["Triển khai có kiểm soát"]
    F --> H["Thử tiếp vì còn bất định quan trọng"]
    F --> I["Dừng hướng và lưu lý do"]
    H --> C
    G --> B
```

Một giả định có thể cần nhiều thử nghiệm. Một thử nghiệm có thể cung cấp thông tin cho nhiều giả định, nhưng vẫn nên có một câu hỏi chính để tránh giải thích kết quả tùy ý. Tính năng được xây dựng cũng có thể phát sinh câu hỏi mới, nên chuỗi này có vòng phản hồi chứ không kết thúc ở triển khai.

### Ví dụ về một mục chưa đủ tốt

> Chạy khảo sát về tính năng nhắc việc.

Mục này chưa cho biết khảo sát giúp quyết định điều gì. Nếu mọi người trả lời “có thích”, nhóm vẫn không biết họ sẽ dùng, có trả tiền hay nhắc việc có giải quyết đúng nguyên nhân bỏ dở hay không.

Một cách diễn đạt rõ hơn:

> Trước khi đầu tư vào cơ chế nhắc việc, xác định liệu người tự thiết lập lần đầu có thường bỏ dở vì không rõ bước tiếp theo hay không. Dùng phỏng vấn dựa trên lần sử dụng gần nhất và quan sát thao tác để tìm cơ chế gây vướng; chưa dùng kết quả này để dự báo mức tăng hoàn thành.

## 2. Chọn đơn vị quản lý: quyết định và giả định trước, phương pháp sau

Không nên bắt đầu bằng “tuần này cần chạy hai A/B test”. Hãy bắt đầu bằng quyết định sắp phải đưa ra:

- Có nên đầu tư thêm vào phân khúc khách hàng này?
- Có nên thay thông điệp định vị trên trang giới thiệu?
- Có nên xây tự động hóa hay tiếp tục cung cấp thủ công?
- Có nên đưa tính năng vào đợt ra mắt sắp tới?

Sau đó liệt kê các giả định khiến quyết định có thể sai. Chẳng hạn, quyết định xây tự động hóa quy trình lập lịch phụ thuộc ít nhất vào ba giả định:

1. Người dùng thực sự có vấn đề lặp lại đủ thường xuyên.
2. Cách giải quyết được đề xuất phù hợp với quy trình làm việc của họ.
3. Giá trị thu được đủ lớn so với chi phí cung cấp và hỗ trợ.

Đừng gom cả ba vào một mục “kiểm chứng tính năng lập lịch”. Một kết quả tốt về khả dụng không chứng minh được nhu cầu, mức sẵn lòng trả tiền hay hiệu quả kinh doanh. Tách giả định giúp chọn phép thử phù hợp và giải thích chính xác điều đã học.

### Gắn mỗi mục với một quyết định cụ thể

Hoàn thành câu sau trước khi ưu tiên:

> Chúng ta cần biết ___ trước ngày/mốc ___ để quyết định ___; nếu kết quả khác kỳ vọng, chúng ta sẽ ___ thay vì tiếp tục như cũ.

Nếu không thể chỉ ra quyết định sẽ thay đổi, mục đó có thể là nghiên cứu nền cần một lý do riêng, một hoạt động theo dõi vận hành, hoặc một phép đo không đáng làm lúc này. Không cần ép mọi công việc tìm hiểu thành “thử nghiệm”, nhưng cần làm rõ vì sao nhóm dành nguồn lực cho nó.

## 3. Thiết kế một thẻ thử nghiệm có thể hành động

Thẻ thử nghiệm là giao ước ngắn trước khi chạy, sau đó trở thành hồ sơ có thể đọc lại. Thẻ cần đủ rõ để một đồng nghiệp hiểu câu hỏi và đánh giá cách diễn giải kết quả mà không phải hỏi lại người thực hiện.

| Nhóm thông tin | Nội dung cần ghi | Vì sao cần |
|---|---|---|
| Nhận diện | Mã ổn định, tiêu đề, người phụ trách, trạng thái, phiên bản | Tránh nhầm các lần chạy và bỏ sót trách nhiệm |
| Liên kết | Mục tiêu, vấn đề, giả định, quyết định và mốc quyết định | Giữ thử nghiệm gắn với chiến lược |
| Bối cảnh | Đối tượng, hoàn cảnh sử dụng, bằng chứng hiện có | Xác định phạm vi mà kết quả có ý nghĩa |
| Giả thuyết | Thay đổi dự kiến, cơ chế kỳ vọng và kết quả mong đợi | Làm rõ điều có thể được ủng hộ hoặc thách thức |
| Thiết kế | Phương pháp, cách tuyển/chia nhóm, đơn vị quan sát, biến thể, thời lượng | Cho phép hiểu bằng chứng được tạo ra thế nào |
| Phép đo | Chỉ số chính, cách tính, mẫu số, cửa sổ quan sát, chỉ số bảo vệ | Tránh đổi cách tính để làm đẹp kết quả |
| Quy tắc quyết định | Điều kiện tiếp tục, dừng, thử tiếp; xử lý kết quả chưa rõ | Giảm diễn giải theo mong muốn sau khi thấy dữ liệu |
| Điều kiện chạy | Phụ thuộc, người hỗ trợ, chi phí, năng lực, quyền truy cập | Giúp cam kết thực tế |
| Rủi ro | Ảnh hưởng người dùng, quyền riêng tư, kiểm tra an toàn và cách hoàn tác | Không đánh đổi lợi ích người dùng để lấy tốc độ |
| Sau khi chạy | Dữ liệu, kết quả, sai lệch, kết luận, giới hạn, quyết định, hành động | Chuyển hoạt động thành học hỏi sử dụng được |

Một mẫu thẻ gọn:

```text
Mã: EXP-XXX (thay XXX bằng mã định danh duy nhất)
Câu hỏi chính:
Giả định liên quan:
Quyết định cần hỗ trợ và thời điểm:
Đối tượng và bối cảnh:
Bằng chứng hiện có, điều chưa biết:
Giả thuyết và cơ chế kỳ vọng:
Phương pháp, biến thể, cách chọn mẫu/chia nhóm:
Chỉ số hoặc tiêu chí quan sát chính:
Chỉ số bảo vệ và điều kiện dừng vì an toàn:
Kế hoạch số mẫu, thời lượng và phân tích phù hợp:
Quy tắc tiếp tục / dừng / chưa kết luận:
Phụ thuộc, chi phí, chủ sở hữu:
Phiên bản kế hoạch và thời điểm chốt:

Kết quả thực tế:
Sai lệch so với kế hoạch:
Bằng chứng được lưu ở đâu, ai được truy cập:
Điều được ủng hộ, điều bị thách thức, điều chưa biết:
Quyết định, lý do, người phê duyệt:
Hành động tiếp theo, người phụ trách, hạn xử lý:
Điều kiện cần xem xét lại kết luận:
```

Không phải thẻ nào cũng cần dài như một đề cương nghiên cứu. Mức chi tiết phải tương xứng với mức rủi ro và độ khó đảo ngược của quyết định. Một kiểm tra nội bộ nhỏ có thể dùng vài đoạn; một thử nghiệm tác động tới thanh toán hoặc nhiều khách hàng cần thiết kế, giám sát và phê duyệt chặt hơn.

### Tiêu chí quan sát cũng cần được định nghĩa

Với thử nghiệm định tính, thay “người dùng hiểu giao diện” bằng dấu hiệu quan sát được, chẳng hạn:

> Người tham gia tự chọn đúng bước tiếp theo trên nguyên mẫu, không nhận gợi ý từ người điều phối, và giải thích được điều sẽ xảy ra sau thao tác.

Có thể ghi số người hoàn thành trong mẫu để mô tả phiên nghiên cứu. Không biến tỷ lệ từ một nhóm nhỏ được tuyển có chủ đích thành tỷ lệ đại diện cho toàn bộ thị trường. Cần lưu cả cách người tham gia thất bại, điều họ hiểu nhầm và bối cảnh dẫn tới hành vi đó.

## 4. Ưu tiên theo giá trị học hỏi

Một thử nghiệm rẻ không tự động là ưu tiên cao. Một thử nghiệm có khả năng thành công cao cũng không tự động đáng làm: nếu nhóm vốn đã có đủ bằng chứng để ra quyết định, thêm một kết quả thuận lợi có thể ít giá trị.

Hãy xem xét các chiều sau:

| Chiều ưu tiên | Câu hỏi đánh giá |
|---|---|
| Tác động của quyết định | Nếu giả định sai, nhóm có đầu tư sai lớn hoặc làm hại trải nghiệm không? |
| Mức bất định | Hiện có bằng chứng trực tiếp nào? Có đang suy từ phân khúc hoặc hoàn cảnh khác không? |
| Khả năng thay đổi quyết định | Các kết quả có thể xảy ra có thực sự dẫn đến hành động khác nhau không? |
| Khả năng phân biệt | Thiết kế này có tách được các cách giải thích quan trọng không? |
| Thời gian tới khi có thể dùng kết quả | Có nhận được và đọc xong bằng chứng trước mốc quyết định không? |
| Tổng chi phí | Có tính công thiết kế, tuyển mẫu, xây dựng, phân tích, hỗ trợ và chi phí trì hoãn không? |
| Phụ thuộc | Kết quả này có mở đường cho các kiểm chứng khác không? |
| Rủi ro với người dùng | Có cần sửa thiết kế hoặc tránh thực hiện dù giá trị học hỏi cao không? |

Một nguyên tắc hữu ích là ưu tiên **giả định vừa quan trọng vừa chưa chắc**, sau đó chọn cách kiểm chứng đủ tin cậy với chi phí hợp lý. Đừng áp dụng quy tắc này máy móc nếu phương pháp dự kiến không thể trả lời câu hỏi.

### Dùng điểm số để hỗ trợ, không thay cho lập luận

Nhóm có thể chấm tác động quyết định, bất định và khả năng thay đổi quyết định theo thang thấp/vừa/cao, rồi đối chiếu với chi phí và thời gian. Nếu dùng số, phải thống nhất nghĩa của các mức và lưu lý do chấm.

Ví dụ minh họa:

| Mục | Quyết định cần hỗ trợ | Rủi ro nếu sai | Thiết kế hiện tại có trả lời được? | Lựa chọn |
|---|---|---|---|---|
| A. Phỏng vấn người vừa bỏ dở | Chọn nguyên nhân cần giải quyết | Cao | Phù hợp để tìm cơ chế, chưa đo tác động giải pháp | Làm trước để thu hẹp giả định |
| B. A/B màu nút phụ | Chọn màu giao diện | Thấp | Có thể đo, nhưng không tháo nút thắt chính | Để sau |
| C. Thử cung cấp dịch vụ thủ công | Có xây tự động hóa hay không | Cao | Phù hợp nếu đo việc sử dụng và công vận hành | Chuẩn bị sau A |
| D. Khảo sát “bạn có thích AI không?” | Chưa có quyết định rõ | Chưa rõ | Câu hỏi quá rộng | Viết lại hoặc loại khỏi danh sách |

Đây là thứ tự cho bối cảnh giả định của ví dụ, không phải thứ tự cố định giữa các phương pháp. Trong bối cảnh khác, A/B có thể là phép thử quan trọng nhất.

### Xem ưu tiên như một danh mục

Không dành toàn bộ năng lực cho một loại câu hỏi dễ đo. Nhóm có thể cần cân đối giữa:

- Hiểu vấn đề và phân khúc trước khi chọn hướng đầu tư.
- Kiểm tra giá trị, giải pháp, thông điệp và mức độ dễ sử dụng.
- Kiểm tra tính khả thi và khả năng vận hành của lời hứa sản phẩm.
- Đo hiệu quả thực tế sau triển khai.

Không có tỷ lệ phân bổ chung cho mọi nhóm. Hãy gắn phân bổ với giai đoạn sản phẩm, mức bất định hiện tại và các quyết định sắp đến hạn.

## 5. Vận hành các trạng thái mà không làm mất dấu học hỏi

Một luồng trạng thái đơn giản có thể là:

```mermaid
flowchart LR
    A["Đề xuất"] --> B["Cần làm rõ"]
    B --> C["Sẵn sàng khi đủ điều kiện"]
    B --> H["Hoãn hoặc loại với lý do"]
    C --> D["Đang chạy"]
    D --> E["Chờ phân tích"]
    E --> F["Đã đọc kết quả và chọn hành động"]
    F --> G["Đóng và lưu hồ sơ"]
    D --> I["Bị chặn có chủ tháo chặn"]
    I --> D
    H --> B
```

“Bị chặn” nên có lý do cụ thể và chủ sở hữu của việc tháo chặn. Nhóm có thể dùng nó như một trạng thái riêng hoặc một thuộc tính, nhưng không được để nó trở thành nơi cất các mục vô thời hạn.

### Điều kiện chuyển sang “Sẵn sàng”

Trước khi kéo một mục vào thực hiện, cần có:

- Câu hỏi chính và quyết định được hỗ trợ.
- Đối tượng phù hợp với câu hỏi; kế hoạch tuyển hoặc phân nhóm khả thi.
- Thiết kế và phép đo đủ để diễn giải kết quả.
- Quy tắc quyết định được thống nhất trước khi nhìn dữ liệu kết quả.
- Người phụ trách, năng lực thực hiện và người đọc kết quả cùng nhóm.
- Các phụ thuộc quan trọng đã được giải quyết hoặc có kế hoạch rõ.
- Biện pháp bảo vệ người dùng, xử lý dữ liệu và hoàn tác nếu cần.

Đối với thử nghiệm định lượng, kế hoạch mẫu phải xét mức thay đổi cần phát hiện, biến động chỉ số, lưu lượng và phương pháp phân tích. Không lấy một con số người tham gia giống nhau cho mọi thử nghiệm. Đối với nghiên cứu định tính, tuyển theo câu hỏi và mức đa dạng bối cảnh cần hiểu; không coi một ngưỡng số người cứng là bảo đảm đã biết đủ.

### Điều kiện để đóng

Một mục chưa nên được coi là hoàn thành chỉ vì đã hết thời gian chạy. Trước khi đóng phải có:

1. Kiểm tra khả năng sử dụng của dữ liệu.
2. Kết quả và sai lệch so với kế hoạch được ghi lại.
3. Kết luận có giới hạn phù hợp với phương pháp và đối tượng.
4. Quyết định hoặc lý do chưa thể ra quyết định.
5. Hành động tiếp theo có người nhận, kể cả hành động dừng đầu tư.

Nếu hoàn thành báo cáo nhưng người quyết định chưa đọc, mục đó vẫn còn công việc. Nếu thử nghiệm bị hủy trước khi chạy, có thể đóng với lý do hủy; không ghi thành “giả thuyết bị bác bỏ”.

## 6. Quản lý khi thử nghiệm đang chạy

### Giới hạn số việc đang thực hiện

Giới hạn công việc đang chạy, thường gọi là WIP limit, phải tính cả năng lực phân tích. Ví dụ, nếu nhóm có thể triển khai bốn thử nghiệm nhưng chỉ đọc kết quả được một thử nghiệm mỗi tuần, việc khởi động cả bốn có thể tạo hàng chờ và làm bằng chứng đến quá muộn.

Giới hạn nên phản ánh năng lực thực tế. Khi đã đầy, nhóm ưu tiên hoàn tất hoặc tháo chặn một mục trước khi mở thêm. Một thử nghiệm chỉ đang chờ đủ cửa sổ quan sát vẫn cần được theo dõi, dù không dùng toàn bộ thời gian của người phụ trách.

### Lưu thay đổi thay vì sửa lịch sử

Thẻ cần phân biệt kế hoạch ban đầu với điều đã thực hiện. Ghi rõ thời điểm, lý do và ảnh hưởng khi:

- Thay chỉ số chính hoặc cửa sổ quan sát.
- Thay cách tuyển, điều kiện tham gia hay tỷ lệ phân nhóm.
- Sửa nguyên mẫu, nội dung thông điệp hoặc mức giá trong lúc chạy.
- Điều chỉnh quy mô mẫu hay thời gian kết thúc.
- Có lỗi đo lường, thay đổi sản phẩm khác hoặc hoạt động marketing đồng thời.

Nếu thay đổi đáng kể làm câu hỏi hoặc thiết kế khác đi, tạo phiên bản hay lần chạy mới có liên kết. Không gộp dữ liệu từ các phiên bản khác nhau chỉ để có mẫu lớn hơn khi chưa có cơ sở phân tích phù hợp.

### Phân biệt giám sát an toàn với chọn kết quả đẹp

Nhóm cần theo dõi lỗi, khiếu nại và chỉ số bảo vệ để ngăn tác hại. Nhưng liên tục xem kết quả rồi dừng ngay khi thấy thuận lợi có thể làm sai cách diễn giải thống kê nếu phương pháp phân tích không xử lý việc xem nhiều lần.

Vì vậy, ghi rõ kế hoạch phân tích và quy tắc dừng từ trước. Nếu muốn phân tích tuần tự, cần phương pháp phù hợp và người có chuyên môn. Dừng vì lỗi nghiêm trọng vẫn phải làm khi cần, nhưng báo cáo phải nêu việc dừng và không tự động coi dữ liệu còn lại là bằng chứng thành công.

### Kiểm soát sự can nhiễu giữa các mục

Hai thử nghiệm cùng tác động tới một bước có thể ảnh hưởng lẫn nhau. Một đợt thay giá cũng có thể làm thay đổi hành vi trong thử nghiệm thông điệp. Chủ sở hữu backlog cần biết nhóm người dùng nào đang chịu thay đổi nào, kiểm tra khả năng chạy song song và phối hợp với kế hoạch phát hành. Không mặc định chia ngẫu nhiên riêng cho từng thử nghiệm đã loại hết mọi vấn đề tương tác.

## 7. Từ dữ liệu đến kết quả học hỏi

Một bản đọc kết quả tốt tách ít nhất năm lớp:

| Lớp | Nội dung | Ví dụ |
|---|---|---|
| Quan sát | Điều được đo hoặc ghi nhận | 6 trong 8 người được tuyển đã nhầm bước “mời đồng đội” là bắt buộc |
| Chất lượng bằng chứng | Cách tạo dữ liệu và các vấn đề ảnh hưởng | Nhóm được tuyển đều là người mới; người điều phối không gợi ý ở bước này |
| Diễn giải | Cách giải thích hợp lý cho quan sát | Nhãn hiện tại có thể khiến người làm một mình nghĩ họ chưa đủ điều kiện tiếp tục |
| Kết luận có phạm vi | Điều có thể tin thêm và giới hạn | Có bằng chứng về điểm gây hiểu nhầm trong mẫu; chưa biết mức phổ biến ngoài mẫu |
| Quyết định | Hành động được chọn và lý do | Sửa nhãn, kiểm tra lại khả dụng rồi mới đo tác động tới hoàn thành |

Giữ các lớp riêng giúp người đọc không nhầm một quan sát với một khẳng định đã đúng cho mọi người dùng.

### Bốn loại kết quả cần được lưu

**Ủng hộ giả thuyết trong phạm vi thử nghiệm:** Bằng chứng đạt điều kiện đã định và thiết kế đủ phù hợp. Nêu rõ đối tượng, bối cảnh và độ bất định còn lại. Không viết “đã chứng minh vĩnh viễn”.

**Không ủng hộ giả thuyết hoặc cho thấy tác động bất lợi:** Bằng chứng hợp lệ không cho thấy kết quả mà nhóm cần, hoặc ghi nhận dấu hiệu đi ngược kỳ vọng. Hành động có thể là dừng giải pháp, thu hẹp phân khúc hay xem lại cơ chế. Không mặc định vấn đề người dùng không tồn tại chỉ vì một giải pháp thất bại.

**Chưa đủ để kết luận:** Dữ liệu có thể hợp lệ nhưng chưa phân biệt được các phương án quan trọng, ví dụ khoảng bất định còn rộng hoặc thiếu bối cảnh. Đây không phải kết quả “gần như thành công”. Việc chạy thêm cần có lý do về giá trị quyết định và thiết kế mới hoặc kế hoạch đã định, không chỉ vì nhóm muốn đổi kết quả.

**Không hợp lệ cho câu hỏi chính:** Lỗi theo dõi, sai đối tượng, thay đổi thiết kế không kiểm soát hoặc can nhiễu nghiêm trọng khiến không thể diễn giải theo kế hoạch. Có thể học được về hệ thống đo hoặc quy trình vận hành, nhưng không dùng kết quả để kết luận về giả thuyết sản phẩm.

Nên lưu riêng **trạng thái công việc**, **loại kết quả** và **quyết định**. “Đã đóng”, “chưa đủ bằng chứng” và “không đầu tư thêm lúc này” có thể cùng đúng. Việc không tiếp tục đầu tư có thể do chi phí học thêm quá cao, không phải vì nhóm đã chứng minh giả thuyết sai.

### Không dùng “không có ý nghĩa thống kê” như “không có tác động”

Trong thử nghiệm định lượng, một kết quả chưa đủ rõ có thể chứa cả khả năng có ích lẫn không có ích. Cần xem ước lượng tác động, khoảng bất định, mức thay đổi đủ ý nghĩa với sản phẩm và chất lượng thiết kế. Đồng thời, một chênh lệch có thể được phân biệt với không có tác động nhưng vẫn quá nhỏ để bù chi phí.

Đối với so sánh không phân nhóm ngẫu nhiên, cần nêu những yếu tố khác có thể giải thích chênh lệch. Ví dụ, người tự chọn dùng tính năng mới có thể tích cực hơn ngay từ đầu. Không ghi “tính năng gây tăng giữ chân” chỉ từ tương quan giữa việc sử dụng và giữ chân.

## 8. Lưu tri thức để lần sau tìm lại được

Một backlog rất dài không đồng nghĩa với một kho học hỏi hữu ích. Cần hai mức lưu trữ có liên kết:

- **Hồ sơ từng thử nghiệm:** kế hoạch, dữ liệu cần thiết, báo cáo và quyết định của lần chạy đó.
- **Tóm tắt theo giả định hoặc chủ đề:** tổng hợp điều đang được tin, bằng chứng nào ủng hộ hay mâu thuẫn, phạm vi áp dụng và điều kiện cần kiểm chứng lại.

Tóm tắt theo chủ đề giúp người chuẩn bị một quyết định mới tìm hiểu nhanh mà không phải mở hàng chục thẻ. Nhưng không được thay các kết quả gốc bằng một câu kết luận mất nguồn gốc.

### Một learning record tối thiểu

```text
Điều học được:
Giả định và quyết định liên quan:
Nguồn bằng chứng: mã thử nghiệm / ngày đọc kết quả / phiên bản
Đối tượng và bối cảnh áp dụng:
Bằng chứng trái chiều hoặc lời giải thích khác:
Giới hạn và mức tin cậy kèm lý do:
Hệ quả đối với sản phẩm:
Người chịu trách nhiệm cập nhật:
Khi nào cần kiểm chứng lại:
```

Tránh gán “độ tin cậy cao” chỉ vì có nhiều cuộc trao đổi. Cần xét mức phù hợp của phương pháp, chất lượng tuyển mẫu, cách đo, tính nhất quán và mức trực tiếp của bằng chứng đối với quyết định. Nhiều báo cáo dùng cùng một nguồn dữ liệu không phải nhiều nguồn xác nhận độc lập.

### Kết quả mâu thuẫn là một đầu việc, không phải dữ liệu cần bỏ đi

Khi hai lần kiểm chứng cho kết quả khác nhau:

1. So sánh đối tượng, hoàn cảnh, thời điểm và phiên bản giải pháp.
2. Kiểm tra cách đo, cách tuyển/chia nhóm và các sai lệch đã ghi.
3. Xác định chúng thực sự mâu thuẫn hay đang trả lời hai câu hỏi khác nhau.
4. Cập nhật mức chắc chắn và quyết định xem cần kiểm chứng điều gì tiếp.

Không chọn kết quả mới nhất chỉ vì nó mới hơn, hoặc kết quả thuận lợi nhất vì nó khớp roadmap. Một kết luận cũ cần được xem lại khi phân khúc, mức giá, kênh tiếp cận hoặc cách sử dụng thay đổi đáng kể.

### Lưu đủ để sử dụng, không lưu thừa dữ liệu cá nhân

Kho học hỏi nên giúp truy vết bằng chứng mà không phát tán thông tin người tham gia. Hạn chế lưu định danh, phân quyền dữ liệu gốc, tổng hợp hoặc ẩn danh khi phù hợp và tuân thủ thỏa thuận thu thập, thời hạn lưu. Người đọc bản tổng hợp không nhất thiết cần truy cập toàn bộ bản ghi phỏng vấn hoặc dữ liệu cá nhân.

## 9. Ví dụ hoàn chỉnh: giảm bỏ dở khi thiết lập sản phẩm

Toàn bộ dữ kiện dưới đây là tình huống giả định để thực hành quản lý backlog, không phải kết quả của một sản phẩm thực tế.

Một sản phẩm quản lý công việc dành cho nhóm nhỏ có nhiều người tự thiết lập lần đầu không hoàn tất trong bảy ngày. Nhóm đang cân nhắc xây một hệ thống nhắc việc tốn công vận hành. Quyết định gần nhất là chọn hướng đầu tư cho đợt phát triển tiếp theo.

**Giả định H-07:** Người tự thiết lập bỏ dở chủ yếu vì không rõ bước tiếp theo. Làm rõ bước này sẽ cải thiện khả năng hoàn tất mà không làm tăng yêu cầu hỗ trợ vượt mức nhóm chấp nhận.

### 9.1. Ba mục trong backlog có quan hệ với nhau

| Mã | Câu hỏi | Thiết kế | Đầu ra phục vụ quyết định |
|---|---|---|---|
| EXP-021 | Có hiểu nhầm đáng chú ý ở bước chọn tiếp theo không? | Quan sát nguyên mẫu và hỏi về lần thiết lập gần nhất | Xác định chỗ cần sửa trước khi đo tác động |
| EXP-022 | Hệ thống có đo hoàn thành đúng ở cả hai biến thể không? | Chạy kiểm tra dữ liệu cho phép so sánh dự kiến | Quyết định đã sẵn sàng chạy phép thử hiệu quả hay chưa |
| EXP-023 | Hướng dẫn bước tiếp theo có cải thiện hoàn tất không? | A/B trên người đủ điều kiện, sau khi phép đo được xác nhận | Quyết định có nên triển khai có kiểm soát hướng này |

EXP-022 là công việc xác nhận khả năng đo, không trực tiếp kiểm chứng giá trị giải pháp. Nhóm vẫn liên kết nó với backlog để thấy phụ thuộc. EXP-023 không được chuyển sang sẵn sàng trước khi phụ thuộc này được giải quyết.

### 9.2. Kết quả định tính và lỗi đo được ghi khác nhau

Ở EXP-021, sáu trong tám người tham gia được tuyển có chủ đích nghĩ phải mời đồng đội mới tiếp tục được. Nhóm ghi nhận cách hiểu nhầm và sửa câu hướng dẫn trong nguyên mẫu. Kết luận giới hạn là có một trở ngại đáng kiểm tra trong nhóm người mới quan sát được. Không suy ra “75% tất cả người dùng bỏ dở vì lý do này”, cũng không kết luận bản sửa sẽ tăng chuyển đổi.

Ở EXP-022, nhóm phát hiện sự kiện hoàn thành của một biến thể được gửi lặp. Thẻ ghi lỗi, ảnh hưởng và việc sửa hệ thống theo dõi. Không dùng số đếm sự kiện đó làm số người hoàn tất. Sau khi sửa, nhóm lưu phiên bản đo mới và xác nhận lại trước khi mở EXP-023.

Hai hoạt động này đều tạo học hỏi, nhưng chỉ hoạt động đầu cung cấp bằng chứng trực tiếp về cách người dùng hiểu luồng thiết lập.

### 9.3. Chốt kế hoạch EXP-023 trước khi chạy

Giả định nhóm đã có kế hoạch mẫu và phân tích phù hợp, với thiết kế minh họa sau:

- Đơn vị phân nhóm và phân tích: một tài khoản đủ điều kiện, tự thiết lập lần đầu; mỗi tài khoản chỉ vào một nhánh.
- A: trải nghiệm hiện tại. B: hướng dẫn bước tiếp theo đã được kiểm tra khả dụng.
- Phân nhóm ngẫu nhiên, giữ cùng các điều kiện còn lại có thể kiểm soát.
- Chỉ số chính: số tài khoản hoàn tất thiết lập trong bảy ngày chia cho số tài khoản đủ điều kiện được phân vào nhánh đó. Định nghĩa hoàn tất giống nhau giữa hai nhánh.
- Theo dõi đến hết cửa sổ bảy ngày của tài khoản cuối cùng; không so sánh một nhóm đã đủ thời gian với nhóm chưa đủ thời gian.
- Chỉ số bảo vệ: tỷ lệ tài khoản có yêu cầu hỗ trợ liên quan thiết lập trong cùng cửa sổ và các sự cố nghiêm trọng được ghi nhận.
- Quy tắc để cân nhắc triển khai giới hạn: ước lượng tăng ít nhất 3 điểm phần trăm, khoảng tin cậy 95% theo phương pháp đã chọn có cận dưới lớn hơn 0, dữ liệu hợp lệ và không có tín hiệu bảo vệ chưa được xử lý. Đây là quy tắc minh họa cho quyết định này, không phải tiêu chuẩn chung.
- Triển khai diện rộng vẫn cần một quyết định riêng, dựa trên lợi ích, chi phí, bằng chứng về tác hại và mức rủi ro còn lại.

Với chỉ số hỗ trợ, nhóm còn xác định trước mức tăng 2 điểm phần trăm là đáng lo. Nếu dữ liệu chưa loại trừ được mức tăng đó, nhóm không coi “chưa thấy khác biệt rõ” là đủ an toàn để mở rộng. Sự cố nghiêm trọng có thể kích hoạt dừng sớm theo quy tắc bảo vệ, không đợi kết quả chỉ số chính.

### 9.4. Đọc kết quả và ghi quyết định

Giả định dữ liệu cuối cùng đã qua kiểm tra hợp lệ:

| Chỉ số | A | B | Chênh lệch B − A |
|---|---:|---:|---:|
| Tài khoản đủ điều kiện được phân nhóm | 1.200 | 1.200 | Không áp dụng |
| Hoàn tất trong bảy ngày | 600 | 672 | 72 tài khoản |
| Tỷ lệ hoàn tất | 50% | 56% | +6 điểm phần trăm |
| Có yêu cầu hỗ trợ liên quan | 48 | 60 | 12 tài khoản |
| Tỷ lệ có yêu cầu hỗ trợ | 4% | 5% | +1 điểm phần trăm |

Mức tăng tương đối của tỷ lệ hoàn tất là `(56% − 50%) / 50% = 12%`. Báo cáo cần phân biệt **+6 điểm phần trăm** với **+12% tương đối**, tránh ghi chung là “tăng 6%”.

Với giả định các tài khoản độc lập và dùng xấp xỉ chuẩn cho chênh lệch hai tỷ lệ, khoảng tin cậy 95% minh họa cho chỉ số hoàn tất xấp xỉ **+2 đến +10 điểm phần trăm**. Kết quả đạt phần quy tắc về chỉ số chính. Khoảng này vẫn chứa mức tăng dưới 3 điểm phần trăm, nên không được nói đã xác nhận tác động thực tối thiểu là 3 điểm phần trăm.

Cũng theo cách tính xấp xỉ đó, chênh lệch yêu cầu hỗ trợ có khoảng **−0,7 đến +2,7 điểm phần trăm**. Dữ liệu còn tương thích với mức tăng hỗ trợ trên ngưỡng đáng lo 2 điểm phần trăm. Vì vậy, quy tắc tổng thể chưa được đáp ứng dù chỉ số chính thuận lợi. Các khoảng này chỉ minh họa cách đọc trong thiết kế đã nêu, không thay cho kế hoạch phân tích của một thử nghiệm thực tế.

**Bản ghi học hỏi có thể viết như sau:**

> Trong nhóm tài khoản tự thiết lập lần đầu và cửa sổ bảy ngày của EXP-023, hướng dẫn bước tiếp theo làm tăng ước lượng tỷ lệ hoàn tất so với đối chứng. Bằng chứng ủng hộ hướng làm rõ bước tiếp theo, nhưng mức ảnh hưởng tới yêu cầu hỗ trợ còn chưa đủ chắc để đáp ứng quy tắc mở rộng. Kết quả không áp dụng trực tiếp cho người đã dùng lâu hoặc tài khoản được nhân viên thiết lập hộ.

**Quyết định minh họa:** Chưa mở rộng theo kế hoạch hiện tại. Người phụ trách hỗ trợ phân loại nguyên nhân yêu cầu trợ giúp; nhóm thiết kế xem lại nội dung có thể gây hiểu nhầm. Sau đó người quản lý sản phẩm quyết định có đáng đầu tư vào phiên bản cải tiến và phép thử mới hay không. Không sửa ngưỡng bảo vệ sau khi thấy kết quả để hợp thức hóa triển khai.

**Liên kết sang công việc tiếp theo:** Một mục điều tra yêu cầu hỗ trợ được tạo với chủ sở hữu và hạn đọc kết quả. EXP-023 được đóng sau khi ghi đủ kết quả, quyết định và liên kết này; không giữ nó ở trạng thái “đang chạy” để chờ một kết quả đẹp hơn.

### 9.5. Hệ quả với roadmap

Roadmap có thể tiếp tục giữ mục tiêu cải thiện thiết lập, nhưng chưa cam kết giải pháp nhắc việc tự động. Bằng chứng hiện tại hỗ trợ đầu tư làm rõ trải nghiệm và tìm hiểu chi phí hỗ trợ. Nhóm đã tránh được bước nhảy từ “người dùng bị vướng” sang “phải xây hệ thống nhắc việc” khi cơ chế và tác động của giải pháp đó chưa được kiểm chứng.

### 9.6. Sản phẩm đầu ra: hồ sơ đóng EXP-023 và quy tắc nghiệm thu

Hồ sơ dưới đây là bản tổng hợp hoàn chỉnh cho tình huống, sử dụng cùng số liệu và quy tắc ở trên. Các mã là mã nội bộ minh họa, không phải liên kết tới dữ liệu thực.

| Trường | Nội dung đã điền |
|---|---|
| Mục, phiên bản, liên kết | EXP-023, kế hoạch v1; giả định H-07; phụ thuộc EXP-021 và EXP-022 đã được xử lý trước lúc chạy |
| Chủ sở hữu và người quyết định | Người phụ trách thử nghiệm chịu trách nhiệm hồ sơ; quản lý sản phẩm quyết định đầu tư; phụ trách dữ liệu xác nhận chất lượng phép đo |
| Câu hỏi và phạm vi | Hướng dẫn bước tiếp theo có tăng hoàn tất trong bảy ngày cho tài khoản tự thiết lập lần đầu mà không gây mức tăng hỗ trợ đáng lo không? |
| Dữ liệu và khả năng dùng | A: 600/1.200 hoàn tất, 48/1.200 cần hỗ trợ; B: 672/1.200 hoàn tất, 60/1.200 cần hỗ trợ; dữ liệu đã qua kiểm tra hợp lệ theo giả định tình huống |
| Kết quả cần lưu | Hoàn tất: +6 điểm phần trăm, khoảng tin cậy minh họa khoảng +2 đến +10; hỗ trợ: +1 điểm phần trăm, khoảng −0,7 đến +2,7 |
| Loại kết quả | Chỉ số chính thuận lợi; bằng chứng về chỉ số bảo vệ chưa đủ để đáp ứng quy tắc tổng thể. Không gắn nhãn “thắng và được mở rộng” |
| Quyết định và lý do | Chưa mở rộng: chưa loại trừ mức tăng hỗ trợ đáng lo là 2 điểm phần trăm; không đổi ngưỡng sau khi đọc số liệu |
| Hành động nhận việc | Tạo EXP-024 để điều tra nguyên nhân hỗ trợ, không phải lặp A/B cho đến khi thắng. Phụ trách hỗ trợ phân loại yêu cầu, thiết kế xem lại nội dung, quản lý sản phẩm đọc kết quả sau ba ngày làm việc kể từ cuộc đọc kết quả này |
| Trạng thái và nơi lưu | Đóng EXP-023 sau khi người quyết định đã đọc và EXP-024 có người nhận; lưu kế hoạch v1, báo cáo tổng hợp cùng các mã bằng chứng trong hồ sơ EXP-023; giới hạn quyền truy cập dữ liệu gốc |
| Điều kiện xem xét lại | Có kết quả EXP-024 hoặc thay đổi đáng kể đối tượng, hướng dẫn hay phép đo; muốn kiểm chứng bản sửa phải lập phiên bản/lần chạy mới liên kết hồ sơ cũ |

Quy tắc nghiệm thu để đồng nghiệp không phải suy đoán ý nghĩa các trạng thái:

| Given — điều kiện có trước | When — tình huống | Then — xử lý bắt buộc |
|---|---|---|
| Dữ liệu hợp lệ, kế hoạch đã chốt và đủ cửa sổ quan sát | Chỉ số chính đạt nhưng chưa loại trừ mức tăng hỗ trợ đáng lo | Ghi “chưa đáp ứng điều kiện mở rộng”, lưu cả hai khoảng bất định và tạo đầu việc điều tra có chủ sở hữu |
| Lỗi gửi lặp sự kiện làm sai chỉ số hoàn tất | Nhóm chuẩn bị đọc tác động | Ghi “không hợp lệ cho câu hỏi chính”; chặn quyết định hiệu quả, sửa và xác nhận lại phép đo trước lần chạy mới |
| Báo cáo đã xong nhưng người quyết định chưa đọc | Người thực hiện muốn đóng mục | Giữ ở “Chờ phân tích” nếu chưa đọc kết quả; chỉ chuyển qua “Đã đọc kết quả” khi có quyết định và hành động nhận việc |
| Người quyết định đã đọc, kết luận có phạm vi và EXP-024 đã được nhận | Nhóm rà điều kiện đóng EXP-023 | Đóng EXP-023, giữ nguyên kết quả; theo dõi điều tra bằng EXP-024 thay vì kéo dài lần chạy cũ |

**Phân tích thiết kế:** (1) Tách mã giả định, mã thử nghiệm và phiên bản giúp truy nguồn, không sửa lịch sử khi đổi giải pháp. (2) Lưu trạng thái, loại kết quả và quyết định ở ba trường riêng để “đã đóng” không bị hiểu là “giả thuyết đúng”. (3) Ghi cả ước lượng lẫn khoảng bất định của chỉ số bảo vệ giúp không che tác hại sau một kết quả chuyển đổi thuận lợi. (4) Chuyển điều tra sang đầu việc có người nhận và hạn đọc kết quả giữ vòng học hỏi tiếp tục mà không làm sai thời điểm kết thúc thử nghiệm.

**Nhánh ngoại lệ:** Nếu phép đo gửi lặp như EXP-022 tái diễn trong EXP-023, dùng dòng thứ hai của bảng nghiệm thu thay cho kết luận hiệu quả nêu trong hồ sơ minh họa. Giữ dấu vết lần chạy lỗi; việc sửa đo chỉ giải quyết khả năng quan sát, không tự chứng minh H-07 đúng hay sai.

## 10. Nhịp quản trị và trách nhiệm

Không nhất thiết cần thêm nhiều cuộc họp. Có thể gắn việc quản trị backlog vào nhịp lập kế hoạch hiện có, nhưng phải có thời gian đọc kết quả chứ không chỉ duyệt việc mới.

| Nhịp | Nội dung chính | Đầu ra cần có |
|---|---|---|
| Tiếp nhận định kỳ | Gộp đề xuất trùng, làm rõ câu hỏi, loại mục không có quyết định | Danh sách đề xuất có chủ sở hữu |
| Rà ưu tiên | Xem mốc quyết định, bằng chứng mới, phụ thuộc và năng lực | Một nhóm nhỏ mục sẵn sàng có thứ tự |
| Theo dõi khi đang chạy | Kiểm tra an toàn, dữ liệu, tiến độ, thay đổi và chặn | Quyết định tiếp tục, sửa lỗi, dừng hoặc đổi lịch |
| Đọc kết quả | Đối chiếu kế hoạch, xem chất lượng bằng chứng và giới hạn | Kết luận, quyết định, hành động tiếp theo |
| Tổng hợp theo chủ đề | Xem nhiều thử nghiệm nói gì về giả định và chiến lược | Cập nhật kho học hỏi, backlog và roadmap |

Người quản lý sản phẩm thường giữ mối nối giữa câu hỏi, ưu tiên và quyết định. Người phụ trách thử nghiệm chịu trách nhiệm đưa công việc tới kết quả có thể đọc. Thiết kế hoặc nghiên cứu hỗ trợ tuyển mẫu và hiểu hành vi; dữ liệu hỗ trợ đo lường và phân tích; kỹ thuật hỗ trợ triển khai, tính khả thi và hoàn tác. Người có quyền quyết định đầu tư cần được xác định từ trước. Với nhóm nhỏ, một người có thể kiêm nhiều vai trò, nhưng trách nhiệm không được để trống.

### Theo dõi sức khỏe của hệ thống học hỏi

Có thể xem:

- Thời gian từ khi câu hỏi được ưu tiên đến khi có quyết định dùng được.
- Số mục đang chờ phân tích hoặc đang bị chặn và tuổi của chúng.
- Tỷ lệ mục đã đóng có kết luận giới hạn, quyết định và hành động truy vết được.
- Những quyết định quan trọng vẫn đang dựa vào giả định chưa kiểm chứng.
- Các lần nhóm phải làm lại nghiên cứu vì không tìm thấy kết quả cũ.

Các chỉ số này phục vụ phát hiện tắc nghẽn, không phải bảng xếp hạng cá nhân. Đặt mục tiêu “càng nhiều thử nghiệm càng tốt” có thể khiến nhóm chia nhỏ việc vô ích. Đặt mục tiêu tỷ lệ thắng cao có thể khiến nhóm chọn giả thuyết dễ đúng hoặc né kết quả bất lợi. Một thử nghiệm không ủng hộ giải pháp nhưng giúp tránh đầu tư sai vẫn có giá trị.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Backlog chỉ có tên giải pháp, như “làm nhắc việc” | Không rõ đang kiểm tra nhu cầu, giá trị hay khả dụng | Viết lại thành “cần biết nguyên nhân bỏ dở để chọn hướng đầu tư”, rồi gắn giả định và phương pháp phù hợp |
| Mọi ý tưởng đều được kéo vào chạy | Năng lực bị phân tán, ít câu hỏi quan trọng được giải quyết | Rà bất định, tác động và mốc quyết định; khi WIP đầy, hoàn tất mục đang chờ phân tích trước khi mở thêm |
| Ghi tiêu chí thành công sau khi có số liệu | Dễ đổi mục tiêu để tuyên bố thành công | Chốt kế hoạch v1 trước khi chạy; nếu đổi chỉ số, ghi lý do và tách phân tích khám phá, không xóa tiêu chí ban đầu |
| Chỉ lưu kết quả thuận lợi | Kho tri thức có thiên lệch, người mới lặp lại hướng đã thất bại | Bắt buộc điền loại kết quả khi đóng; lưu cả bất lợi, chưa rõ, không hợp lệ và lý do hủy bên cạnh bằng chứng |
| Coi lỗi đo là giả thuyết thất bại | Loại bỏ một hướng mà chưa có bằng chứng đúng | Ghi “không hợp lệ cho câu hỏi chính”, liên kết việc sửa đo và xác nhận lại trước lần chạy cần dữ liệu đó |
| Khái quát từ một phân khúc sang mọi khách hàng | Định vị hoặc roadmap dựa vào phạm vi sai | Đổi “mọi khách hàng cần hướng dẫn” thành kết luận ghi rõ “người tự thiết lập lần đầu trong bối cảnh đã quan sát” |
| Tuyên bố thắng chỉ dựa vào chỉ số chính | Bỏ qua tác hại, chi phí vận hành hoặc mục tiêu dài hạn | Đối chiếu chỉ số bảo vệ; với EXP-023, ghi chưa đủ điều kiện mở rộng dù hoàn tất tăng 6 điểm phần trăm |
| Mở lại thử nghiệm đến khi ra kết quả mong muốn | Tốn nguồn lực và làm sai cách diễn giải | Đóng đúng lần chạy; chỉ mở bản mới khi có câu hỏi, thiết kế và lý do học thêm được ghi, không đổi ngưỡng để hợp thức hóa |
| Hoàn thành nghiên cứu nhưng không có người quyết định | Kiến thức nằm trong báo cáo, roadmap không đổi | Điền người quyết định và hạn đọc ngay trên thẻ; chưa chuyển sang “Đã đọc kết quả” nếu họ chưa đọc |
| Backlog giữ mọi mục mãi mãi | Khó tìm ưu tiên, giả định cũ tiếp tục chi phối | Rà tuổi mục định kỳ; với mục hoãn, ghi lý do và điều kiện mở lại như “khi chọn lại phân khúc này”, không chỉ ghi “để sau” |

## Bài thực hành

Các tình huống dưới đây độc lập; dữ kiện đều giả định và không cộng dồn giữa các bài. Mỗi bài yêu cầu một sản phẩm có thể kiểm tra, theo độ khó từ viết thẻ đến xử lý ngoại lệ và thiết kế vòng học hỏi.

### Bài 1 — Viết lại mục backlog mơ hồ

**Đầu vào:** Một ứng dụng quản lý chi tiêu có mục “khảo sát người dùng về biểu đồ mới”. Đợt phát triển kế tiếp chỉ đủ xây một cải tiến. Qua phản hồi hỗ trợ, nhóm mới biết một số người không tìm được giao dịch cần sửa; chưa biết họ cần biểu đồ hay công cụ tìm kiếm.

**Đầu ra:** Viết một thẻ tối đa tám trường, có quyết định cần hỗ trợ, giả định rủi ro, câu hỏi chính, đối tượng, phương pháp, dấu hiệu quan sát, quy tắc bước tiếp theo và người chịu trách nhiệm. Không coi sở thích về biểu đồ là bằng chứng đã tìm ra nguyên nhân.

### Bài 2 — Chọn ưu tiên theo phụ thuộc và năng lực

**Đầu vào:** Một ứng dụng bán vé cần chọn hướng giảm bỏ dở thanh toán trước cuộc lập kế hoạch sau bốn ngày làm việc. Nhóm chỉ có hai ngày công nghiên cứu và một ngày công dữ liệu, hai vai trò có thể làm song song. Có ba mục: A quan sát người vừa bỏ dở mất hai ngày công nghiên cứu, đọc được kết quả vào cuối ngày thứ hai; B xác nhận phép đo mất một ngày công dữ liệu, là phụ thuộc của mọi phép đo tác động; C so sánh hai giao diện thanh toán cần B và cửa sổ quan sát tối thiểu bảy ngày sau khi bắt đầu. Chưa có kế hoạch mẫu cho C.

**Đầu ra:** Chọn mục làm ngay, mục hoãn và thứ tự phụ thuộc; giải thích vì sao không thể hứa kết quả C trước cuộc lập kế hoạch. Nêu cụ thể quyết định tạm thời mà A và B có thể hỗ trợ, không tự bổ sung cỡ mẫu.

### Bài 3 — Đóng lần chạy có lỗi mà không làm sai kết luận

**Đầu vào:** EXP-052 kiểm tra thông điệp dùng thử. Kế hoạch v1 chọn chỉ số “tài khoản kích hoạt trong ba ngày”. Khi hết cửa sổ, nhóm phát hiện biến thể B tính cả lần kích hoạt lặp, còn A đếm tài khoản duy nhất. Không còn dữ liệu gốc để khôi phục mẫu số và tử số đúng. Trưởng nhóm nói: “B có số đếm cao hơn, đóng là thành công”.

**Đầu ra:** Viết loại kết quả, điều không được kết luận, điều kiện đóng và một hành động tiếp theo có chủ sở hữu, hạn kiểm tra. Phân biệt trạng thái công việc với kết luận về giả thuyết; không giữ mục ở “Đang chạy” vô hạn để chờ số đẹp.

### Bài 4 — Tổng hợp bằng chứng có vẻ mâu thuẫn

**Đầu vào:** EXP-061 quan sát tám người mới tự đăng ký và thấy sáu người nhầm bước mời đồng đội là bắt buộc. EXP-062 phỏng vấn sáu quản trị viên lâu năm do nhân viên thiết lập hộ; không ai kể vấn đề đó. Cả hai bản ghi hợp lệ trong phạm vi tuyển người tương ứng. Nhóm định xóa EXP-061 vì EXP-062 mới hơn.

**Đầu ra:** Viết learning record gồm điều học được, nguồn, phạm vi áp dụng, giới hạn, quyết định cập nhật backlog và điều kiện kiểm chứng lại. Giải thích liệu hai kết quả đã đủ tạo mâu thuẫn hay chưa; đề xuất một câu hỏi kiểm chứng tiếp, không suy tỷ lệ thị trường từ các mẫu này.

### Bài 5 — Biến danh sách việc thành vòng học hỏi

**Tình huống đầu vào**

Một sản phẩm đặt lịch cho nhóm dịch vụ nhỏ muốn tăng số nhóm tạo lịch đầu tiên trong bảy ngày sau đăng ký. Nhóm có năng lực thực hiện hai hoạt động kiểm chứng trong đợt tới. Đang có bốn đề xuất:

- A: Phỏng vấn và quan sát những người vừa bỏ dở quá trình tạo lịch đầu tiên.
- B: Chạy A/B hai câu giới thiệu trên trang chủ.
- C: Làm một buổi hỗ trợ thủ công để người mới tạo lịch; ghi lại bước vướng và công hỗ trợ.
- D: Xây ngay tính năng nhập lịch hàng loạt vì một khách hàng lớn đề nghị.

Nhóm chưa biết nguyên nhân bỏ dở chủ yếu. Trang chủ chưa có mục tiêu ra quyết định về định vị trong đợt này. Phép đo “lịch đầu tiên được tạo” đã có định nghĩa nhưng chưa được kiểm tra tính nhất quán giữa các luồng. Khách hàng lớn dùng một quy trình khác phần lớn người tự đăng ký. Tình huống không cung cấp lưu lượng hay phương sai để lập kế hoạch A/B định lượng.

**Sản phẩm phải nộp**

1. Viết quyết định gần nhất cần được hỗ trợ và hai giả định rủi ro.
2. Chọn hướng ưu tiên cho hai hoạt động, nêu phụ thuộc và điều chưa đủ dữ kiện. Không tự đặt cỡ mẫu cho A/B.
3. Viết thẻ cho hoạt động đầu tiên, gồm câu hỏi, đối tượng, cách quan sát, giới hạn và quy tắc chọn bước tiếp theo.
4. Giả sử nhóm phát hiện lỗi ghi sự kiện ở một luồng. Hãy mô tả cách cập nhật trạng thái và kết quả học hỏi.
5. Viết một kết luận mà nhóm được phép rút ra từ hoạt động hỗ trợ thủ công và một kết luận chưa được phép rút ra.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Một thẻ phù hợp: (1) Quyết định: chọn trở ngại tìm/sửa giao dịch cần giải quyết trong đợt kế tiếp. (2) Giả định: người gặp khó không nhận ra đường tới giao dịch, chứ chưa chắc thiếu biểu đồ. (3) Câu hỏi: họ dừng hoặc đi sai ở bước nào trong lần sửa gần nhất? (4) Đối tượng: người vừa tìm cách sửa giao dịch, có cả trường hợp tìm được và không tìm được. (5) Phương pháp: quan sát thao tác trên luồng hiện tại và hỏi về lần gần nhất, không giới thiệu biểu đồ trước. (6) Dấu hiệu: đường đi, thao tác nhầm, thông tin cần tìm, gợi ý của người điều phối được ghi riêng. (7) Quy tắc: nếu thấy cơ chế vướng rõ, chọn kiểm chứng giải pháp cho cơ chế đó; nếu có nhiều cơ chế, phân nhóm trước khi xây. (8) Chủ sở hữu: người nghiên cứu, quản lý sản phẩm nhận quyết định. Cách này nối nghiên cứu với lựa chọn đầu tư thay vì thu thập lời thích một ý tưởng.

**Bài 2.** Làm A và B song song trong hai ngày đầu; B xong trước nếu không có chặn. Hoãn C: ngay cả nếu B hoàn tất ngày đầu, cửa sổ tối thiểu bảy ngày vẫn vượt mốc quyết định bốn ngày, chưa kể chưa có kế hoạch mẫu. A giúp chọn cơ chế bỏ dở và hướng cần kiểm chứng; B cho biết có sẵn sàng đo tác động hay phải sửa trước. Quyết định tạm thời là chọn hướng điều tra/cải tiến tiếp theo, chưa cam kết giao diện C làm tăng thanh toán. Lý do không chạy đủ mọi mục là bằng chứng phải dùng được đúng lúc, không chỉ bắt đầu sớm.

**Bài 3.** Loại kết quả: “không hợp lệ cho câu hỏi chính” vì hai nhánh dùng đơn vị đếm khác nhau và không thể khôi phục dữ liệu đúng. Không kết luận thông điệp B hiệu quả hoặc giả thuyết sai. Người phụ trách ghi lỗi, phạm vi ảnh hưởng, kế hoạch v1 và giới hạn; người quyết định đọc kết quả, nhận hành động sửa rồi mới đóng EXP-052. Giao phụ trách dữ liệu xác nhận việc đếm tài khoản duy nhất trên cả hai nhánh trong hai ngày làm việc kể từ cuộc đọc; chỉ sau xác nhận mới cân nhắc lần chạy mới có mã/phiên bản liên kết. Đóng công việc lỗi không đồng nghĩa xác nhận giả thuyết; việc sửa đo có hạn giúp không biến “Đang chạy” thành chỗ cất vấn đề.

**Bài 4.** Điều học được: EXP-061 cho thấy một cơ chế hiểu nhầm ở người mới tự thiết lập trong mẫu; EXP-062 mô tả nhóm quản trị viên khác đã có trợ giúp, nên chưa đủ để bác bỏ kết quả trước. Nguồn: giữ cả EXP-061 và EXP-062 cùng cách tuyển; phạm vi: ghi riêng người mới tự làm và người dùng lâu được thiết lập hộ. Giới hạn: khác kinh nghiệm và cách thiết lập, mẫu chủ đích không ước lượng tỷ lệ chung. Quyết định: giữ cả hai hồ sơ, tách giả định theo đối tượng; ưu tiên câu hỏi “hướng dẫn bước tiếp theo có giúp người mới tự thiết lập không?”. Kiểm chứng lại khi đổi phân khúc hoặc cách thiết lập. Đây là tổng hợp có điều kiện, không bỏ bằng chứng chỉ vì nó cũ hơn.

**Bài 5 — Quyết định và hai giả định.**

Chọn trở ngại cần giải quyết trước khi cam kết giải pháp cho người tự đăng ký. Hai giả định có thể là “người mới hiểu được các bước cần làm” và “họ có sẵn dữ liệu hoặc thông tin cần thiết để tạo lịch đầu tiên”. Đây là các giả định cần kiểm tra, chưa phải sự thật đã biết.

**Ưu tiên:** A phù hợp để tìm cơ chế bỏ dở; C có thể là hoạt động tiếp theo nếu được thiết kế theo điều học từ A. Không cần cam kết cứng C trước khi đọc A. Nếu năng lực hai hoạt động không đủ vừa xác nhận phép đo vừa chạy C một cách đáng tin cậy, ưu tiên xử lý phụ thuộc thay vì cố hoàn thành hai kiểm chứng giá trị. B có thể chờ vì chưa gắn với quyết định cấp thiết của đợt này. D là một giải pháp được đề nghị; cần làm rõ vấn đề và phân khúc trước khi coi nó là thử nghiệm hoặc cam kết xây dựng.

**Thẻ A:** Đối tượng phải phù hợp với người tự đăng ký vừa bỏ dở, có sự đa dạng bối cảnh liên quan. Câu hỏi có thể là “ở bước nào họ không thể tiếp tục và điều gì khiến họ dừng?”. Quan sát thao tác và hỏi về lần làm gần nhất; tránh dẫn dắt bằng cách giới thiệu sẵn tính năng nhập hàng loạt. Quy tắc bước tiếp theo có thể là chọn một cơ chế vướng được quan sát rõ để thiết kế kiểm chứng giải pháp, hoặc tiếp tục làm rõ nếu có các nhóm nguyên nhân khác nhau. Không biến số lần đề cập trong mẫu thành ước lượng tỷ lệ cho toàn bộ người dùng.

**Lỗi ghi sự kiện:** Ghi loại lỗi, luồng bị ảnh hưởng, thời điểm và chủ sửa. Những phân tích phụ thuộc sự kiện lỗi chưa thể kết luận hiệu quả. Lưu kết quả xác nhận phép đo riêng với kết luận về nhu cầu; xác nhận lại sau khi sửa rồi mới chạy phép so sánh cần phép đo đó. Không ghi “tính năng không hiệu quả” chỉ vì dữ liệu chưa dùng được.

**Kết luận từ hỗ trợ thủ công:** Có thể mô tả bước người được hỗ trợ bị vướng, loại trợ giúp cần thiết và công vận hành thực tế trong bối cảnh đó. Chưa được khẳng định rằng tự động hóa hỗ trợ sẽ tạo mức tăng tương tự, hoặc rằng mọi nhóm đều cần cùng một giải pháp. Sự hiện diện của người hỗ trợ và cách tuyển có thể ảnh hưởng kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một danh sách tính năng dù được xếp ưu tiên vẫn chưa phải experiment backlog?
2. “Đã đóng”, “chưa đủ bằng chứng” và “chưa đầu tư thêm” có thể cùng đúng với một mục không? Giải thích bằng ba loại trường cần lưu.
3. Vì sao chỉ số chính thuận lợi chưa đủ để cho phép mở rộng nếu chỉ số bảo vệ còn bất định?
4. Nếu báo cáo đã viết xong nhưng người quyết định chưa đọc, mục thử nghiệm còn thiếu bước nào trước khi đóng?
5. Đếm một báo cáo định tính được trích lại trong ba tài liệu là ba nguồn xác nhận độc lập có đúng không? Vì sao?
6. Khi mọi mục đang chờ phân tích, tăng số phép thử bắt đầu có chắc làm nhóm học nhanh hơn không? Nên kiểm tra năng lực nào trước?

<details>
<summary>Mở gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa đủ.** Danh sách tính năng quản lý thứ có thể xây; experiment backlog quản lý câu hỏi và phép kiểm chứng phục vụ một quyết định. Cần thêm giả định, thiết kế tạo bằng chứng và quy tắc chọn hành động, không chỉ đổi tên cột.
2. **Có.** “Đã đóng” là trạng thái công việc; “chưa đủ bằng chứng” là loại kết quả; “chưa đầu tư thêm” là quyết định, có thể do chi phí học tiếp lớn hơn giá trị quyết định. Lưu riêng ba trường tránh đánh đồng dừng đầu tư với giả thuyết bị bác bỏ.
3. **Vì lợi ích và điều kiện an toàn là hai phần của quy tắc tổng thể.** Không thấy tác hại rõ chưa loại trừ tác hại đáng lo nếu khoảng bất định còn rộng; phải giữ giới hạn đó trong quyết định thay vì gọi là an toàn.
4. **Thiếu bước đọc kết quả, ghi quyết định hoặc lý do chưa quyết định và giao hành động tiếp theo.** Báo cáo tồn tại không bảo đảm đã ảnh hưởng tới đầu tư; người nhận và mốc xử lý giúp đóng vòng học hỏi.
5. **Không.** Cả ba tài liệu vẫn dựa vào cùng quan sát gốc nên không tăng số nguồn bằng chứng độc lập. Truy về mã thử nghiệm gốc giúp tránh phóng đại mức tin cậy.
6. **Không chắc và thường làm hàng chờ dài thêm trong tình huống này.** Kiểm tra năng lực phân tích, người đọc kết quả và giới hạn WIP; ưu tiên giải quyết tắc nghẽn để có quyết định dùng được, không tối ưu số phép thử đã khởi động.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mục ưu tiên có một câu hỏi chính, giả định liên quan và quyết định cụ thể có thể thay đổi theo bằng chứng.
- [ ] Đối tượng, cách tuyển hoặc phân nhóm và phạm vi áp dụng được ghi đủ để người khác phân biệt các phân khúc.
- [ ] Mã mục, chủ sở hữu, phiên bản và người có quyền quyết định không để trống trước khi vào “Sẵn sàng”.
- [ ] Phương pháp trả lời được câu hỏi; chỉ số có đơn vị, mẫu số và cửa sổ quan sát nhất quán khi cần so sánh.
- [ ] Quy tắc quyết định, chỉ số bảo vệ và điều kiện dừng đã chốt trước khi xem kết quả; thay đổi được lưu riêng có lý do.
- [ ] Phụ thuộc phép đo đã được xác nhận; mục bị chặn có nguyên nhân, người tháo chặn và mốc xem lại.
- [ ] Số việc đang chạy và chờ phân tích không vượt giới hạn năng lực nhóm đã thống nhất; hạn đọc kết quả phù hợp mốc quyết định.
- [ ] Báo cáo tách quan sát, chất lượng bằng chứng, diễn giải, kết luận có phạm vi và quyết định; không đổi tương quan thành nhân quả.
- [ ] Kết quả bất lợi, chưa rõ, không hợp lệ và hủy đều được lưu; không dùng lỗi đo để kết luận giả thuyết đúng hoặc sai.
- [ ] Mục chỉ được đóng khi người quyết định đã đọc, kết luận/giới hạn được lưu và hành động tiếp theo có người nhận cùng hạn xử lý.
- [ ] Tóm tắt học hỏi dẫn về hồ sơ gốc, giữ bằng chứng trái chiều và điều kiện cần kiểm chứng lại; dữ liệu cá nhân được giới hạn truy cập và lưu theo thỏa thuận.

## Tổng kết và kết nối thực hành

Một experiment backlog hữu ích phải trả lời được: nhóm đang giảm bất định nào, để quyết định điều gì, bằng bằng chứng nào và trước thời điểm nào. Sau mỗi lần chạy, phải biết điều gì đã được quan sát, điều gì có thể suy ra, điều gì còn chưa biết và ai sẽ làm gì tiếp theo.

Hãy giữ ba nguyên tắc khi vận hành: ưu tiên câu hỏi có thể thay đổi quyết định; lưu kết quả trung thực cùng giới hạn của nó; và đóng vòng học hỏi bằng hành động truy vết được. Khi đó, backlog mới giúp định vị, ưu tiên tính năng, lập lộ trình và tổ chức ra mắt dựa trên điều đã học thay vì chỉ dựa trên số lượng hoạt động đã làm.

## Tài liệu tham khảo

- [Strategyzer — Validate Your Ideas with the Test Card](https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card): Tra cứu cách ghi giả thuyết, phép thử, phép đo và ngưỡng trước khi tạo bằng chứng.
- [Strategyzer — Capture Customer Insights and Actions with the Learning Card](https://www.strategyzer.com/library/capture-customer-insights-and-actions-with-the-learning-card): Tra cứu cách tách quan sát, điều học được và hành động sau phép kiểm chứng.
- [Microsoft Research — Three Key Checklists and Remedies for Trustworthy Analysis of Online Controlled Experiments at Scale](https://www.microsoft.com/en-us/research/publication/three-key-checklists-and-remedies-for-trustworthy-analysis-of-online-controlled-experiments-at-scale/): Tra cứu kiểm tra chất lượng thiết kế, dữ liệu và phân tích để kết quả thử nghiệm đủ tin cậy cho quyết định.
- [Kanban Guides — The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): Tra cứu định nghĩa luồng công việc, kiểm soát WIP và các chính sách chuyển trạng thái khi vận hành backlog.
