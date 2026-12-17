# Lựa chọn mức mô hình hóa phù hợp với giao tiếp hoặc thực thi

Một nhóm muốn dùng DMN để thống nhất cách chọn cấp duyệt. Người bảo trợ cần hiểu phạm vi và trách nhiệm; chuyên gia nghiệp vụ cần kiểm tra đúng 20 triệu đồng thuộc cấp nào; nhóm triển khai cần kiểu dữ liệu, biểu thức và cách nhận kết quả lỗi. Nếu chỉ gửi một sơ đồ tổng quan cho cả ba, người triển khai phải đoán. Nếu yêu cầu mọi người đọc một mô hình đầy biểu thức ngay từ đầu, những câu hỏi nghiệp vụ quan trọng có thể bị chìm.

BA cần lựa chọn **mức mô tả đủ để người sử dụng tài liệu thực hiện quyết định hoặc nhiệm vụ đang cần**. Một bản giao tiếp có thể có giá trị mà chưa chạy được. Một mô hình chạy được cũng chưa chứng minh đã đúng chính sách, tích hợp đúng hoặc sẵn sàng vận hành. Bài học hướng dẫn lựa chọn, liên kết và nâng mức mô tả khi mục đích thay đổi.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Chọn mức mô tả theo người sử dụng, câu hỏi cần giải quyết và cách dùng kết quả.
- Phân biệt lớp yêu cầu quyết định với lớp logic quyết định, mức chi tiết với khả năng thực thi.
- Hiểu vai trò của DMN Conformance Level 1, 2, 3 mà không coi đó là ba hạng chất lượng của tài liệu BA.
- Xác định đầu ra và tiêu chí hoàn tất cho bản giao tiếp, đặc tả logic và mô hình thực thi.
- Chuyển cùng một tình huống nghiệp vụ qua các cách thể hiện mà không làm đổi nghĩa.
- Nhận biết lúc nào cần bổ sung hợp đồng dữ liệu, kiểm chứng, quản lý phiên bản và cách tích hợp với quy trình.

Bài sử dụng dữ liệu giả lập về phiếu cần duyệt. Các quy tắc tiền, chứng từ và cấp được cung cấp sẽ giữ nguyên. Những mã quyết định, cấu trúc đầu ra, cách phân chia hồ sơ và tiêu chí kỹ thuật nêu dưới đây là **đề xuất học tập**, cần được các vai trò liên quan xác nhận khi dùng thực tế. Bài không tạo hoặc triển khai một tệp DMN trên hệ thống.

## 2. “Mức mô hình hóa” có thể đang nói tới ba điều khác nhau

### 2.1. Lớp nội dung của mô hình

