# So sánh biến thể quy trình và ảnh hưởng đến kết quả

Hai phiếu cùng thuộc một quy trình có thể đi qua các đường khác nhau: vào đúng cấp ngay, quay lại bổ sung hoặc phải sửa cấp đã chọn. So sánh các đường đi giúp BA tìm khác biệt về thời gian, công sức và chất lượng. Nhưng đường ngắn nhất hoặc phổ biến nhất chưa chắc đúng; nhóm có trung bình cao hơn cũng chưa chắc thực hiện kém hơn nếu nhận loại hồ sơ khác.

Bài học thuộc chương **Phân tích quy trình** của module Business Analysis. Bạn sẽ xác định biến thể từ dữ liệu, giữ điều kiện so sánh tương đương và nối kết quả với quy tắc, bằng chứng và quyết định cải tiến. Dữ liệu phiếu trong bài là giả lập; không yêu cầu dùng công cụ process mining hoặc chạy SQL.

## 1. Biến thể là gì và khác nhóm so sánh thế nào?

### 1.1. Định nghĩa theo mục đích phân tích

Trong góc nhìn chuỗi hoạt động, biến thể là một đường đi gồm các hoạt động theo thứ tự đã xác định của một hoặc nhiều ca. Các ca có cùng chuỗi hoạt động được xếp cùng biến thể theo quy tắc phân loại đó. Cách định nghĩa này được mô tả trong [Microsoft Learn: Analyze processes with variants](https://learn.microsoft.com/en-us/power-automate/minit/variants).

Ví dụ giản lược:

```text
V1: Nhận → Kiểm tra → Vào hàng đúng cấp → Bắt đầu xử lý
V2: Nhận → Kiểm tra → Trả bổ sung → Nhận bản mới
    → Kiểm tra → Vào hàng đúng cấp → Bắt đầu xử lý
```

V2 khác V1 vì có vòng bổ sung. Tuy nhiên, mức chi tiết “Kiểm tra” ở ví dụ trên còn quá rộng để nghiệm thu thứ tự tiền/chứng từ; khi áp vào bài tập cần tách theo quy tắc được cung cấp.

Cần ghi khóa phân loại biến thể. Nếu tách “vào hàng trưởng bộ phận” và “vào hàng giám đốc” thành hai tên hoạt động, hai đường đó là hai biến thể. Nếu gom thành một tên “vào hàng” và lưu cấp như thuộc tính, chúng có thể cùng một biến thể chuỗi nhưng khác nhóm cấp duyệt. Không so số lượng biến thể giữa hai báo cáo dùng cách mã hóa khác nhau mà không giải thích.

### 1.2. Ba chiều thường bị trộn

| Chiều | Ví dụ | Cách sử dụng |
|---|---|---|
| Đường đi công việc | Có bổ sung, có sửa cấp, có nhập lại | Xác định biến thể chuỗi theo quy ước |
| Thuộc tính/điều kiện ca | Số tiền, chứng từ ban đầu, đơn vị, kênh | Phân tầng để giải thích vì sao đi đường đó hoặc kết quả khác |
| Cách thực hiện | Thao tác chọn cấp thủ công, hỗ trợ quy tắc | Nhóm so sánh vận hành; chưa tự là biến thể nếu chuỗi ghi nhận giống nhau |

Trong bài, hai nhóm K1 và K2 là hai cách thực hiện giả lập. Các ca có thể thuộc cùng biến thể đường đi nhưng khác K1/K2. Đừng đổi nhãn đường đi theo kết quả chậm/nhanh rồi kết luận đường “chậm” gây chậm; đó là phân nhóm bằng chính kết quả cần giải thích.

### 1.3. Biến thể quan sát khác biến thể được phép

Biến thể từ nhật ký cho biết điều đã được ghi nhận. Mô hình/quy tắc tham chiếu cho biết điều phải tuân thủ. Một đường đi thường gặp vẫn có thể sai thẩm quyền hoặc bỏ qua chứng từ; một đường trả lại ít gặp vẫn có thể là nhánh đúng.

Các kỹ thuật khám phá quy trình và đối chiếu với mô hình tham chiếu phục vụ hai câu hỏi khác nhau. Xem [IBM: The Types of Process Mining](https://www.ibm.com/think/topics/process-mining-types). Trong thực hành BA, cần giữ cả tần suất, kết quả và mức tuân thủ, không lấy phổ biến thay cho đúng.

## 2. Đặt đơn vị ca, ranh giới và kết quả trước khi đếm

### 2.1. “Một ca” là một cái gì?

Một ca có thể là một phiếu, một lần gửi, một đơn hàng hoặc một yêu cầu hoàn. Lựa chọn quyết định sự kiện nào được gom vào cùng đường đi.

Ví dụ, nếu đơn vị là phiếu từ lần nhận đầu đến lúc người đúng cấp bắt đầu, vòng sửa rồi gửi lại vẫn thuộc ca đó theo giả định đã chốt. Nếu đơn vị là từng lần gửi, lần trả lại và lần gửi mới thành hai ca, số vòng và thời gian xuyên suốt sẽ khác.

Nhật ký sự kiện cần nhận diện ca, hoạt động và thời điểm có nghĩa phù hợp để tái tạo quá trình; có thể bổ sung người thực hiện và các thuộc tính. Cấu trúc này được trình bày trong [IBM: Event log](https://www.ibm.com/docs/en/process-mining/2.2.0?topic=sources-event-log).

Ghi thêm nhận diện sự kiện/lần nhận, loại mốc bắt đầu/kết thúc, nguồn và phiên bản khi cần. Một dòng dữ liệu chưa tự là một công việc hoặc một ca nghiệp vụ mới.

### 2.2. Điểm kết thúc cần cụ thể

Trong bài, chọn kết thúc ca là **người đúng cấp bắt đầu xử lý phiếu đủ điều kiện**. Đây là phạm vi phân tích được đề xuất, không phải kết quả phê duyệt cuối cùng.

Một ca đã trả lại nhưng chưa gửi lại có thể vẫn mở trong phạm vi này. Một ca đã vào hàng chưa ai bắt đầu cũng vẫn mở. Nếu chọn phạm vi từng lần tiếp nhận, việc trả lại có thể là kết thúc của lần đó; phải đổi cách tính và tên báo cáo tương ứng.

Không dùng “hoàn tất” vừa có nghĩa trả lại, vừa có nghĩa vào hàng, vừa có nghĩa duyệt xong mà không phân biệt. Các kết quả khác nhau cần nhóm chỉ số và tiêu chí riêng.

### 2.3. Ca mở không có một đường đi hoàn tất để so như ca đã xong

Tại thời điểm chốt, chuỗi ca mở mới là phần đã quan sát. Nó có thể còn bổ sung, chuyển cấp hoặc kết thúc sau đó. Ghi “chuỗi đang mở” hoặc “đường quan sát tới thời điểm chốt”, không tự xem đó là biến thể hoàn tất ngắn hơn.

Chỉ lấy ca đã xong để tính thời gian rồi bỏ ca mở có thể làm nhóm có nhiều việc chậm trông nhanh. Cần báo số ca mở, tuổi chờ và điều kiện chọn tập, không tự điền thời gian bằng 0 hoặc coi chúng đã xong tại lúc chốt.

## 3. Chuẩn bị dữ liệu để biến thể không bị tạo sai

### 3.1. Thứ tự cần có căn cứ nghiệp vụ

Phân biệt thời điểm hoạt động/sự kiện phát sinh với thời điểm hệ thống nhận hoặc nạp dữ liệu. Khi dữ liệu đến muộn, sắp theo giờ nhận có thể tạo một đường đi không có thật.

Nếu các sự kiện có cùng thời điểm hoặc hoạt động có thể chạy song song, không tự bịa một thứ tự chỉ để tạo chuỗi. Cần quy tắc lấy thứ tự, số thứ tự nguồn nếu đáng tin cậy hoặc ghi giới hạn không xác định. Hai hoạt động độc lập đổi thứ tự ghi nhật ký có thể sinh hai chuỗi nhưng chưa phải khác biệt nghiệp vụ cần cải tiến.

### 3.2. Nhãn và mức chi tiết phải thống nhất

“Kiểm hồ sơ”, “Kiểm tra hồ sơ” và “Check hồ sơ” có thể cùng nghĩa hoặc khác phạm vi. Chuẩn hóa sau khi xác nhận ý nghĩa, giữ ánh xạ về dữ liệu gốc. Không gom “đã gửi thông báo” với “người nhận bắt đầu xử lý” vì đều có từ “tiếp nhận”.

Một hệ thống ghi cả bắt đầu và hoàn tất task, hệ thống khác chỉ ghi hoàn tất. Nếu dùng nguyên nhãn mỗi dòng làm hoạt động mà không điều chỉnh, số bước và thời gian không còn so được. Ghi quy ước sự kiện được dùng để tạo đường đi và phép đo.

### 3.3. Trùng, thiếu và sửa lịch sử

| Vấn đề | Ảnh hưởng tới phân tích | Cách làm rõ |
|---|---|---|
| Truyền lại cùng sự kiện bị đếm như hoạt động mới | Tạo vòng lặp giả hoặc tăng số bước | Nhận diện sự kiện/lần nhận và quy tắc trùng |
| Thiếu mốc vào hàng | Không tính được thời gian chờ | Giữ nhóm thiếu dữ liệu; không lấy mốc khác nghĩa thay |
| Ghi đè cấp sau sửa | Mất biến thể sai cấp và lỗi lần đầu | Giữ quyết định trước/sau và mốc chuyển |
| Ghép nhầm ca theo tên hoặc số tiền | Tạo chuỗi của nhiều đối tượng thành một | Khóa nhận diện và phạm vi mã được xác nhận |
| Việc ngoài hệ thống chưa ghi | Đường đi trông ngắn nhưng còn công sức ẩn | Quan sát, đối chiếu và ghi giới hạn dữ liệu |

Tách “không có hoạt động” với “không có bằng chứng hoạt động”. Khi chưa đủ dữ liệu để xác định biến thể, ghi trạng thái chưa phân loại được thay vì gán vào đường chuẩn.

## 4. Thiết kế so sánh có cùng nền

### 4.1. Câu hỏi so sánh phải đặt trước kết luận

Ví dụ câu hỏi:

> Trong các phiếu đủ chứng từ và có số tiền hợp lệ ngay khi nhận lần đầu, các nhóm K1/K2 có khác thời gian chờ ở cùng cấp duyệt không, và có khác tỷ lệ sai cấp hoặc việc còn mở không?

Câu hỏi này chỉ định điều kiện đầu vào, kết quả và cách phân tầng. Nó khác câu “K2 có nhanh hơn không?” vốn chưa biết nhanh ở đoạn nào, với loại phiếu nào.

Có thể so biến thể bổ sung với biến thể đi thẳng để tìm ảnh hưởng cần điều tra, nhưng không kết luận bỏ bổ sung là giải pháp. Nhóm bổ sung có đầu vào khác, bước đó có thể đang bảo vệ quy tắc.

### 4.2. Các điều kiện cần đối chiếu

| Điều kiện | Vì sao quan trọng |
|---|---|
| Loại và độ khó đầu vào | Ca thiếu chứng từ hoặc có xung đột thường cần việc khác |
| Số tiền/cấp đúng | Hàng chờ của hai cấp có thể khác tải và cách phân công |
| Kỳ, giờ làm việc và lịch đo | Cùng 60 phút liên tục có thể khác giờ làm việc hữu ích |
| Kênh/đơn vị và phiên bản | Có thể khác quy tắc, ghi nhận hoặc phạm vi hỗ trợ |
| Ranh giới kết thúc | Bắt đầu xử lý khác quyết định cuối |
| Ca mở và dữ liệu thiếu | Loại bỏ không công bố có thể thiên lệch kết quả |
| Phương thức lấy mẫu | Mẫu chủ đích lỗi không đại diện toàn bộ tập vận hành |

Cần báo kích thước từng nhóm, trung bình/trung vị hoặc phân bố phù hợp, giá trị dài bất thường và chất lượng kết quả. Không chọn một chỉ số duy nhất theo phía có lợi cho phương án muốn đề xuất.

### 4.3. Khác biệt quan sát chưa đủ chứng minh nguyên nhân

Một biến thể nhiều bước có thể chậm vì đầu vào khó khiến nó cần các bước đó. Một nhóm dùng công cụ mới có thể nhận ít ca, người có kinh nghiệm hơn hoặc được ưu tiên trong kỳ thử. Những yếu tố này cần xem xét trước khi quy toàn bộ khác biệt cho đường đi/cách làm.

So cùng nhóm điều kiện giúp giảm nhầm lẫn nhưng chưa loại mọi khác biệt. Muốn đánh giá tác động của một phương án, cần thiết kế thử/so sánh phù hợp, ghi giả định và kiểm chứng theo bối cảnh. Bài không dùng dữ liệu giả lập nhỏ để khẳng định tác động nhân quả.

## 5. Đề thực hành: hai cách thực hiện và nhiều đường đi phiếu

Toàn bộ dữ liệu, mã và thời điểm sau là **giả lập được bổ sung cho bài học**. Dùng đề và nhiệm vụ trước khi xem phần tính và tổng hợp ở mục 7–10.

### 5.1. Quy tắc bắt buộc

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền là số nguyên dương |
| R2 | Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt |
| R3 | Chỉ với phiếu hợp lệ, đủ chứng từ: dưới 20 triệu đồng chọn trưởng bộ phận; từ 20 triệu đồng chọn giám đốc |
| R4 | Đo thời gian chờ và tỷ lệ sai cấp |

K1 là cách thực hiện chọn cấp bằng thao tác thủ công; K2 có hỗ trợ quy tắc. Đây là nhãn giả lập để so sánh, không khẳng định một sản phẩm cụ thể. Hai cách đều phải tuân thủ R1–R3 và được ghi hoạt động ở cùng mức chi tiết.

Giả định phân tích: một ca là một phiếu từ lần nhận đầu đến lúc người đúng cấp bắt đầu xử lý. Nội dung mỗi lần gửi được giữ; bản mới được kiểm tra lại từ R1. Bản truyền lại cùng yêu cầu được nhận diện trước khi tạo tác động mới. Các chính sách định danh/gửi lại này cần xác nhận nếu áp dụng thật.

Thời điểm chốt là **12:00 cùng ngày**. Mọi mốc trong bài cùng múi giờ và tính thời gian liên tục. Phạm vi chưa có kết quả phê duyệt cuối cùng, từ chối, thanh toán hoặc chính sách đóng phiếu không bổ sung.

### 5.2. Mười hai ca đi thẳng, đúng cấp và đã bắt đầu

C01–C12 có số tiền hợp lệ, chứng từ đủ ngay lần đầu. Tất cả có mốc vào hàng 09:00 và lần định tuyến đầu đúng cấp. Dữ liệu hoạt động trong phạm vi đã được xác nhận đủ để dựng đường đi; bảng sau rút gọn các thuộc tính cần tính chờ.

| Ca | Nhóm cách làm | Số tiền, đồng | Cấp đã vào hàng | Người đúng cấp bắt đầu |
|---|---|---:|---|---|
| C01 | K1 | 5.000.000 | Trưởng bộ phận | 09:10 |
| C02 | K1 | 8.000.000 | Trưởng bộ phận | 09:12 |
| C03 | K1 | 10.000.000 | Trưởng bộ phận | 09:14 |
| C04 | K1 | 19.999.999 | Trưởng bộ phận | 09:16 |
| C05 | K1 | 20.000.000 | Giám đốc | 10:00 |
| C06 | K1 | 30.000.000 | Giám đốc | 10:10 |
| C07 | K2 | 5.000.000 | Trưởng bộ phận | 09:08 |
| C08 | K2 | 19.999.999 | Trưởng bộ phận | 09:10 |
| C09 | K2 | 20.000.000 | Giám đốc | 09:50 |
| C10 | K2 | 25.000.000 | Giám đốc | 09:54 |
| C11 | K2 | 30.000.000 | Giám đốc | 09:56 |
| C12 | K2 | 40.000.000 | Giám đốc | 10:00 |

Đây là tập con được chọn theo kết quả đi thẳng, đúng cấp, đã bắt đầu để minh họa phép so sánh thời gian. Không dùng riêng nó để kết luận chất lượng hoặc thời gian toàn bộ K1/K2; cần xem thêm các ca dưới đây.

### 5.3. Năm ca bổ sung để không bỏ nhánh và việc mở

| Ca | Nhóm | Dữ kiện và chuỗi quan sát |
|---|---|---|
| C13 | K2 | Nhận lần đầu 08:30, 20 triệu đồng hợp lệ nhưng thiếu chứng từ; kiểm tra tiền rồi chứng từ, trả bổ sung. Nhận bản mới 08:50 cùng số tiền và chứng từ đã xác định đủ; kiểm tra lại từ tiền, lần đầu định tuyến vào GD 09:05; GD bắt đầu 09:45 |
| C14 | K1 | Số tiền 0, chứng từ đủ; kiểm tra tiền và trả sửa lúc 08:40. Chưa có bản gửi mới, chưa có định tuyến hoặc lượt hàng tới 12:00 |
| C15 | K1 | 20 triệu đồng hợp lệ, chứng từ đủ; kiểm tra xong nhưng lần đầu vào TBP 09:00. Rời hàng cũ và tạo lượt GD lúc 09:10; GD bắt đầu 09:50. Chưa có ai bắt đầu ở lượt TBP; lịch sử cấp cũ được giữ |
| C16 | K2 | 25 triệu đồng hợp lệ, chứng từ đủ; kiểm tra và vào GD đúng cấp lúc 11:00. Chưa bắt đầu xử lý tới 12:00 |
| C17 | K2 | 30 triệu đồng hợp lệ nhưng thiếu chứng từ; dù đã có kết quả thiếu vẫn vào GD lúc 09:10. Chưa có bổ sung, sửa hoặc bắt đầu tới 12:00 |

GD và TBP trong bảng là viết tắt hai cấp duyệt. C13 có một lần định tuyến thực tế đầu tiên sau khi bản mới đã đủ điều kiện; lần trả bổ sung trước đó không phải lần định tuyến. C15 có hai lượt hàng, không ghi đè 09:00 bằng 09:10. C17 là vi phạm điều kiện tiếp nhận, không phải nhánh hợp lệ để chọn cấp theo số tiền.

Dữ liệu sửa cấp được bổ sung để phân tích lịch sử, chưa đặt thành chính sách chung về thu hồi/chuyển cấp. Vai trò/ủy quyền, nguồn xác định chứng từ đủ và cơ chế hỗ trợ K2 là các phần cần khai thác nếu chuyển tình huống thành thiết kế thật.

### 5.4. Nhiệm vụ

1. Chốt nhãn hoạt động và khóa phân loại biến thể; phân biệt biến thể với K1/K2.
2. Nhóm các ca đã đạt điểm kết thúc thành biến thể; báo riêng chuỗi ca mở.
3. Tính thời gian chờ C01–C12 và trung bình K1/K2, rồi phân tầng theo cấp.
4. Nêu điều được và chưa được kết luận khi kết quả trung bình chung khác kết quả từng cấp.
5. Phân loại C13–C17 theo quy tắc và tính các khoảng chờ có đủ căn cứ.
6. Tính tỷ lệ sai cấp lần đầu trên tập hợp lệ, đủ chứng từ đã định tuyến; báo vi phạm điều kiện tiếp nhận riêng.
7. Đề xuất ca/bằng chứng khảo sát tiếp để kiểm tra nguyên nhân và một phương án cải tiến.

## 6. Định nghĩa chỉ số trước khi tính

Các công thức sau là **đề xuất cần nghiệp vụ xác nhận**, phù hợp phạm vi bài tập, không phải định nghĩa bắt buộc của mọi tổ chức.

### 6.1. Thời gian chờ của một lượt

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Hai mốc phải thuộc cùng lượt. Mốc quyết định cuối cùng không thay mốc bắt đầu; thời gian người gửi sửa/bổ sung không tự là thời gian chờ duyệt.

Cần chốt lịch làm việc hay thời gian liên tục, múi giờ, nhận diện lượt, lý do rời hàng và dữ liệu thiếu/đảo mốc. Lượt chưa bắt đầu chưa có thời gian chờ hoàn tất; có thể báo tuổi chờ tại lúc chốt. Không dùng 0 hoặc thời điểm chốt thay mốc bắt đầu mà vẫn gọi là thời gian chờ đã hoàn tất.

### 6.2. Tỷ lệ sai cấp lần định tuyến đầu

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Tập đủ điều kiện được xét theo nội dung/căn cứ khi định tuyến lần đầu thực tế. Phiếu ban đầu thiếu chứng từ nhưng đã bổ sung đủ trước lần định tuyến đầu như C13 vẫn có thể thuộc mẫu số theo định nghĩa này.

Cần giữ cấp thực tế lần đầu, quy tắc áp dụng và lịch sử sửa. C15 sửa đúng sau đó vẫn có sai cấp lần đầu. Phiếu thiếu chứng từ vẫn bị đưa vào hàng như C17 báo riêng là vi phạm điều kiện tiếp nhận, không đưa vào mẫu số đủ điều kiện. Mẫu số bằng 0 nghĩa là chưa có tập dữ liệu để đánh giá, không tự báo 0%.

### 6.3. Tần suất biến thể và tập mẫu

```text
Tỷ trọng một biến thể trong tập ca đã đạt điểm kết thúc
= Số ca của biến thể đó / Tổng ca đạt điểm kết thúc trong phạm vi × 100%
```

Báo rõ tập 14 ca đã tới điểm kết thúc hay toàn bộ 17 ca quan sát. Ba ca mở cần nhóm riêng. Không cộng một tỷ lệ dùng mẫu số 14 với tỷ lệ dùng 17 như các phần của một tổng.

Tần suất cho biết mức xuất hiện trong tập dữ liệu, không cho biết đúng/sai hoặc mức rủi ro. Một biến thể chỉ có một ca nhưng gây sai thẩm quyền vẫn đáng điều tra; không mặc định loại mọi biến thể hiếm khỏi phân tích.

## 7. Tự đối chiếu: nhận diện các đường đi

### 7.1. Quy ước hoạt động của lời giải

Dùng các nhãn:

- `N`: nhận bản gửi; `T`: kiểm tra tiền; `C`: kiểm tra chứng từ.
- `B`: trả yêu cầu bổ sung; `N2`: nhận bản bổ sung nghiệp vụ mới.
- `RT`: định tuyến/vào hàng trưởng bộ phận; `RG`: định tuyến/vào hàng giám đốc.
- `ST`: trưởng bộ phận bắt đầu; `SG`: giám đốc bắt đầu.
- `L`: trả sửa tiền; `X`: ghi nhận sửa cấp và rời hàng cũ theo dữ liệu ca.

Các nhãn diễn tả sự kiện/hoạt động quan sát theo phạm vi; `X → RG` trong C15 giữ được quan hệ sửa và lượt mới, chưa khẳng định mọi hệ thống phải ghi thành đúng hai task. Trong dữ liệu thật cần đối chiếu tên hoạt động nguồn và tránh ghi cùng tác động thành hai lần tạo hàng.

### 7.2. Bốn biến thể đã đạt điểm kết thúc

| Biến thể | Chuỗi theo quy ước | Ca | Số ca |
|---|---|---|---:|
| V-TBP | N → T → C → RT → ST | C01–C04, C07–C08 | 6 |
| V-GD | N → T → C → RG → SG | C05–C06, C09–C12 | 6 |
| V-BS | N → T → C → B → N2 → T → C → RG → SG | C13 | 1 |
| V-SC | N → T → C → RT → X → RG → SG | C15 | 1 |

Có 14 ca đạt điểm kết thúc. V-TBP và V-GD mỗi loại chiếm khoảng 42,86%; V-BS và V-SC mỗi loại khoảng 7,14% trong tập 14. Cùng biến thể có thể chứa cả K1 và K2; hai nhóm cách làm không tự là hai biến thể.

V-BS dài hơn nhưng giữ đúng nhánh bổ sung trước chọn cấp theo dữ kiện. V-SC có người đúng cấp bắt đầu ở cuối, nhưng lịch sử chứa sai cấp lần đầu. Không gọi cả hai cùng là “đường nhiều bước nên cần bỏ” hoặc coi V-SC tuân thủ từ đầu chỉ vì kết quả hiện tại đúng.

### 7.3. Ba chuỗi đang mở tới 12:00

| Ca | Chuỗi đã quan sát | Cách báo |
|---|---|---|
| C14 | N → T → L | Đang chờ bản sửa trong phạm vi một phiếu; chưa có định tuyến |
| C16 | N → T → C → RG | Đã vào hàng đúng, chưa có SG; lượt đang mở |
| C17 | N → T → C → RG, với C cho kết quả thiếu | Đang mở và có vi phạm điều kiện tiếp nhận |

C16 và C17 có cùng chuỗi nhãn ở mức này nhưng khác điều kiện và mức tuân thủ. Đây là lý do biến thể chuỗi phải đọc cùng dữ liệu/quy tắc; chuỗi hoạt động đơn lẻ chưa đủ kết luận đúng.

C14 trả sửa tiền đúng R1, không tự là lỗi phần mềm. Chuỗi ngắn chưa có nghĩa nhanh hoàn tất. Ba ca mở không được đưa vào trung bình ca đã xong bằng một thời gian 0.

## 8. Tự đối chiếu: trung bình chung và cơ cấu ca

### 8.1. Tính thời gian chờ C01–C12

Vì cùng vào hàng 09:00, số phút chờ lần lượt là:

```text
K1: C01 10; C02 12; C03 14; C04 16; C05 60; C06 70
K2: C07  8; C08 10; C09 50; C10 54; C11 56; C12 60
```

| Nhóm | Số ca trong tập con | Tổng phút chờ | Trung bình phút/ca |
|---|---:|---:|---:|
| K1 | 6 | 182 | 30,33 |
| K2 | 6 | 238 | 39,67 |

Nếu chỉ nhìn bảng này, K2 có trung bình cao hơn khoảng 9,33 phút trong tập con đã chọn. Chưa được kết luận “hỗ trợ quy tắc làm tăng chờ” hoặc “K1 tốt hơn toàn diện”. Tập con còn loại ca sửa cấp và ca mở, chưa phản ánh toàn bộ kết quả của hai cách làm.

### 8.2. Phân tầng theo cấp duyệt

| Cấp duyệt | K1: số ca | K1: tổng chờ | K1: trung bình | K2: số ca | K2: tổng chờ | K2: trung bình |
|---|---:|---:|---:|---:|---:|---:|
| Trưởng bộ phận | 4 | 52 | 13 phút | 2 | 18 | 9 phút |
| Giám đốc | 2 | 130 | 65 phút | 4 | 220 | 55 phút |

Ở từng cấp trong mẫu, K2 có thời gian chờ trung bình thấp hơn: 4 phút ở trưởng bộ phận, 10 phút ở giám đốc. Nhưng K2 có 4/6 ca ở giám đốc, còn K1 chỉ 2/6. Nhóm giám đốc trong cả hai cách làm đều chờ lâu hơn nhóm trưởng bộ phận, nên cơ cấu khác nhau có thể làm kết luận trung bình chung đảo chiều.

Có thể kiểm tra bằng công thức trọng số:

```text
K1 chung = (4 × 13 + 2 × 65) / 6 = 30,33 phút
K2 chung = (2 × 9  + 4 × 55) / 6 = 39,67 phút
```

Điều được kết luận là **chênh lệch quan sát phụ thuộc cơ cấu ca**. K2 thấp hơn trong từng cấp chưa đủ chứng minh tác động của cách làm: các ca còn có thể khác giờ, tải, người xử lý, ưu tiên hoặc yếu tố chưa đo. Dữ liệu giả lập không có thiết kế xác định nguyên nhân.

### 8.3. So cùng một cơ cấu giả định

Để minh họa ảnh hưởng trọng số, có thể đặt cùng cơ cấu 50% trưởng bộ phận, 50% giám đốc, giữ các trung bình phân tầng vừa tính:

```text
K1 theo cơ cấu giả định = 0,5 × 13 + 0,5 × 65 = 39 phút
K2 theo cơ cấu giả định = 0,5 × 9  + 0,5 × 55 = 32 phút
```

Đây là phép tính theo **cơ cấu tham chiếu được chọn để minh họa**, không phải thời gian thực tế mới của các ca, dự báo tiết kiệm 7 phút hay bằng chứng K2 gây ra cải thiện. Chọn trọng số cho báo cáo thực tế cần lý do, phạm vi và xác nhận; không chọn cơ cấu chỉ để tạo kết quả thuận lợi.

Nếu một tầng không có ca ở một nhóm, chưa có căn cứ điền trung bình bằng 0 hoặc sao từ nhóm kia. Cần dữ liệu bổ sung hoặc nêu không so được tầng đó. Khi có nhiều mức độ khó hơn trong cùng cấp, có thể cần phân tầng thêm nhưng phải giữ cỡ mẫu và giới hạn số liệu rõ.

## 9. Tự đối chiếu: chờ, sửa và chất lượng

### 9.1. Các khoảng của C13, C15 và C16

| Ca | Phép đo/quan sát có căn cứ | Giới hạn |
|---|---|---|
| C13 | Lượt GD 09:05–09:45 chờ 40 phút | Không tính thời gian bổ sung vào lượt chờ duyệt |
| C15 | Lượt GD 09:10–09:50 chờ 40 phút | Lượt TBP trước đó chưa có mốc bắt đầu; không tính như một lượt chờ hoàn tất |
| C15 | 09:00–09:10 là 10 phút ở hàng cũ rồi chuyển | Có thể báo thời gian nằm ở lượt kết thúc vì sửa, với tên riêng |
| C16 | Từ vào GD 11:00 tới chốt 12:00 có tuổi chờ 60 phút | Chưa có thời gian chờ hoàn tất; không cho vào trung bình bằng 0 |

C13 từ nhận lần đầu 08:30 tới bắt đầu 09:45 là 75 phút. Đó là thời gian trôi qua trong phạm vi ca đã chọn, khác 40 phút chờ của lượt duyệt. Không so trực tiếp 75 phút với trung bình chờ 30,33/39,67 rồi kết luận biến thể bổ sung chậm hơn đúng mức chênh đó.

C15 từ vào hàng đầu 09:00 tới GD bắt đầu 09:50 là 50 phút, gồm lượt cũ và lượt mới. Đừng lấy 09:10 ghi đè lịch sử để báo chỉ còn 40 phút mà không nói có lần định tuyến sai. Muốn so làm lại cần thêm công sức từng hoạt động; các mốc hiện tại chưa đủ suy ra phút-người.

C17 có hàng GD nhưng thiếu điều kiện từ đầu, cần nhóm vi phạm riêng. Không dùng việc đã có mốc vào hàng để coi đó là một ca đủ điều kiện trong phép so chờ hợp lệ.

### 9.2. Tỷ lệ sai cấp trên toàn tập đủ điều kiện đã định tuyến

Theo định nghĩa mục 6, mẫu số gồm:

- C01–C12: 12 phiếu đủ điều kiện được định tuyến.
- C13: đã bổ sung đủ trước lần định tuyến đầu thực tế, nên thêm 1.
- C15: đủ điều kiện nhưng lần đầu chọn sai, thêm 1.
- C16: đủ điều kiện và đã định tuyến đúng dù vẫn đang chờ, thêm 1.

Tổng mẫu số là 15, chỉ C15 sai cấp lần đầu:

```text
Tỷ lệ sai cấp lần định tuyến đầu = 1 / 15 × 100% ≈ 6,67%
```

C14 không có định tuyến, không vào mẫu số. C17 thiếu chứng từ vẫn vào hàng, báo riêng là một vi phạm điều kiện tiếp nhận, không thêm vào mẫu số đủ điều kiện. Có kết quả đúng cuối ở C15 không xóa lỗi lần đầu.

Chỉ số này có tập khác tần suất biến thể hoàn tất: C16 có dữ kiện đủ để đánh giá cấp đã chọn nhưng chưa đủ mốc để tính thời gian chờ hoàn tất. Một ca có thể thuộc mẫu số chỉ số này và chưa thuộc mẫu số chỉ số khác; phải ghi rõ điều kiện từng tập.

### 9.3. Bảng chất lượng và việc mở theo nhóm cách làm

| Nhóm | Tổng ca quan sát | Đủ điều kiện đã định tuyến đầu | Sai cấp đầu | Tỷ lệ sai cấp theo định nghĩa | Vi phạm điều kiện tiếp nhận | Ca chưa tới điểm kết thúc |
|---|---:|---:|---:|---:|---:|---:|
| K1 | 8 | 7 | 1 | 14,29% | 0 | 1: C14 |
| K2 | 9 | 8 | 0 | 0% trong tập mẫu | 1: C17 | 2: C16, C17 |

K2 có 0/8 sai cấp trong tập đủ điều kiện, nhưng có C17 vi phạm điều kiện tiếp nhận. Không dùng chỉ số 0% để kết luận toàn bộ K2 không có lỗi hoặc chất lượng vượt trội. K1 có C14 đầu vào không hợp lệ được trả đúng quy tắc; đó không là lỗi phần mềm chỉ vì chưa vào hàng.

Ca mở C14, C16, C17 khác lý do, không nên gộp rồi gọi chung là “bị tắc do người duyệt”. Cần điều kiện đầu vào, trạng thái hiện tại và bên thực sự có việc tiếp theo.

## 10. Đánh giá ảnh hưởng để chọn hướng khảo sát tiếp

### 10.1. Đừng chỉ xếp hạng theo số bước

| Biến thể/nhóm | Quan sát | Câu hỏi cần khảo sát tiếp |
|---|---|---|
| V-TBP/V-GD | Đúng nhánh theo ngưỡng, chờ khác nhau giữa cấp và cách làm | Tải, phân công, thông báo và độ khó có tương đương không? |
| V-BS | Có vòng bổ sung hợp lệ trước định tuyến | Vì sao chứng từ thiếu ban đầu, hướng dẫn và nguồn cấp chứng từ thế nào? |
| V-SC | Có sai cấp đầu rồi sửa, phát sinh đường đi thêm | Dữ liệu/quy tắc/công cụ/thao tác nào góp phần gây sai, có bao nhiêu ca tương tự? |
| Ca mở C16 | Đã đúng cấp nhưng vẫn chờ | Tuổi chờ, quyền phân công, khả năng tiếp nhận và công việc hiện hành ra sao? |
| C17 | Bỏ qua điều kiện chứng từ | Vì sao kiểm soát không chặn, có đường nào khác qua được điều kiện không? |

Bỏ bước trả bổ sung sẽ làm V-BS ngắn hơn nhưng trái R2 nếu chứng từ vẫn thiếu. Cải tiến có thể hướng tới đầu vào đầy đủ hơn hoặc khả năng bổ sung dễ hơn, đồng thời vẫn kiểm tra đủ điều kiện. Không biến bỏ kiểm soát thành “tối ưu đường đi”.

Sửa nguyên nhân của V-SC có thể giảm làm lại, nhưng dữ liệu chỉ một ca chưa cho tần suất toàn hệ thống hay số phút chắc chắn tiết kiệm. Cần nguồn rộng hơn và công sức thực tế nếu muốn ước lượng lợi ích.

### 10.2. Bảng lập luận cho một đề xuất

```text
Câu hỏi và phạm vi:
Biến thể/nhóm ca, điều kiện và số lượng:
Quan sát định lượng, chất lượng và ca mở:
Bằng chứng của một số ca cụ thể:
Giải thích có thể có, phần chưa biết:
Phương án cần thử, quy tắc không được mất:
Tiêu chí và cách đo trước/sau:
Người cần xác nhận và giới hạn kết luận:
```

Ví dụ với K2, kết luận phù hợp là: trung bình chờ trong từng cấp thấp hơn ở tập con quan sát, cơ cấu cấp khác nhau làm trung bình chung cao hơn; chưa đủ chứng minh do hỗ trợ quy tắc. Cần khảo sát C17, ca mở và điều kiện vận hành trước khi khuyến nghị mở rộng dựa vào kết quả này.

### 10.3. Kiểm tra sau thay đổi trên cùng nền

Giữ cùng ranh giới, điều kiện ca, cách ghi sự kiện, chỉ số và thời điểm chốt. Nếu phiên bản mới ghi chi tiết hơn, số biến thể có thể tăng chỉ vì thêm nhãn nhật ký. Cần ánh xạ cùng mức hoạt động trước khi nói quy trình đã phức tạp hơn.

Theo dõi cả chất lượng và tồn việc, không chỉ nhóm đã hoàn tất nhanh. Một phương án đẩy ca khó ra ngoài phạm vi đo có thể làm trung bình giảm nhưng chưa cải thiện trải nghiệm toàn luồng.

Nếu thử một cách làm mới, chốt trước cách chọn ca, nhóm so sánh, giả định về tải và tiêu chí dừng/điều tra. Có thể dùng kết quả để học và điều chỉnh; chưa cần gán ngay mọi khác biệt thành tác động nhân quả.

## 11. Hai cảnh báo khi dựng biến thể từ thông điệp

### 11.1. Hoàn tiền: vòng lặp giả có thể che hoặc phóng đại tác động

Tình huống độc lập được cung cấp: đơn 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Phải tách lần tiếp nhận, yêu cầu nghiệp vụ và giao dịch tiền trước khi dựng biến thể.

Nếu hai khoản hợp lệ đã hoàn thành và bản trùng không có tác động mới, tổng đã hoàn là 500.000 đồng, số còn lại sau hoàn là 400.000 đồng. Không tạo một biến thể “hoàn ba lần” chỉ từ ba dòng nhận thông điệp. Ngược lại, nếu đã có tiền ra hai lần cho cùng yêu cầu, không xóa bằng chứng tác động thứ hai bằng cách gộp mọi dòng cùng mã.

Số còn lại không phải lợi nhuận; yêu cầu mới tiếp nhận chưa có bằng chứng hoàn thành không được tính như đã hoàn. So sánh số bước/chi phí mà chưa phân biệt các lớp này có thể sai cả tần suất lẫn mức ảnh hưởng.

### 11.2. API giao hàng: thứ tự nhận không tự là đường nghiệp vụ

Đối soát sự kiện theo mã vận đơn và mã sự kiện. Ví dụ giả lập nhận E-02, rồi E-01, rồi E-02 cùng nội dung cho VD-01 có ba lần nhận nhưng hai cặp mã phân biệt. Cần căn cứ thứ tự/phát sinh từ nguồn và quy tắc vòng đời để dựng đường nghiệp vụ, không chỉ theo giờ tiếp nhận.

Bản trùng không được gây thông báo giao hàng lần hai. Cùng cặp mã khác nội dung là xung đột cần xử lý theo hợp đồng. Thiếu một mã chưa chứng minh sự kiện thất lạc; cần kỳ vọng nguồn và điều kiện chờ/đối soát đã thống nhất, không suy từ tên E-01/E-02 rằng phải có E-03.

Nếu người vận hành tra cổng đối tác hoặc ghi bảng ngoài ứng dụng, chuỗi nhật ký ứng dụng có thể chưa chứa toàn bộ công việc. Ghi giới hạn đó khi so sánh biến thể “ít bước” với biến thể có đủ dấu vết, thay vì kết luận ít nhật ký là ít công sức.

## 12. Bài tập bổ sung

Làm phần này trước khi xem mục 13. Dùng dữ liệu đã cho, không tự bổ sung chính sách phê duyệt cuối cùng.

### Bài 1. Định nghĩa lại khóa biến thể

Nếu gom RT và RG thành nhãn “Vào hàng”, ST và SG thành “Bắt đầu”, V-TBP và V-GD thay đổi thế nào? Còn cần giữ thuộc tính cấp để kiểm tra R3 không? Có thể so số lượng biến thể sau gom với số lượng trước gom như hai phiên bản vận hành không?

### Bài 2. Đọc hai kết quả trái chiều

Tính lại trung bình K1/K2 trên C01–C12, rồi theo từng cấp. Giải thích bằng số lượng ca vì sao K2 thấp hơn trong mỗi tầng nhưng cao hơn ở trung bình chung. Phép tính cơ cấu 50%–50% có phải số liệu thời gian thực tế hay lợi ích đã chứng minh không?

### Bài 3. Kiểm tra mẫu số

Vì sao C13 và C16 thuộc mẫu số sai cấp lần đầu dù một ca từng thiếu chứng từ và một ca chưa bắt đầu? Vì sao C17 không thuộc mẫu số đó? Nếu chỉ dùng 14 ca đã tới điểm kết thúc làm mẫu số mọi chỉ số thì sai ở đâu?

### Bài 4. Phân biệt ca mở và biến thể lỗi

C14, C16 và C17 đều có chuỗi ngắn hơn các ca hoàn tất. Có được kết luận chúng nhanh hơn không? C16 và C17 có cùng nhãn đường đã quan sát, có được kết luận cùng mức tuân thủ không? Nêu dữ liệu và kết quả cần đọc thêm.

### Bài 5. Chọn hướng cải tiến

Một nhóm đề nghị bỏ đường bổ sung vì V-BS có nhiều bước nhất, đưa phiếu vào cấp theo số tiền trước rồi yêu cầu chứng từ sau. Nhóm khác chọn K1 vì 30,33 thấp hơn 39,67. Đánh giá hai lập luận và viết kết luận ngắn có giới hạn phù hợp.

### Bài 6. Giữ các ca biên

Với đầu vào mới: số tiền 0/thiếu; 19.999.999 đồng/thiếu; 19.999.999 đồng/đủ; 20.000.000 đồng/đủ; 20.000.000,5 đồng/đủ, hãy nêu kết quả đúng. Giá trị cuối là số có phần thập phân. Những kết quả nào là nhánh hợp lệ, kết quả nào cho thấy vi phạm nếu vẫn vào hàng?

## 13. Tự đối chiếu bài tập bổ sung

### Bài 1

Hai chuỗi đi thẳng có thể gộp thành một biến thể theo khóa nhãn mới. Vẫn cần cấp, số tiền và căn cứ đủ chứng từ để kiểm tra R3. Số biến thể giảm có thể chỉ do thay mức chi tiết, không chứng minh vận hành đơn giản hoặc tốt hơn. Cần ánh xạ cùng nền khi so các kỳ/phiên bản.

### Bài 2

K1 chung `182/6 = 30,33`, K2 chung `238/6 = 39,67` phút. Tầng TBP: K1 13, K2 9 phút; tầng GD: K1 65, K2 55 phút. K2 có 4/6 ca ở tầng chờ lâu hơn, K1 có 2/6, nên cơ cấu làm trung bình chung khác hướng so từng tầng.

Kết quả 39/32 phút theo trọng số 50%–50% là phép tính tham chiếu giả định, không thay dữ liệu thực tế và chưa chứng minh tiết kiệm do cách làm. Cần điều kiện tương đương và bằng chứng bổ sung để đánh giá nguyên nhân.

### Bài 3

C13 đã đủ điều kiện khi lần đầu định tuyến thực tế; trước đó chỉ trả bổ sung nên không có lần định tuyến để tính. C16 đã có quyết định cấp và đủ đầu vào để đối chiếu, dù chưa có mốc bắt đầu để tính chờ hoàn tất. C17 chưa đủ chứng từ lúc bị định tuyến nên báo riêng là vi phạm điều kiện tiếp nhận.

Mẫu số sai cấp là 15, tử số 1, khoảng 6,67%. Mẫu số tần suất biến thể hoàn tất là 14. Lấy chung 14 sẽ bỏ C16 khỏi chất lượng quyết định đã biết và trộn điều kiện chọn tập. Mẫu số bằng 0 thì chưa đánh giá được, không tự ghi 0%.

### Bài 4

Chuỗi ca mở chưa chứa toàn bộ đường đi, không có căn cứ nói nhanh hơn. C14 đang chờ sửa đầu vào sau nhánh đúng; C16 đủ điều kiện, đúng cấp, có tuổi chờ 60 phút; C17 chưa đủ chứng từ nhưng vẫn vào hàng, đã có vi phạm cần điều tra.

Cùng nhãn đường không đảm bảo cùng kết quả kiểm tra. Cần đọc nội dung tại lần gửi, kết quả tiền/chứng từ, quyết định thực tế, trạng thái mở và mốc đúng nghĩa. Không tự điền thời gian 0 hoặc coi giờ chốt là mốc bắt đầu.

### Bài 5

Bỏ bổ sung và chọn cấp khi chứng từ thiếu trái R2. Số bước ít hơn chưa là cải tiến nếu điều kiện nghiệp vụ bị mất. Có thể cải thiện đầu vào và hỗ trợ bổ sung nhưng phải giữ tiền → chứng từ → chọn cấp.

Chọn K1 từ riêng trung bình chung bỏ qua cơ cấu cấp, tập ca đã chọn và các vấn đề chất lượng. Kết luận phù hợp là các chênh lệch đã quan sát cần phân tầng và kiểm tra cùng ca lỗi/mở; chưa đủ để khẳng định phương án nào tốt hơn toàn quy trình hoặc gây ra cải thiện.

### Bài 6

Số tiền 0 không qua R1, chưa chọn cấp. 19.999.999 đồng thiếu chứng từ phải bổ sung trước chọn cấp. Cùng số đó đủ điều kiện thuộc TBP. Đúng 20.000.000 đồng đủ điều kiện thuộc GD. 20.000.000,5 đồng không là số nguyên, chưa chọn cấp; không làm tròn để cho qua.

Trả sửa tiền hoặc trả bổ sung theo điều kiện là nhánh hợp lệ, không tự là lỗi hệ thống. Nếu các ca không nguyên dương hoặc thiếu chứng từ vẫn vào hàng, đó là vi phạm điều kiện tiếp nhận. Nếu phiếu đủ điều kiện đúng 20 triệu vào TBP, đó là sai cấp theo R3.

## 14. Sản phẩm bàn giao của BA

Bộ phân tích nên có câu hỏi/phạm vi, đơn vị ca, quy tắc dựng biến thể, nguồn và chất lượng dữ liệu, bảng ca/chuỗi, số đo có mẫu số rõ và ví dụ giải thích chênh lệch. Giữ phần chưa biết và kế hoạch kiểm chứng tiếp theo cạnh kết luận, thay vì chỉ xuất một bảng xếp hạng.

Trong hồ sơ năng lực, có thể trình bày bảng trung bình chung và bảng phân tầng cùng một ca C13/C15/C16 để giải thích giới hạn. Nêu toàn bộ tình huống là giả lập. Giá trị của sản phẩm nằm ở khả năng chọn nền so sánh đúng, bảo vệ quy tắc và cho người khác tái tính kết quả, không ở việc tìm một đường đi luôn ngắn nhất.