DMN phân biệt **yêu cầu quyết định** — cấu trúc những quyết định và phụ thuộc cần có — với **logic quyết định** — cách đầu vào tạo ra kết quả. Hai lớp có thể được dùng theo nhu cầu mô hình hóa; không phải cứ vẽ sơ đồ xong là phải tự động hóa. [OMG — DMN 1.5, mục 5.3 và 7](https://www.omg.org/spec/DMN/1.5/PDF).

| Lớp | Câu hỏi | Ví dụ phiếu |
|---|---|---|
| Yêu cầu quyết định | Cần quyết định điều gì, thông tin/tri thức/căn cứ nào? | Chọn cấp cần tiền và kết quả điều kiện; dựa trên quy tắc phân cấp |
| Logic quyết định | Với đầu vào cụ thể, kết quả được xác định thế nào? | Đủ điều kiện, dưới 20 triệu → trưởng bộ phận; từ 20 triệu → giám đốc |

Một DRD chi tiết về phụ thuộc vẫn có thể chưa nói cách xử lý tiền lẻ. Một bảng logic hai dòng vẫn có thể thiếu phạm vi rằng chỉ áp dụng sau tiền hợp lệ và chứng từ đủ. Mỗi lớp giải quyết một phần câu hỏi.

### 2.2. Độ chi tiết phục vụ người đọc

Độ chi tiết gồm cách chia nhỏ quyết định, mức rõ của thuật ngữ, điều kiện, đầu vào/đầu ra, ngoại lệ, ví dụ và bằng chứng. Có thể viết logic rất chính xác bằng lời cho người xử lý thủ công; không có mã thực thi không đồng nghĩa được phép viết mơ hồ.

Ngược lại, đưa toàn bộ biến kỹ thuật lên một hình dùng để thảo luận phạm vi có thể làm người đọc khó nhận ra câu hỏi chính. Có thể dùng nhiều góc nhìn liên kết tới cùng mã quyết định, thay vì một hình chứa mọi thứ hoặc nhiều bản logic độc lập.

### 2.3. Khả năng diễn giải và thực thi của công cụ

Một công cụ cần hiểu cấu trúc, ngôn ngữ biểu thức và kiểu dữ liệu để đánh giá mô hình. Đây là câu hỏi khác với tài liệu có dễ đọc không hoặc đúng chính sách không.

Không tự gắn các nhãn “cấp 1, cấp 2, cấp 3” cho ba bản tài liệu rồi cho rằng chúng là mức tuân thủ DMN chính thức. Khi nói mức tuân thủ, cần nêu phiên bản chuẩn và yêu cầu đối với phần mềm. Khi nói mức mô tả, cần nêu mục đích và tiêu chí hoàn tất của hồ sơ.

## 3. Hiểu mức tuân thủ DMN mà không nhầm với tiến độ dự án

Bài tham chiếu **DMN 1.5** để giải thích khái niệm, không khẳng định đây là phiên bản mới nhất hoặc mọi công cụ đều hỗ trợ như nhau.

Theo DMN 1.5, mức 1 bao gồm yêu cầu quyết định, logic và bảng nhưng không bắt buộc công cụ diễn giải biểu thức; mức 2 bổ sung diễn giải S-FEEL; mức 3 hỗ trợ FEEL đầy đủ theo phần tương ứng của chuẩn. Mức 1 không cấm mọi khả năng diễn giải: nếu công cụ có diễn giải, vẫn phải phù hợp ngữ nghĩa áp dụng. [OMG — DMN 1.5, mục 2.1](https://www.omg.org/spec/DMN/1.5/PDF).

| Mức tuân thủ phần mềm | Ý nghĩa khi lựa chọn cách dùng | Điều không tự suy ra |
|---|---|---|
| Conformance Level 1 | Có cơ sở cho mô hình/ký pháp/logic và bảng; không dựa vào nhãn này để mặc định đã có khả năng đánh giá biểu thức cần dùng | Không phải chỉ được vẽ DRD hoặc không cần bảng/logic |
| Conformance Level 2 | Xem khả năng diễn giải S-FEEL trong phạm vi chuẩn và mô hình cần thực thi | Không tự bảo đảm mọi biểu thức FEEL phức tạp đều được hỗ trợ |
| Conformance Level 3 | Xem khả năng hỗ trợ FEEL theo chuẩn; phù hợp khi logic cần các cấu trúc tương ứng | Không tự bảo đảm chính sách đúng, dữ liệu đáng tin hoặc mọi tích hợp tương thích |

Tài liệu Red Hat cũng trình bày các mức tuân thủ theo khả năng hỗ trợ của triển khai phần mềm. Cần kiểm tra riêng phiên bản chuẩn, tính năng và môi trường sử dụng thực tế; không suy từ chữ “DMN” trên một công cụ rằng mô hình bất kỳ đều chạy được. [Red Hat — DMN conformance levels](https://docs.redhat.com/en/documentation/red_hat_decision_manager/7.12/html/developing_decision_services_in_red_hat_decision_manager/dmn-con_dmn-models).

Các mức đó không phải số điểm trưởng thành của BA. Một bản logic bằng lời rõ, có nguồn và ca ranh giới có thể phù hợp hoàn toàn với mục đích hướng dẫn người xử lý. Một mô hình FEEL chạy được nhưng áp ngưỡng sai vẫn là logic sai nghiệp vụ.

Không cần chọn mức công cụ cao nhất chỉ để cảm thấy đủ. Cần xác định cấu trúc, biểu thức và cách trao đổi mà bài toán thực sự cần, rồi kiểm chứng trên công cụ đích. Mức hỗ trợ không thay thế lựa chọn thiết kế.

## 4. Ba dạng đầu ra để lựa chọn trong bài

Các nhãn A, B, C sau là **cách tổ chức công việc đề xuất**, không phải ba mức tuân thủ trong chuẩn:

| Dạng đầu ra | Mục đích | Nội dung chủ yếu | Tiêu chí hoàn tất theo mục đích |
|---|---|---|---|
| A — Bản giao tiếp về quyết định | Thống nhất câu hỏi, phạm vi, nguồn và ranh giới trách nhiệm | Tên/câu hỏi quyết định, phụ thuộc chính, nguồn, vài ca đại diện và điểm chưa rõ | Người đọc xác nhận đang bàn đúng quyết định, biết kết quả dùng để làm gì và phần nào chưa được quyết định |
| B — Đặc tả logic để kiểm chứng | Cho chuyên gia đối chiếu đầy đủ quy tắc và người triển khai không phải đoán nghĩa | Miền đầu vào, thuật ngữ, logic/bảng, ranh giới, chưa biết, nguồn, ca mong đợi, liên kết quy trình | Tập điều kiện trong phạm vi có cách hiểu rõ; mâu thuẫn/khoảng trống quan trọng được giải quyết hoặc ghi đúng trạng thái |
| C — Mô hình thực thi trên công cụ đích | Đánh giá tự động logic đã xác định | Mô hình hợp lệ, kiểu, biểu thức được hỗ trợ, phụ thuộc/lời gọi, hợp đồng và kết quả chạy ca | Đánh giá được theo hợp đồng trên môi trường đã nêu; kết quả khớp kỳ vọng và ghi rõ giới hạn |

Ba dạng có thể cùng tồn tại. Không phải mọi phần đều phải đi qua từng dạng theo một quy trình cứng. Một quyết định đơn giản đã rõ có thể bắt đầu bằng bảng đủ nghĩa; một miền chưa thống nhất có thể cần bản A trước khi đầu tư thực thi. Mô hình C vẫn cần góc nhìn để người nghiệp vụ kiểm tra, không thay thế việc giao tiếp bằng tệp kỹ thuật khó đọc.

**Sẵn sàng tích hợp/vận hành** là tập điều kiện bổ sung của giải pháp: điều phối quy trình, nguồn dữ liệu, quyền, gửi lại, dấu vết, hỗ trợ và chuyển đổi. Nó không phải một mức tuân thủ DMN thứ tư. Không tuyên bố đã sẵn sàng chỉ vì công cụ chấp nhận tệp mô hình.

## 5. Chọn dạng đầu ra từ quyết định người đọc cần thực hiện

### 5.1. Năm câu hỏi lựa chọn

1. **Ai sử dụng?** Người bảo trợ, chuyên gia quy tắc, người xử lý, người xây dựng hay người vận hành cần thông tin khác nhau.
2. **Họ dùng để làm gì?** Thống nhất phạm vi, xác nhận điều kiện, áp dụng thủ công, xây dựng, tự động đánh giá hay tìm lỗi?
3. **Nếu thiếu chi tiết, hậu quả là gì?** Có khiến đoán sai cấp, bỏ điều kiện, dùng sai phiên bản hoặc hành động vượt quyền không?
4. **Thông tin đã chắc đến đâu?** Chính sách, dữ liệu, nguồn và ngoại lệ đã được xác nhận hay còn giả định?
5. **Cần bằng chứng nào ở bước này?** Hiểu thống nhất, ca mong đợi, kết quả thực thi hay dữ liệu vận hành?

Trả lời năm câu hỏi giúp chọn nội dung cần bổ sung. “Để đội kỹ thuật dùng” vẫn quá rộng: họ đang ước lượng, tạo bản thử hay tích hợp vào luồng thật? “Để giao tiếp” cũng chưa đủ: trao đổi phạm vi chỉ cần ít chi tiết hơn hướng dẫn người xử lý áp dụng một quy tắc phức tạp.

### 5.2. Bảng chọn theo tình huống

| Tình huống | Đầu ra phù hợp ban đầu | Phần cần giữ dù còn ở mức sớm |
|---|---|---|
| Họp thống nhất phạm vi chọn cấp | A, thêm bảng rất ngắn nếu cần giải thích ngưỡng | Tách chọn cấp khỏi duyệt cuối; giữ điều kiện tiền/chứng từ |
| Chuyên gia xác nhận đúng ngưỡng và thiếu chứng từ | B | Ca tiền sai, thiếu/chưa rõ/đủ chứng từ, đúng 20 triệu và ý nghĩa kết quả |
| Người vận hành dùng hướng dẫn để xử lý thật | B đủ chính xác cho nhiệm vụ, cùng quy trình/quyền liên quan | Không dùng một hình tổng quan thay quy tắc áp dụng |
| Nhóm tạo bản thử đánh giá tự động | C trong phạm vi đã chốt, liên kết B | Hợp đồng, đầu vào không hợp lệ, kết quả ngoài miền, công cụ/phiên bản và ca |
| Đưa kết quả tự động vào hàng chờ có người nhận | C cùng hồ sơ tích hợp/vận hành | Bằng chứng đúng thứ tự, đúng quyền, tác động thực tế và phục hồi |
| Kiểm tra một sự việc quá khứ | Góc nhìn logic + phiên bản/đầu vào/kết quả thực tế | Quy tắc hiện tại không thay lịch sử đã xảy ra |

Một dòng trong bảng không tự cấp quyền triển khai hay xử lý nghiệp vụ. Nó chỉ chỉ ra loại hồ sơ cần để người có trách nhiệm làm việc tiếp theo.

### 5.3. Khi nào nên dừng bổ sung chi tiết?

Có thể dừng ở dạng đã chọn khi nó đủ cho nhiệm vụ đang xét, không còn bất định quan trọng bị giấu và những phần chưa rõ có người/việc tiếp nhận. Ví dụ cuộc họp phạm vi không cần quyết định ngay mã kỹ thuật đầu ra; nhưng không thể dừng với câu “phiếu lớn đi giám đốc” nếu người đọc cần xác nhận ngưỡng 20 triệu.

Nếu một chi tiết chỉ mô tả công cụ mà không giúp người đọc hiện tại quyết định, đưa nó vào góc nhìn riêng. Nếu chi tiết ảnh hưởng kết quả hoặc quyền, không lược bỏ khỏi đặc tả đang dùng để áp dụng. Mục đích là đủ rõ theo cách dùng, không phải ngắn bằng mọi giá hoặc nhiều biểu thức nhất có thể.

## 6. Tình huống dùng chung cho ba cách thể hiện

Dữ kiện giả lập:

1. **Kiểm tra tiền phải là số nguyên dương trước tiên.**
2. Tiền hợp lệ nhưng **thiếu chứng từ thì trả bổ sung trước khi chọn cấp**.
3. Với phiếu hợp lệ và đủ chứng từ, **dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc**.
4. Đo chờ và sai cấp.

Tiền 0, âm hoặc có phần lẻ không hợp lệ; không tự làm tròn để cho qua. Đúng 20 triệu thuộc giám đốc. Chứng từ “đủ” cần kết quả xác nhận theo tiêu chuẩn, không chỉ có tệp. Chưa xác định chứng từ không được mặc định đủ.

Các nội dung chưa được cho gồm tiêu chuẩn chi tiết từng loại chứng từ, chính sách phân công cá nhân/ủy quyền, quyết định chấp thuận hay từ chối cuối, thanh toán/hủy và cách xử lý phiếu đổi dữ liệu trong lúc đang dở. Khi phạm vi cần tới chúng, ghi câu hỏi và vai trò có quyền xác nhận. Không tự thêm một ngoại lệ để hoàn thiện bảng.

Ba cách thể hiện dưới đây cùng trả lời câu hỏi phân cấp. Chúng không trao quyền tự chấp thuận cho hệ thống và không thay quy tắc thứ tự.

## 7. Dạng A: bản giao tiếp để thống nhất quyết định

### 7.1. Một thẻ quyết định ngắn

```text
Mã: QD-CAP
Câu hỏi: Phiếu đủ điều kiện thuộc cấp nào?
Kết quả: Trưởng bộ phận hoặc giám đốc.
Điều kiện nền: Tiền đã nguyên dương; chứng từ đã xác nhận đủ.
Logic chính: Dưới 20 triệu → trưởng bộ phận; từ 20 triệu → giám đốc.
Nơi dùng: Bước chọn cấp sau khi qua kiểm tra tiền và chứng từ.
Không quyết định: Cá nhân cụ thể nhận phiếu, chấp thuận cuối, thanh toán.
Căn cứ: Quy tắc của tình huống; chủ chính sách thực tế cần được xác định.
Điểm còn mở: Cách xác nhận chứng từ; phân công người; xử lý khi dữ liệu đổi.
Ca minh họa: 19.999.999 đồng/đủ → trưởng bộ phận;
             20.000.000 đồng/đủ → giám đốc;
             25.000.000 đồng/thiếu → trả bổ sung, chưa chọn cấp.
```

Người bảo trợ có thể dùng thẻ để xác nhận dự án đang mô hình hóa **cấp mục tiêu**, không phải tự động phê duyệt mọi phiếu. Chuyên gia thấy ngay ranh giới. Người triển khai biết những phần chưa được quyết định nhưng chưa có đủ chi tiết để tạo hệ thống thực thi.

### 7.2. Góc nhìn phụ thuộc vừa đủ

```mermaid
flowchart BT
    A([Số tiền]) --> D[QD-CAP: Cấp mục tiêu]
    B([Kết quả đủ điều kiện của phiên bản phiếu]) --> D
    S[Quy tắc phân cấp của tình huống] -. căn cứ .-> D
```

Hình này là minh họa khái niệm bằng Mermaid, không dùng đầy đủ ký hiệu DRD chuẩn và chưa phải mô hình DMN chạy được. Nó cho thấy điều cần biết và nguồn căn cứ; không mô tả thứ tự hoạt động xác minh chứng từ hoặc việc giao phiếu cho ai.

Nếu dùng hình trong một buổi trao đổi, cần kèm thẻ hoặc cách truy cập mô tả điều kiện nền. Chỉ một nút “Cấp mục tiêu” cùng dữ liệu tiền không đủ để người đọc biết trường hợp thiếu chứng từ chưa được chọn cấp.

### 7.3. Bản A hoàn tất khi nào?

Trong mục đích thống nhất phạm vi, cần người liên quan hiểu được câu hỏi, đầu ra, nơi dùng, điều không quyết định và những điểm còn mở. Kết quả này có thể giúp chọn phần cần nghiên cứu tiếp, chưa chứng minh mọi quy tắc đã đầy đủ hoặc thực thi được.

Nếu sau cuộc họp vẫn có người hiểu “giám đốc” là đã chấp thuận cuối, bản A chưa đạt mục đích giao tiếp dù sơ đồ nhìn rõ. Cần sửa cách đặt tên hoặc ví dụ. Không nhất thiết bổ sung XML để giải quyết một hiểu nhầm về nghĩa.

## 8. Dạng B: đặc tả logic để nghiệp vụ kiểm chứng

### 8.1. Từ thẻ ngắn tới hợp đồng nghĩa

Ở dạng B, cần cụ thể hóa đầu vào, trạng thái và điều kiện kết quả. Ví dụ đề xuất:

| Khái niệm | Nghĩa trong phạm vi | Câu hỏi cần giữ |
|---|---|---|
| Giá trị tiền | Số tiền theo đơn vị đồng, có thể kiểm tra nguyên dương | Chuỗi chưa diễn giải không tự thành số 0 hoặc số hợp lệ |
| Kết quả tiền | Hợp lệ/không hợp lệ/chưa xác định | Phải có điều kiện tính nguyên và tính dương, không chỉ kiểu số |
| Kết quả chứng từ | Đủ/thiếu/chưa xác định/chưa xét | Kết quả phải thuộc đúng phiên bản và nguồn xác nhận |
| Đủ điều kiện chọn cấp | Tiền hợp lệ và chứng từ đã đủ trên phiên bản đang xét | Không đồng nghĩa đã được chấp thuận |
| Cấp mục tiêu | Cấp phải chọn theo ngưỡng khi đủ điều kiện | Không phải cá nhân đã nhận hoặc cấp thực tế chắc chắn đúng |
| Chưa chọn cấp | Chưa đáp ứng điều kiện cho quyết định phân cấp | Không tự là bị từ chối/hủy vĩnh viễn |

Tên trạng thái là đề xuất học tập. Cần chủ nghiệp vụ xác nhận ý nghĩa và hành vi, đặc biệt khi dữ liệu chưa rõ. Thêm một trạng thái không tự giải quyết ai nhận việc làm rõ.

### 8.2. Bảng logic đầy đủ theo phạm vi tiếp nhận

Bảng dưới là **đặc tả bằng lời**, chưa phải bảng DMN thực thi. “Không xét” nghĩa chưa dùng kết quả chứng từ để đi tiếp khi tiền chưa qua kiểm tra.

| Điều kiện tiền | Chứng từ sau khi tiền hợp lệ | Kết quả/hành vi nghiệp vụ | Có chọn cấp không? |
|---|---|---|---|
| Không nguyên dương | Không xét | Xử lý lỗi tiền trước | Chưa |
| Chưa xác định | Không xét | Làm rõ dữ liệu tiền | Chưa |
| Hợp lệ | Thiếu | Trả bổ sung trước chọn cấp | Chưa |
| Hợp lệ | Chưa xác định/chưa có kết quả đủ | Xác minh theo cơ chế cần được chốt | Chưa |
| Hợp lệ, tiền < 20.000.000 | Đã xác nhận đủ | Cấp mục tiêu trưởng bộ phận | Có |
| Hợp lệ, tiền ≥ 20.000.000 | Đã xác nhận đủ | Cấp mục tiêu giám đốc | Có |

Bảng không nói hệ thống tự đọc tệp để chứng minh đủ. Nếu chưa có tiêu chuẩn, cần ghi đó là điều kiện còn mở để xác định tính đầy đủ; không để người triển khai tự hiểu “có ít nhất một tệp” là đủ.

Không dùng nhánh “các trường hợp còn lại → giám đốc”. Nhánh đó có thể nuốt tiền sai hoặc chứng từ chưa rõ. Không dùng “≤ 20 triệu → trưởng bộ phận” để dễ viết; đúng ngưỡng phải giám đốc. Bỏ sót đúng 20 triệu cũng không được giải quyết bằng thứ tự dòng.

### 8.3. Quy trình và logic cần liên kết

DMN làm rõ cách kết luận, còn trình tự hoạt động cần được điều phối tương ứng. OMG xác định DMN có thể dùng cùng BPMN; các mô hình hỗ trợ những góc nhìn bổ sung. [OMG — Decision Model and Notation](https://www.omg.org/dmn/).

Với tình huống, cần chỉ ra:

```text
Kiểm tra tiền
  → chỉ khi hợp lệ mới đi sang xác minh chứng từ
  → thiếu thì trả bổ sung trước chọn cấp
  → đủ mới thực hiện quyết định cấp mục tiêu
  → bàn giao đúng cấp theo chính sách phân công đã xác nhận.
```

Một DRD có mũi tên kết quả tiền và kết quả chứng từ vào quyết định không tự bảo đảm hoạt động xác minh theo đúng thứ tự. Nếu nhóm muốn đóng gói nhiều quyết định trong một lần gọi, phải làm rõ logic lấy dữ liệu, điều kiện đánh giá và bằng chứng giữ thứ tự. Sơ đồ phụ thuộc không thay việc đó.

### 8.4. Ca nghiệp vụ dùng chung cho các mức

| Mã ca | Tiền (đồng) | Chứng từ | Kết quả mong đợi trong luồng |
|---|---:|---|---|
| T-01 | 0 | Chưa xét | Không hợp lệ về tiền, chưa xét chứng từ/chọn cấp |
| T-02 | -1 | Chưa xét | Không hợp lệ về tiền |
| T-03 | 1.000,5 | Chưa xét | Không nguyên, không làm tròn để cho qua |
| T-04 | 1 | Thiếu | Tiền hợp lệ, trả bổ sung trước chọn cấp |
| T-05 | 19.999.999 | Đủ, đã xác nhận | Trưởng bộ phận |
| T-06 | 20.000.000 | Đủ, đã xác nhận | Giám đốc |
| T-07 | 25.000.000 | Thiếu | Trả bổ sung, chưa chọn cấp |
| T-08 | 10.000.000 | Chưa xác định | Làm rõ chứng từ theo cơ chế được chốt, chưa chọn cấp |

Những ca này có thể được đọc trong họp nghiệp vụ trước khi có công cụ. Sau đó cùng mã ca giúp đối chiếu biểu thức thực thi. Việc không cần máy chạy ở dạng B không cho phép bỏ ca T-03 hoặc T-07 vì chúng làm rõ điều kiện quan trọng.

Có thể bổ sung ca sau khi dữ liệu thay đổi, sai quyền, thiếu người nhận hoặc gửi lại. Kết quả mong đợi của phần chưa có chính sách phải được xác nhận trước; không tự hoàn thiện bằng một mặc định thuận cho triển khai.

### 8.5. Bản B hoàn tất tới đâu?

Bản B cần đủ để chuyên gia đối chiếu kết quả trong phạm vi và người xây dựng biết điều kiện chưa được giải quyết. Điều kiện quan trọng còn mơ hồ phải có trạng thái/câu hỏi rõ, không ghi “đã chốt” cho toàn bộ.

Nếu dùng B làm hướng dẫn xử lý thật, mức rõ phải đủ cho nhiệm vụ đó, kể cả việc bổ sung, làm rõ và quyền liên quan. Nếu chỉ dùng B để ước lượng một phần logic, có thể giữ những câu hỏi còn mở và ảnh hưởng tới ước lượng; không dùng cùng hồ sơ chưa hoàn tất để khẳng định đã đủ cho vận hành.

## 9. Dạng C: mô hình thực thi trên công cụ đích

### 9.1. Chốt phần nào thực sự sẽ chạy

Phương án minh họa chọn thực thi tự động **quyết định cấp mục tiêu**, sau điều kiện tiền/chứng từ. Không mặc định tự động hóa toàn bộ xác minh chứng từ hoặc quyết định duyệt cuối.

Một hợp đồng đề xuất:

```text
Mã quyết định: QD-CAP.
Đầu vào của logic ngưỡng: amount, kiểu số, đơn vị đồng.
Tiền đề áp dụng: amount đã được kiểm tra nguyên dương;
                chứng từ đã xác nhận đủ trên cùng phiên bản phiếu.
Đầu ra: một mã cấp trong {TRUONG_BO_PHAN, GIAM_DOC}.
Ánh xạ hiển thị: hai mã tương ứng trưởng bộ phận, giám đốc.
Không có nghĩa: đã phân công, đã nhận việc, đã chấp thuận.
Ngoài hợp đồng: phải được phát hiện/xử lý theo thiết kế đã chốt;
               không tự trả một cấp mặc định hợp lệ.
```

Chỉ ghi tiền đề ở tài liệu chưa bảo đảm mọi đường gọi đều giữ. Cần xác định kiểm soát ở đâu, ai sở hữu và cách chứng minh một đường tích hợp hoặc lời gọi trực tiếp không bỏ điều kiện. Nếu quyết định chạy chỉ nhận amount, kết quả chứng từ không tự xuất hiện trong công cụ; phần gọi và kiểm soát tiền đề phải được đặc tả riêng.

Có thể chọn giao diện khác nhận cả trạng thái và tiền rồi trả kết quả có cấu trúc khi chưa đủ điều kiện. Nếu chọn cách đó, cần mô tả kiểu trạng thái, kết quả chưa chọn cấp, biểu thức và hành vi nơi gọi; không coi đây là thay đổi nhỏ không ảnh hưởng hợp đồng.

### 9.2. Chuẩn hóa cách biểu diễn mà không đổi nghĩa

| Ở bản nghiệp vụ | Khi đặc tả thực thi cần chốt |
|---|---|
| 20.000.000 đồng | Giá trị số 20000000 theo đơn vị đồng; dấu chấm trong văn bản là phân cách hàng nghìn, không truyền thành một chuỗi chưa diễn giải |
| Số nguyên dương | Điều kiện miền; một kiểu number chung không tự bảo đảm nguyên hoặc dương |
| Chứng từ đủ | Trạng thái có nguồn/phiên bản; không lấy có tệp hoặc null làm đủ |
| Giám đốc | Mã đầu ra và nghĩa hiển thị; chưa phải tên tài khoản |
| Không chọn cấp | Kết quả nghiệp vụ hoặc phản hồi ngoài hợp đồng được thiết kế rõ; không nhầm với cấp thấp nhất |
| Đúng một cấp | Cách hiểu số dòng phù hợp và cấu trúc đầu ra; không tự dùng thứ tự dòng để che mâu thuẫn |

Nếu giao diện cho người dùng nhập “20 triệu”, cần quy ước diễn giải trước khi logic ngưỡng nhận số. Không âm thầm làm tròn 19.999.999,5 để chuyển qua miền nguyên dương. Dữ liệu đã chuẩn hóa vẫn cần dấu vết thích hợp nếu muốn giải thích một sự việc.

### 9.3. Ví dụ ô biểu thức có thể dành cho công cụ

Sau khi đã bảo đảm **tiền nguyên dương và chứng từ đủ**, bảng phân cấp bằng FEEL unary tests có thể được mô tả như sau:

| U | Input expression: `amount` | Output: cấp |
|---|---|---|
| 1 | `< 20000000` | `"TRUONG_BO_PHAN"` |
| 2 | `>= 20000000` | `"GIAM_DOC"` |

`U` biểu thị chủ ý chỉ một dòng được phép phù hợp cho một đầu vào trong miền. Hai điều kiện trên không chồng lấn và bao phủ miền tiền đã nêu. Không suy từ nhãn U rằng mọi dữ liệu sai kiểu, thiếu hoặc ngoài hợp đồng đều có kết quả đúng.

Đây là **các nội dung ô để minh họa cách chuyển nghĩa**, chưa phải tệp DMN hoàn chỉnh, chưa được nhập hoặc chạy trên một công cụ trong bài. Một mô hình thực thi còn cần khai báo quyết định/biến/kiểu, biểu thức đúng ngôn ngữ, liên kết và cấu trúc tệp phù hợp công cụ đích. Hai dòng Markdown không trở thành mô hình chạy được chỉ vì có cú pháp so sánh.

Không viết một nhánh mặc định giám đốc để làm biến mất lỗi đầu vào. Nếu bảng có hai dòng cùng khớp, cần xem điều kiện có sai không; không tự đổi sang “First” chỉ để công cụ trả một kết quả.

### 9.4. Bằng chứng tối thiểu cho phần thực thi

Cần xác định công cụ, phiên bản và cách đánh giá được dùng, rồi cung cấp bằng chứng cho phạm vi:

- Mô hình được đọc/kiểm tra cấu trúc phù hợp và những tính năng biểu thức cần dùng được hỗ trợ.
- Dữ liệu vào/ra có đúng kiểu, đơn vị, tên và ánh xạ như hợp đồng.
- Các ca logic như 19.999.999 và 20.000.000 trả đúng mã cấp.
- Điều kiện tiền/chứng từ được bảo đảm tại các điểm đã thiết kế; ca 0, phần lẻ, thiếu hoặc chưa rõ không đi tới một hành động chọn cấp hợp lệ.
- Kết quả ngoài hợp đồng, lỗi đánh giá hoặc thiếu dữ liệu được phân biệt với quyết định từ chối hay chấp thuận.
- Nếu có BKM/dịch vụ được gọi, tham số và kết quả khớp phụ thuộc, không chỉ có mũi tên trên hình.
- Phiên bản mô hình và kết quả ca được giữ để người khác có thể đối chiếu.

Các mục trên là yêu cầu bằng chứng theo đề xuất, chưa phải xác nhận đã thực hiện. Không gọi “đã thử mô hình” nếu chỉ xem hình hoặc chạy một ca thông thường. Ngược lại, không cần thêm cấu trúc FEEL phức tạp khi logic hiện tại chỉ cần bảng rõ và công cụ hỗ trợ đúng.

### 9.5. Thực thi mô hình khác sẵn sàng sử dụng trong luồng thật

Mô hình có thể trả cấp đúng nhưng hệ thống vẫn phân công sai người, chọn nhầm phiên bản, tạo hai lượt chờ sau gửi lại hoặc báo đã duyệt dù mới tính cấp. Vì vậy, khi mục đích là áp dụng vào quy trình, cần kiểm chứng thêm hành động thực tế.

Một cách nhìn các ranh giới:

```text
Nguồn chính sách và nghĩa nghiệp vụ
  → logic đã đặc tả
  → mô hình được công cụ đánh giá đúng
  → dữ liệu/phiên bản được nơi gọi truyền đúng
  → hành động theo sau đúng quyền và điều kiện
  → dấu vết, xử lý ngoại lệ và kết quả vận hành quan sát được.
```

Đây là các điều kiện cần đối chiếu, không phải một chuỗi chứng nhận tự động. Đạt một phần không tự chứng minh phần sau đã đạt.

## 10. Khi mục đích là tích hợp và vận hành

### 10.1. Chốt mối nối giữa kết luận và hành động

Các câu hỏi dưới đây nằm quanh mô hình thực thi, nhưng quyết định sự phù hợp của giải pháp:

| Mối nối | Cần làm rõ | Ví dụ nguy cơ nếu bỏ qua |
|---|---|---|
| Nguồn dữ liệu → đầu vào | Ai xác nhận tiền/chứng từ, đơn vị, phiên bản và cách truyền? | Chuỗi tiền bị hiểu sai; cờ chứng từ cũ được dùng cho phiếu mới sửa |
| Quy trình → quyết định | Khi nào được gọi và điều kiện nào chặn? | Phiếu thiếu chứng từ vẫn được tính và sử dụng cấp |
| Kết quả → phân công | Mã cấp ánh xạ thế nào tới cá nhân có quyền? | Mô hình trả giám đốc nhưng hàng chờ thực tế thuộc người không có quyền |
| Hành động → phản hồi | Khi mất phản hồi, có tra cứu tác động và nhận diện gửi lại không? | Tạo hai lượt công việc cho cùng yêu cầu |
| Ngoại lệ → con người | Ai nhận, cần thông tin gì và được làm gì? | Một nhánh “xử lý thủ công” không có chủ |
| Thay đổi → lịch sử | Dùng phiên bản theo mốc nào, phiếu dở xử lý ra sao? | Lịch sử bị đánh giá bằng logic hiện tại hoặc mất phần đã chờ |
| Sự kiện → giám sát | Ghi được cấp lần đầu và các mốc đúng nghĩa không? | Báo sai cấp bằng 0 sau khi đã sửa; chờ bị tính bằng thời gian máy đánh giá |

Không tìm được cá nhân nhận đúng cấp không cho phép tự hạ cấp. Mất phản hồi không chứng minh chưa có tác động. Một lần gọi lại logic có thể chỉ trả kết luận, nhưng gọi lại bước tạo nhiệm vụ có thể tạo thêm việc; phải kiểm chứng đúng ranh giới đang thử.

Các phương án cụ thể về mã nhận diện, thời hạn tra cứu, ủy quyền hoặc tuyến quá hạn cần nguồn xác nhận. Bài không mặc định một cơ chế cho mọi hệ thống.

### 10.2. Điểm cần con người có thể được giữ ở mọi dạng mô hình

Một bản thực thi có thể dùng dữ liệu do người xác minh chứng từ cung cấp và trả kết quả phân cấp tự động. Không cần tự động hóa cả phần chứng từ để mô hình cấp có ích. Ngược lại, một mô hình để người dùng tham khảo vẫn cần rõ ai có quyền sử dụng kết quả và cách xử lý khi thông tin chưa đủ.

Với điểm can thiệp, cần điều kiện kích hoạt, chủ nhận, gói thông tin, quyền, kết quả cần có và điều kiện quay lại. Ví dụ chứng từ chưa xác định phải được làm rõ; không tự biến việc quá hạn thành đủ chứng từ. Một lời ghi “có người giám sát” không thay thông tin cần để người đó đánh giá đúng.

Phần cần con người có thể là lựa chọn mục tiêu phù hợp với bằng chứng và thẩm quyền. Nó không phải dấu hiệu mô hình chưa đạt một hạng kỹ thuật cao hơn. Quyết định có được tự động thực hiện hay không cần phân tích riêng, không suy từ mức hỗ trợ FEEL.

### 10.3. Thử nghiệm trong phạm vi khác áp dụng chính thức

Một bản thử có thể dùng dữ liệu giả lập để kiểm tra biểu thức. Một cuộc diễn tập tích hợp có thể mô phỏng hành động và hàng chờ. Cả hai cần ghi rõ môi trường, phạm vi và điều chưa bao phủ; chưa đồng nghĩa hệ thống đã được cho phép vận hành chính thức.

Nếu một mô hình chạy thử được mở rộng sang kênh mới, cần kiểm tra hợp đồng và nguồn dữ liệu của kênh đó. Không tự coi kết quả thử trên web là bằng chứng cho một tích hợp truyền kiểu khác hoặc tạo tác động khác.

Khi tạm dừng hoặc quay về một cách vận hành đã được xác nhận, cần giữ trách nhiệm với phiếu đang mở, nhận diện nơi xử lý và dấu vết. Không chỉ thay mô hình rồi để hai luồng cùng nhận một yêu cầu độc lập.

## 11. Giữ một nghĩa nghiệp vụ qua nhiều góc nhìn

### 11.1. Liên kết cùng mã quyết định và ca

Một nhóm có thể duy trì thẻ A cho người bảo trợ, bảng B cho chuyên gia và tệp C cho công cụ. Cần quan hệ rõ:

```text
QD-CAP: câu hỏi, phạm vi và nguồn
  ├─ Góc nhìn giao tiếp: thẻ + phụ thuộc chính
  ├─ Đặc tả nghĩa: từ điển + bảng + ca T-01…T-08
  └─ Thực thi: mô hình/phiên bản + ánh xạ + kết quả chạy ca tương ứng
```

Góc nhìn có thể lược bớt chi tiết, nhưng không được nêu kết quả trái nhau. Bản A viết từ 20 triệu giám đốc mà bản C dùng > 20 triệu là sai nghĩa, không phải khác độ chi tiết. Bản B yêu cầu chứng từ đủ nhưng giao diện C tự điền đủ khi không có phản hồi là thay chính sách ngầm.

Có thể chọn một hồ sơ quản lý làm nguồn để cập nhật các góc nhìn và ghi liên kết phiên bản. Cơ chế cụ thể tùy tổ chức; điều cần tránh là ba bản cùng tên nhưng không biết bản nào được xác nhận hoặc đang chạy.

### 11.2. Phân biệt trạng thái của nội dung và trạng thái bằng chứng

| Nội dung trạng thái | Có thể khẳng định | Chưa thể khẳng định |
|---|---|---|
| Phạm vi đã thống nhất | Các bên hiểu đang mô hình hóa câu hỏi nào | Mọi điều kiện đã đầy đủ hoặc đã chạy |
| Logic đã được xác nhận nghiệp vụ trong phạm vi | Kết quả mong đợi có nguồn/ý nghĩa được xác nhận | Công cụ thực thi khớp hoặc dữ liệu thật đúng |
| Mô hình đã đánh giá thành công trên ca | Có bằng chứng thực thi theo ca/môi trường | Toàn luồng hoặc mọi trường hợp đều đúng |
| Tích hợp đã kiểm chứng trong phạm vi | Ánh xạ, lời gọi và hành động đã có bằng chứng tương ứng | Mọi tải, phiên bản tương lai hoặc bối cảnh khác đều đạt |
| Mục tiêu vận hành đã được đo | Có kết quả trong kỳ/phạm vi được nêu | Cải thiện hoàn toàn do DMN hoặc sẽ giữ mãi |

Tên trạng thái có thể khác, nhưng cần giữ ý nghĩa. Nếu chỉ hoàn tất bản A, ghi “đủ cho trao đổi phạm vi” thay vì “mô hình hoàn tất” chung chung. Nếu bản C mới là một bản minh họa chưa chạy, ghi đúng như vậy.

### 11.3. Ghi quyết định lựa chọn mức mô tả

Một bản ghi ngắn có thể giúp nhóm tránh kỳ vọng khác nhau:

```text
Đối tượng: QD-CAP — cấp mục tiêu.
Người sử dụng ở bước này: chủ quy trình và chuyên gia phân cấp.
Mục đích: xác nhận nghĩa và ca ranh giới trước khi xây bản thực thi.
Lựa chọn: dạng B; kèm thẻ A để trao đổi phạm vi.
Sản phẩm cần có: từ điển đầu vào/đầu ra, bảng, ca và liên kết trình tự.
Tiêu chí đủ: ngưỡng/thứ tự được giữ, ca có kết quả mong đợi,
             phần chưa có chính sách được ghi rõ cùng ảnh hưởng.
Chưa dùng để: triển khai trực tiếp hoặc tự duyệt phiếu.
Điều kiện chuyển tiếp: khi cần đánh giá tự động, bổ sung công cụ,
                      hợp đồng kỹ thuật, mô hình và bằng chứng thực thi.
```

Đây là ví dụ đề xuất, chưa phải một phê duyệt dự án thực. Nội dung có thể thay khi mục đích đổi. Không cần duy trì mức sớm chỉ vì ban đầu đã chọn nó; cũng không cần xây thực thi khi nhu cầu đã được đáp ứng bằng một hồ sơ rõ cho con người.

## 12. Đo chờ và sai cấp: ví dụ về yêu cầu vượt khỏi bảng logic

Dữ kiện yêu cầu đo chờ và sai cấp. Khi chọn mức mô tả, cần biết phép đo dùng để làm gì:

- Ở bản A, có thể thống nhất câu hỏi: có chuyển đúng cấp và có nhìn được công việc đang chờ không?
- Ở bản B, cần định nghĩa chỉ số, sự kiện, tập đối tượng và giới hạn diễn giải.
- Nếu tự tính trên hệ thống, cần dữ liệu và công thức thực thi, ánh xạ nguồn, kiểm chứng và chủ theo dõi; không chỉ đưa công thức vào một ô biểu thức.

Các công thức dưới là **đề xuất định nghĩa trong bài**, cần xác nhận lịch tính, múi giờ, mã lượt, nguồn và kỳ:

```text
Chờ của lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt chưa bắt đầu tại mốc báo cáo
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

### 12.1. Ví dụ đối chiếu

Giả lập một tập bốn phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu; một phiếu đúng 20 triệu chọn trưởng bộ phận. Tỷ lệ trên tập này là 25%. Nếu sau đó sửa về giám đốc, vẫn giữ sai lần đầu. Một phiếu thiếu chứng từ nhưng đã bị chọn cấp là vi phạm đầu vào báo riêng; không đưa vào mẫu số đủ điều kiện để làm tỷ lệ thấp đi.

Nếu mẫu số bằng 0, báo chưa đánh giá được, không tự ghi 0%. Nếu chỉ có cấp hiện tại mà không có lần đầu, cần nguồn bổ sung hoặc ghi hạn chế. Đổi tên cột thành “cấp lần đầu” không tạo dữ liệu lịch sử.

Cùng ngày/múi giờ theo thời gian lịch: lượt Q1 vào 09:00, bắt đầu 09:30 có chờ 30 phút. Q2 vào 09:10 nhưng chưa bắt đầu tại 12:00 có tuổi chờ 170 phút; chưa có chờ đã kết thúc và không ghi 0. Giờ quyết định cuối không thay mốc bắt đầu.

### 12.2. Vì sao bảng cấp chạy nhanh chưa chứng minh giảm chờ?

Thời gian công cụ đánh giá QD-CAP là thời gian một tác vụ tính toán. Chờ nghiệp vụ còn có thể nằm ở xác minh, phân công hoặc người có thẩm quyền chưa bắt đầu. Muốn giảm chờ cần xác định phần chờ nào có thể tác động và bằng chứng tương ứng.

Bài chưa có đường cơ sở, mục tiêu chờ được xác nhận hoặc dữ liệu trước/sau. Không khẳng định chuyển từ bản B sang C sẽ giảm 50% chờ. Khi đánh giá thực tế, cần giữ định nghĩa và tập tương thích, xem công việc còn mở, cơ cấu phiếu, khối lượng và nguồn lực. Không quy toàn bộ thay đổi cho mô hình khi đồng thời đổi quy trình hay nhân sự.

Việc đo còn làm rõ mức hồ sơ cần có. Nếu mục tiêu buổi họp là chốt công thức, chưa cần viết tệp thực thi phép đo. Nếu mục tiêu là đối chiếu số liệu thật, chỉ một công thức bằng lời chưa đủ; cần nguồn và bằng chứng tính lại. Mức phù hợp phụ thuộc cách dùng cụ thể đó.

## 13. Bộ câu hỏi trước khi bàn giao

### 13.1. Với bản dùng để giao tiếp

- Người đọc có nhắc lại đúng câu hỏi và đầu ra không?
- Phạm vi và phần không quyết định có rõ, đặc biệt chọn cấp khác chấp thuận không?
- Điều kiện bắt buộc và nguồn có được giữ dù hình đang lược giản không?
- Các điểm chưa rõ có tên, vai trò tiếp nhận và ảnh hưởng không?

Bằng chứng có thể là kết quả trao đổi có ghi nhận và các ca người đọc áp dụng đúng, phù hợp nhiệm vụ. Một câu “đã xem” chưa tự chứng minh đã hiểu các ranh giới quan trọng.

### 13.2. Với đặc tả logic

- Thuật ngữ, miền, đơn vị, đầu vào/đầu ra và hiệu lực đã đủ rõ cho cách dùng chưa?
- Bảng có chồng lấn, khoảng trống, mặc định hoặc ngoại lệ chưa có nguồn không?
- Ca không hợp lệ, chưa xác định và đúng ngưỡng đã có kết quả mong đợi chưa?
- Liên kết quy trình và quyền có giữ điều kiện tiền → chứng từ → cấp không?

Nếu dùng để hướng dẫn hành động, cần cả cách xử lý tình huống trong phạm vi, không chỉ câu trả lời cho hai phiếu bình thường. Nếu còn phần chưa chốt, không gắn nhãn đã sẵn sàng cho nhiệm vụ cần phần đó.

### 13.3. Với mô hình thực thi và cách sử dụng

- Đã xác định công cụ/phiên bản/ngôn ngữ, kiểu dữ liệu và cấu trúc phù hợp chưa?
- Kết quả chạy ca có khớp nghĩa đã được nghiệp vụ xác nhận không?
- Điều kiện gọi, ánh xạ, lời gọi BKM nếu có và kết quả ngoài hợp đồng có rõ không?
- Những nơi tạo tác động thực tế, gửi lại, quyền, dấu vết, ngoại lệ và phiếu dở đã được kiểm chứng theo mục đích áp dụng chưa?

Không phải tất cả nội dung vận hành thuộc tệp DMN. Cần liên kết đúng hồ sơ và người chịu trách nhiệm, thay vì mở rộng một bảng quyết định thành nơi chứa mọi cơ chế của hệ thống.

## 14. Bài tập thực hành

Làm bài trước khi đọc phần tự đối chiếu. Giải thích vì sao chọn mức và bằng chứng nào cần có; không chỉ điền chữ A, B hoặc C.

### Bài 1 — Chọn mức theo nhiệm vụ

Có bốn tình huống độc lập:

1. Người bảo trợ muốn biết dự án đang tự chọn cấp hay tự chấp thuận, và phần nào cần chủ nghiệp vụ xác nhận.
2. Chuyên gia cần kiểm tra cách xử lý phiếu 20 triệu và phiếu thiếu chứng từ; chưa chọn công cụ triển khai.
3. Nhóm kỹ thuật muốn tạo bản thử đánh giá bảng cấp trên công cụ được xác định, bằng dữ liệu giả lập.
4. Người vận hành cần dùng hướng dẫn để tiếp nhận phiếu thật, gồm trường hợp chưa xác định chứng từ.

Yêu cầu:

- Chọn đầu ra phù hợp và nêu ba nội dung tối thiểu cho mỗi tình huống.
- Nêu khi nào một bản giao tiếp A chưa đủ cho tình huống 4.
- Có cần buộc mọi tình huống đều có một BKM, một dịch vụ và biểu thức FEEL phức tạp không?

### Bài 2 — Phân biệt mức chi tiết và mức tuân thủ

Một nhóm viết:

> “Vẽ DRD là Level 1 nên không cần logic. Chỉ cần mua công cụ Level 3 thì mọi mô hình đều đúng nghiệp vụ và tự được phép triển khai. Tài liệu dùng cho con người thì không cần ca ranh giới.”

Hãy chỉ ra ít nhất bốn suy luận sai hoặc quá rộng. Viết lại mô tả ngắn về mức tuân thủ phần mềm và tiêu chí chọn mức mô tả cho con người.

### Bài 3 — Từ bản giao tiếp tới đặc tả và thực thi

Một thẻ ghi:

> “Phiếu nhỏ trưởng bộ phận, phiếu lớn giám đốc; hệ thống có thể tự xử lý.”

Dùng đúng dữ kiện bài: tiền nguyên dương kiểm tra trước; tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp; đủ điều kiện dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Yêu cầu:

1. Viết lại thẻ giao tiếp có câu hỏi, đầu ra, điều kiện và điều không quyết định.
2. Viết bảng logic cho phiếu đủ điều kiện với hai nhánh đúng ngưỡng; nêu ít nhất hai trường hợp không được dùng bảng để chọn cấp.
3. Khi chuyển sang công cụ, nêu sáu nội dung phải bổ sung hoặc xác nhận.
4. Nếu bảng chỉ nhận `amount`, có thể bỏ mọi kiểm tra chứng từ trong giải pháp không? Cần mô tả ranh giới nào?

### Bài 4 — Nhận diện khoảng cách giữa chạy được và dùng đúng

Một bản thử trên công cụ trả đúng cấp cho 19.999.999 và 20.000.000 đồng. Sau đó một đường tích hợp gửi tiền 25 triệu khi chứng từ chưa rõ; hệ thống nhận kết quả giám đốc rồi đánh dấu đã chấp thuận. Khi mất phản hồi, đường tích hợp tạo nhiệm vụ thứ hai với mã mới.

Yêu cầu:

- Nêu điều bản thử đã có bằng chứng và điều chưa có bằng chứng.
- Chỉ ra ít nhất bốn vấn đề trong cách tích hợp/sử dụng kết quả.
- Nêu những hồ sơ/ca cần bổ sung để kiểm chứng, không tự tạo quyền chấp thuận hoặc ngoại lệ chứng từ.
- Mức tuân thủ công cụ cao hơn có tự giải quyết được các vấn đề này không?

### Bài 5 — Bằng chứng đo lường và lời tuyên bố hoàn tất

Một tập bốn phiếu hợp lệ, đủ chứng từ định tuyến lần đầu có một phiếu đúng 20 triệu chọn trưởng bộ phận rồi sửa. Có thêm một phiếu 12 triệu thiếu chứng từ vẫn bị chọn cấp. Q1 vào hàng chờ 08:00, bắt đầu 08:30; Q2 vào 08:10, chưa bắt đầu ở 11:00, cùng ngày/múi giờ theo thời gian lịch.

Báo cáo ghi: “Mô hình đã chạy được, cấp hiện tại đều đúng nên sai cấp bằng 0%; chờ là 30 phút. Đã hoàn tất mọi mức mô hình hóa và đạt giảm chờ 50%.”

Yêu cầu:

- Tính sai cấp lần đầu, vi phạm báo riêng, chờ Q1 và tuổi chờ Q2.
- Chỉ ra những kết luận vượt bằng chứng.
- Viết một đoạn báo cáo trung thực hơn, phân biệt logic, thực thi, tích hợp và hiệu quả vận hành.
- Nêu một thông tin cần giữ để liên kết thẻ giao tiếp, đặc tả và mô hình đã đánh giá.

## 15. Gợi ý tự đối chiếu

### Bài 1

| Tình huống | Lựa chọn ban đầu phù hợp | Nội dung cần có |
|---|---|---|
| 1 | A, có thể kèm ca ngắn | Câu hỏi cấp mục tiêu, khác chấp thuận, điều kiện tiền/chứng từ, phạm vi và chủ/điểm chưa rõ |
| 2 | B | Thuật ngữ đủ điều kiện, bảng < / ≥ 20 triệu, ca thiếu/chưa rõ chứng từ, nguồn và kết quả mong đợi |
| 3 | C trong phạm vi bản thử, liên kết B | Công cụ/phiên bản, hợp đồng kiểu/đơn vị, biểu thức, ca và kết quả chạy với giới hạn |
| 4 | B đủ chính xác cho nhiệm vụ, cùng quy trình và quyền | Trình tự tiền → chứng từ → cấp, cách xác minh/bổ sung, chủ nhận ca chưa rõ và quyền hành động |

A chưa đủ cho tình huống 4 nếu chỉ chỉ ra các hộp lớn mà người xử lý còn phải đoán thế nào là đủ hoặc phải làm gì khi chưa rõ. Không bắt buộc có BKM/dịch vụ hay biểu thức phức tạp: chỉ thêm khi có nhu cầu rõ, không để đủ thành phần hình thức.

### Bài 2

Các suy luận sai gồm:

- Nhầm một loại hình với mức tuân thủ phần mềm; Level 1 không chỉ là DRD và không có nghĩa được bỏ logic khỏi nhiệm vụ cần logic.
- Mức 1 không bắt buộc diễn giải biểu thức, nhưng đó không phải thang đầy đủ/đúng nghiệp vụ của tài liệu.
- Công cụ hỗ trợ FEEL không chứng minh chính sách và dữ liệu đúng.
- Có khả năng đánh giá mô hình không tự trao quyền triển khai hoặc quyền nghiệp vụ cho hệ thống.
- Người sử dụng là con người vẫn cần ca ranh giới nếu nhiệm vụ yêu cầu áp dụng chính xác.

Có thể viết: “Chọn mức hỗ trợ công cụ theo ngôn ngữ, cấu trúc và tính năng mô hình cần dùng, đối chiếu đúng phiên bản chuẩn. Chọn độ chi tiết tài liệu theo người dùng, nhiệm vụ và bằng chứng cần có; logic cần đủ rõ để áp dụng/kiểm chứng dù thực hiện bằng người hay máy.”

### Bài 3

Một thẻ sửa phù hợp:

> QD-CAP hỏi cấp mục tiêu của phiếu sau khi tiền đã nguyên dương và chứng từ đã xác nhận đủ. Dưới 20 triệu chọn trưởng bộ phận, từ 20 triệu chọn giám đốc. Thẻ không quyết định cá nhân nhận, chấp thuận cuối, thanh toán hoặc chính sách ủy quyền; các nội dung này cần nguồn riêng nếu thuộc phạm vi.

Bảng đúng dùng tiền < 20.000.000 → trưởng bộ phận; tiền ≥ 20.000.000 → giám đốc, chỉ trong miền đủ điều kiện. Tiền lẻ/0/âm, thiếu hoặc chưa rõ chứng từ không được dùng kết quả bảng để định tuyến hợp lệ.

Khi chuyển sang công cụ, cần kiểu/đơn vị, cách ánh xạ dữ liệu, biểu thức/ngôn ngữ, cấu trúc mô hình, kết quả/mã và trường hợp ngoài hợp đồng, điều kiện gọi, phiên bản, ca kiểm chứng và công cụ đích. Có thể nêu sáu hoặc nhiều hơn tùy phạm vi, miễn không chỉ đổi định dạng chữ.

Bảng chỉ nhận amount không làm chứng từ hết cần thiết. Phải chỉ ra nơi kiểm tra/chặn, nguồn xác nhận, phiên bản và bằng chứng các đường gọi không bỏ tiền đề. Nếu muốn mô hình nhận thêm trạng thái để trả kết quả chưa chọn cấp, cần thiết kế hợp đồng và logic tương ứng; không tự giả rằng nó đã có.

### Bài 4

Bản thử hỗ trợ hai ca ngưỡng trên công cụ/phạm vi đã chạy. Chưa chứng minh thứ tự, các đường tích hợp, nguồn chứng từ, quyền, gửi lại hoặc tác động thật.

Những vấn đề gồm dùng bảng khi chứng từ chưa đủ căn cứ; coi cấp giám đốc là chấp thuận; chưa kiểm soát tiền đề/ánh xạ tại đường tích hợp; mất phản hồi bị coi như chưa có tác động rồi tạo nhiệm vụ mới; thiếu nhận diện cùng yêu cầu và tra cứu. Quy tắc tiền cũng phải được kiểm tra trước dù ca này có tiền nguyên dương.

Cần bổ sung hợp đồng, liên kết quy trình, nguồn/phiên bản dữ liệu, quyền và hành động sau kết quả, cùng ca thiếu/chưa rõ chứng từ, gọi trực tiếp ngoài hợp đồng, mất phản hồi/gửi lại và đối chiếu tác động. Không tạo ngoại lệ cho thiếu chứng từ. Công cụ có mức hỗ trợ cao hơn không tự sửa cách gọi hoặc trao quyền chấp thuận.

### Bài 5

Sai cấp lần đầu là `1/4 × 100% = 25%`; phiếu thiếu chứng từ bị chọn cấp là một vi phạm đầu vào báo riêng, không nằm trong mẫu số bốn phiếu đủ điều kiện theo công thức bài. Sửa sau không xóa sai đầu.

Q1 chờ 30 phút; Q2 còn mở, tuổi chờ 170 phút. Q2 chưa có chờ đã kết thúc, không ghi 0. Một lượt đã bắt đầu không mô tả toàn bộ hàng chờ.

Không đủ cơ sở cho sai cấp 0%, chờ toàn bộ là 30 phút, “mọi mức đã hoàn tất” hoặc giảm chờ 50%. Cần biết trạng thái xác nhận từng nội dung, phạm vi/ca thực thi, tích hợp, dữ liệu lịch sử, đường cơ sở và cách so sánh.

Một cách báo cáo: “Mô hình đã có kết quả đánh giá trên phạm vi ca được nêu, chưa đủ để kết luận toàn bộ luồng đạt. Tập đối chiếu có sai cấp lần đầu 25% và một vi phạm chứng từ báo riêng; Q1 chờ 30 phút, Q2 còn mở 170 phút tại mốc báo cáo. Cần đối chiếu cách gọi/hành động và dữ liệu vận hành trước khi xác nhận mức cải thiện; chưa có căn cứ cho giảm 50%.”

Thông tin liên kết có thể là mã QD-CAP và phiên bản nguồn/logic/mô hình cùng mã ca. Chỉ một tên hiển thị giống nhau chưa đủ nếu các bản dùng nội dung khác nhau.

## 16. Những lỗi lựa chọn mức mô tả thường gặp

| Lỗi | Dấu hiệu | Cách điều chỉnh |
|---|---|---|
| Bản giao tiếp bị dùng như đặc tả chạy | Người xây dựng phải đoán kiểu, miền và kết quả lỗi | Nêu cách dùng giới hạn và bổ sung B/C theo mục đích |
| Chi tiết kỹ thuật quá sớm | Thảo luận mã biến trong khi chưa thống nhất chọn cấp hay duyệt | Chốt câu hỏi, nguồn và ranh giới trước |
| Logic cho người được phép mơ hồ | Hướng dẫn bỏ đúng ngưỡng hoặc trạng thái chưa rõ | Giữ ca và nghĩa đầy đủ cho nhiệm vụ áp dụng |
| Mức công cụ bị coi là mức đúng nghiệp vụ | Level 3 được dùng thay xác nhận quy tắc | Tách hỗ trợ kỹ thuật với đúng nghĩa và quyền |
| Tệp hợp lệ bị coi là luồng hợp lệ | Bỏ điều kiện gọi, phân công và gửi lại | Kiểm chứng các mối nối theo phạm vi sử dụng |
| Mọi quyết định bị ép có dịch vụ/BKM | Nhiều biểu tượng nhưng không có lời gọi hoặc tái sử dụng thật | Chọn cấu trúc vừa đủ và giải thích được |
| Các góc nhìn thành bản sao mâu thuẫn | Bản A từ 20 triệu, bản C chỉ trên 20 triệu | Liên kết cùng mã/phiên bản và ca để đối chiếu |
| Hoàn tất không có tiêu chí | “Đã làm DMN” nhưng không biết dùng được cho việc gì | Ghi mục đích, tiêu chí đủ, trạng thái bằng chứng và phần chưa dùng |

Một mức mô hình hóa phù hợp giúp người đọc làm được việc cần làm mà không phải đoán những điều ảnh hưởng kết quả. Khi mục đích chuyển từ giao tiếp sang thực thi, cần bổ sung hợp đồng, biểu thức và bằng chứng tương ứng, đồng thời giữ nguyên nghĩa nghiệp vụ và các điều kiện của quy trình.