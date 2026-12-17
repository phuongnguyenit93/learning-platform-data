# Thiết kế xử lý ngoại lệ, khôi phục và cơ chế chuyển cấp

Quy trình To-Be cần mô tả việc phải làm khi đầu vào chưa đạt, người nhận chưa xử lý, hệ thống gián đoạn hoặc đối tác chưa xác nhận kết quả. Nếu chỉ có đường đi thuận lợi, người vận hành dễ phải tự quyết định: gửi lại hay chờ, trả sửa hay chuyển cấp, đánh dấu thất bại hay coi là hoàn tất.

Business Analyst (BA) cần thiết kế các đường xử lý đó với điều kiện, trách nhiệm và bằng chứng rõ ràng. Bài học dùng quy trình duyệt phiếu đề nghị chi làm tình huống chính. Một ca hoàn tiền độc lập được dùng để phân tích timeout, yêu cầu gửi trùng và khôi phục trạng thái.

Các cơ chế nhắc việc, thử lại và điều phối được đề xuất trong bài là giả định thiết kế. Chúng không tự tạo ra SLA, quyền duyệt hoặc chính sách ngoại lệ của doanh nghiệp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân loại nhánh nghiệp vụ dự kiến, lỗi dữ liệu, gián đoạn kỹ thuật và kết quả chưa rõ.
- Xác định hành động khôi phục theo trạng thái thực tế, không chỉ theo thông báo lỗi.
- Phân biệt nhắc việc, chuyển cấp điều phối và chuyển thẩm quyền quyết định.
- Thiết kế thử lại có liên kết với cùng một yêu cầu nghiệp vụ.
- Giữ lịch sử khi sửa phân công hoặc xử lý lại.
- Viết tiêu chí đóng ngoại lệ dựa trên bằng chứng.
- Đo thời gian chờ và sai cấp mà không xóa tác động trước khôi phục.

## 2. Ngoại lệ không phải một nhóm tình huống có cùng cách xử lý

| Loại tình huống | Ví dụ | Hướng thiết kế |
|---|---|---|
| Đầu vào chưa hợp lệ | Số tiền bằng 0 hoặc có phần thập phân | Phản hồi và sửa, chưa đi đến chọn cấp |
| Đầu vào hợp lệ nhưng thiếu điều kiện tiếp theo | Số tiền đúng nhưng thiếu chứng từ | Trả bổ sung trước khi chọn cấp |
| Lỗi định tuyến | Phiếu 20 triệu đến trưởng bộ phận | Giữ dấu vết, sửa nơi nhận theo quy tắc |
| Chậm hoặc chưa có người bắt đầu | Phiếu đủ điều kiện đang ở hàng đợi | Theo dõi tuổi hàng đợi, nhắc hoặc điều phối theo cơ chế đã chốt |
| Gián đoạn kỹ thuật có kết quả xác định | Bước chưa thực hiện và có bằng chứng chưa tạo tác động | Xem xét thử lại có kiểm soát |
| Kết quả chưa rõ | Đã gửi yêu cầu nhưng hết thời gian chờ phản hồi | Tra cứu/đối soát trước khi suy ra thất bại hoặc tạo tác động mới |
| Quyết định nghiệp vụ không chấp thuận | Cấp phù hợp từ chối phiếu sau xem xét | Có thể là kết quả hợp lệ, không mặc nhiên là lỗi kỹ thuật |

Thiếu chứng từ có thể là một nhánh đã được dự kiến trong quy trình. Việc phân loại nó là “ngoại lệ” trong tài liệu vận hành không làm thay đổi quy tắc xử lý.

Không đưa mọi trường hợp vào cùng một task **Xử lý lỗi**. Mỗi loại cần đầu mối, dữ liệu và điều kiện kết thúc khác nhau.

## 3. Mô tả một ngoại lệ như một đơn vị công việc

Một bản thiết kế xử lý ngoại lệ nên có:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Điều kiện phát sinh | Sự kiện hoặc kết quả nào làm nhánh này được kích hoạt? |
| Trạng thái đã biết | Điều gì có bằng chứng, điều gì chưa xác định? |
| Đơn vị liên quan | Mã phiếu, phiên bản, yêu cầu hoặc giao dịch nào? |
| Hành động được phép | Trả sửa, tra cứu, thử lại, điều phối hay xác nhận kết quả? |
| Người/bên thực hiện | Ai làm tiếp và ai giải quyết khi chưa rõ đầu mối? |
| Dữ liệu và lịch sử | Cần giữ đầu vào, kết quả, các lần thử và lần sửa nào? |
| Điều kiện chuyển cấp | Khi nào cần thêm hỗ trợ, ai nhận và họ được quyết định điều gì? |
| Điều kiện đóng | Bằng chứng nào cho biết ngoại lệ đã được giải quyết? |

Thông báo “đã có người xử lý” chưa phải bằng chứng ngoại lệ đã đóng. Gửi nhắc việc cũng chưa có nghĩa phiếu đã được quyết định.

Có thể quản lý trạng thái của phiếu và trạng thái của vụ việc ngoại lệ riêng. Ví dụ, phiếu vẫn đang chờ duyệt trong khi vụ việc điều phối ở trạng thái đang xác minh. Không đổi phiếu thành “hoàn thành” chỉ để đóng một cảnh báo.

## 4. Nguyên tắc khôi phục về trạng thái nghiệp vụ đúng

Khôi phục là đưa quá trình trở lại một trạng thái có thể giải thích và tiếp tục hợp lệ. Nó không nhất thiết là trở về dòng lệnh hoặc màn hình trước khi lỗi.

Các nguyên tắc:

1. Xác định tác động nào đã xảy ra trước khi chọn cách xử lý lại.
2. Giữ cùng mã nghiệp vụ và liên kết các lần thử, thay vì tạo yêu cầu mới không liên quan.
3. Không xóa dữ liệu hoặc thời điểm ban đầu để làm lịch sử trông đúng.
4. Sau sửa dữ liệu, kiểm tra lại điều kiện trên phiên bản hiện tại.
5. Không dùng cơ chế khôi phục để bỏ qua điều kiện hoặc thẩm quyền.
6. Đóng vụ việc khi có bằng chứng phù hợp, không chỉ khi không còn thông báo lỗi.

### 4.1. Thử lại, sửa dữ liệu và bù trừ khác nhau

| Cách xử lý | Ý nghĩa | Điểm cần làm rõ |
|---|---|---|
| Sửa rồi gửi lại | Người dùng thay đầu vào chưa đạt | Phiên bản nào được kiểm tra, kết quả cũ còn áp dụng không? |
| Thử lại | Thực hiện lại một bước hoặc lần truyền | Có tạo tác động trùng không, cách nhận biết cùng yêu cầu là gì? |
| Tra cứu/đối soát | Tìm kết quả thực tế từ nguồn phù hợp | Nguồn nào xác nhận trạng thái và liên kết bằng mã nào? |
| Bù trừ nghiệp vụ | Thực hiện hành động riêng để xử lý tác động đã xảy ra | Có được phép, có khả thi và có quy tắc riêng không? |

Khôi phục một bản ghi cục bộ không tự đảo ngược tác động ở hệ thống bên ngoài. Một hành động bù trừ phải được thiết kế và cho phép rõ ràng; không mặc định có thể “rollback” mọi kết quả thực tế.

### 4.2. Timeout là chưa nhận được kết quả trong thời gian chờ

Sau timeout, có thể bên nhận chưa thực hiện, đang thực hiện hoặc đã hoàn tất nhưng phản hồi chưa đến. Nếu chưa có bằng chứng phân định, trạng thái nghiệp vụ là chưa rõ.

Thử lại an toàn cần cơ chế liên kết và xử lý lặp phù hợp. Chỉ đặt cùng một mã ở phía gửi chưa tự bảo đảm bên nhận không thực hiện hai lần; cần hợp đồng hành vi được xác nhận.

Một kế hoạch thử lại phải có điều kiện, giới hạn và cách chuyển xử lý khi chưa giải quyết được. Không tự đặt số lần hoặc chu kỳ khi chưa có căn cứ, cũng không để thử lại vô hạn.

## 5. Chuyển cấp cần nêu rõ chuyển điều gì

### 5.1. Ba cơ chế thường bị nhầm

| Cơ chế | Mục đích | Điều không tự thay đổi |
|---|---|---|
| Nhắc việc | Làm người đang chịu trách nhiệm biết cần hành động | Không tạo quyết định nghiệp vụ |
| Chuyển cấp điều phối | Nhờ đầu mối khác giải quyết tắc nghẽn, phân định trách nhiệm hoặc nguồn lực | Không tự thay người có quyền duyệt |
| Chuyển thẩm quyền quyết định | Thay đổi nơi được phép ra quyết định theo một quy tắc đã xác nhận | Không được suy ra chỉ từ thời gian chờ |

Ví dụ, thông báo cho chủ sở hữu quy trình rằng một phiếu đang chờ lâu là điều phối. Điều đó không mặc nhiên cho phép chủ sở hữu quyết định thay trưởng bộ phận hoặc giám đốc.

Nếu nghiệp vụ có ủy quyền hoặc thay thế, cần xác nhận điều kiện, phạm vi, thời gian và bằng chứng. Bài học chưa có các dữ kiện đó nên không tạo cơ chế thay người duyệt.

### 5.2. Nội dung một cơ chế chuyển cấp

Cần mô tả:

- Điều kiện kích hoạt và mốc thời gian làm căn cứ.
- Phạm vi phiếu hoặc ngoại lệ áp dụng.
- Người nhận và việc họ phải thực hiện.
- Quyền hạn và giới hạn.
- Cách tránh tạo nhiều cảnh báo cùng một tình huống.
- Cách ghi nhận phản hồi và kết quả.
- Khi nào ngừng nhắc hoặc đóng vụ việc điều phối.

Nếu chỉ ghi “quá lâu thì escalates”, nhóm triển khai không biết bao lâu, đến ai, giữ hay hủy công việc đang chờ và có thay đổi quyền quyết định không.

## 6. Tình huống chính: ngoại lệ trong duyệt phiếu đề nghị chi

### 6.1. Quy tắc bắt buộc

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Số tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Phân công không phải chấp thuận khoản chi. Dữ kiện không cung cấp SLA, quyền tự duyệt, cơ chế ủy quyền hoặc danh mục chứng từ cụ thể.

### 6.2. Giả định để thiết kế

Bài giả định:

- Người đề nghị sửa số tiền và bổ sung chứng từ.
- Kế toán tiếp nhận kiểm tra và điều phối phân công.
- Hệ thống có thể hỗ trợ kiểm tra, định tuyến, lưu lịch sử và nhắc việc.
- Phiếu sửa hoặc bổ sung được kiểm tra lại từ số tiền trên dữ liệu hiện tại.
- Mô hình kết thúc khi cấp phù hợp hoàn tất quyết định, chưa gồm thanh toán.

Một cơ chế minh họa được đề xuất: **nếu phiếu đủ điều kiện đã phân công nhưng chưa bắt đầu sau 30 phút theo giờ lịch, thông báo đầu mối điều phối**. Mức 30 phút chỉ là giả định học tập, không phải SLA hay chính sách đã có. Cơ chế này không đổi cấp duyệt và không tự phê duyệt.

Đầu mối điều phối và quyền xử lý cụ thể vẫn cần doanh nghiệp xác nhận trước khi triển khai thật.

### 6.3. Ma trận ngoại lệ và khôi phục

| Mã | Điều kiện | Hành động thiết kế | Người/bên thực hiện | Bằng chứng đóng |
|---|---|---|---|---|
| E1 | Số tiền không nguyên dương | Trả để sửa, chưa kiểm tra tiếp để chọn cấp | Người đề nghị; cơ chế kiểm tra tiếp nhận | Bản gửi lại được kiểm tra hợp lệ hoặc vụ việc được xử lý theo trạng thái đã xác nhận |
| E2 | Số tiền hợp lệ, chứng từ thiếu | Yêu cầu bổ sung rõ, chưa chọn cấp | Kế toán và người đề nghị | Đúng phiên bản được xác nhận đủ điều kiện |
| E3 | Chọn hoặc phân công sai cấp | Ngăn tiếp tục đường sai, xác minh và sửa có lịch sử | Đầu mối điều phối theo quyền được chốt | Phiếu đến đúng cấp, lỗi lần đầu vẫn truy được |
| E4 | Đủ điều kiện, đang chờ chưa bắt đầu | Theo dõi tuổi; nhắc/điều phối theo cơ chế đã xác nhận | Hệ thống hỗ trợ và đầu mối điều phối | Nơi nhận và hành động được xác định; nếu đã bắt đầu có mốc thực tế |
| E5 | Cơ chế phân công lỗi, chưa rõ đã tạo việc hay chưa | Tra cứu theo mã phiếu/yêu cầu trước khi tạo lại | Thành phần hỗ trợ và người vận hành được giao | Xác nhận chỉ có công việc hợp lệ cần tiếp tục |
| E6 | Đã bắt đầu nhưng thiếu thời điểm | Làm rõ dữ liệu, không gán chờ bằng 0 | Người/nguồn chịu trách nhiệm ghi nhận | Có bằng chứng hợp lệ hoặc báo giới hạn dữ liệu |

Việc “ngăn tiếp tục đường sai” trong E3 phải được thiết kế theo trạng thái thực tế và khả năng hệ thống. Nếu đã có quyết định sai thẩm quyền, không âm thầm sửa nhãn người duyệt; cần giữ bằng chứng và xin cách xử lý nghiệp vụ từ người có thẩm quyền xác nhận quy tắc.

Với E1, cách kết thúc phiếu khi người dùng không gửi lại chưa được cung cấp. Bài không tự đặt thời hạn hủy hoặc xóa.

## 7. Giữ đúng thẩm quyền khi chuyển cấp điều phối

Một phiếu 19.999.999 đồng đủ chứng từ thuộc trưởng bộ phận. Nếu chờ quá mốc minh họa, hệ thống có thể thông báo đầu mối điều phối theo thiết kế, nhưng không tự chuyển sang giám đốc vì “cấp cao hơn”.

Phiếu đúng 20.000.000 đồng đủ chứng từ thuộc giám đốc. Việc giám đốc chưa bắt đầu không cho phép trưởng bộ phận quyết định thay theo dữ kiện hiện có.

Phiếu đúng 20.000.000 đồng nhưng thiếu chứng từ chưa đến bước chọn cấp. Không tạo phân công giám đốc với lý do cần nhắc người có thẩm quyền giúp thúc đẩy hồ sơ.

Một vụ việc điều phối có thể được giải quyết khi tìm được nơi nhận và xác nhận hành động tiếp theo, trong khi phiếu vẫn chưa hoàn tất. Cần phân biệt kết thúc việc hỗ trợ và kết thúc quyết định nghiệp vụ.

Khi phiếu đã bắt đầu, không tạo mới một nhắc “chưa bắt đầu” dựa trên dữ liệu cũ. Cơ chế kiểm tra điều kiện tại lúc gửi cảnh báo giúp tránh thông tin không còn đúng.

## 8. Biểu diễn trong BPMN khi cần

| Tình huống | Cách mô hình hóa có thể phù hợp | Điều cần tránh |
|---|---|---|
| Kiểm tra số tiền hoặc chứng từ | Task tạo kết quả rồi gateway độc quyền rẽ nhánh | Coi mọi nhánh không đạt là một lỗi kỹ thuật |
| Nhắc trong khi việc chính vẫn tiếp tục chờ/thực hiện | Cơ chế timer không ngắt phù hợp với activity đang mô tả | Dùng timer ngắt rồi vô tình hủy công việc chính |
| Chờ phản hồi hoặc timer cạnh tranh | Event-based gateway và catching event phù hợp | Coi timer thắng là bằng chứng đối tác chưa thực hiện |
| Activity phát ra lỗi được mô hình hóa | Boundary error hoặc đường xử lý phù hợp khi ngữ nghĩa đã xác định | Giả định mọi thông báo kỹ thuật tự động trở thành BPMN error |
| Bù trừ tác động đã hoàn tất | Cơ chế bù trừ được định nghĩa rõ nếu mô hình cần | Coi ký hiệu compensation tự đảo ngược mọi dữ liệu hoặc tác động bên ngoài |

Cần xác định hoạt động chứa timer và ý nghĩa ngắt/không ngắt theo công cụ BPMN. Không chỉ thêm một đồng hồ vào hình rồi để người đọc tự suy ra việc chính còn tồn tại hay đã bị hủy.

Trong một pool nội bộ, các lane chuyển việc bằng sequence flow. Message flow mô tả trao đổi giữa các participant ở pool khác nhau. Chú thích timer hoặc quyền điều phối không thay thế điều kiện và đường xử lý cụ thể.

## 9. Ca độc lập: hoàn tiền sau timeout và yêu cầu gửi trùng

### 9.1. Dữ kiện

Một đơn hàng có số tiền **900.000 đồng**, với hai yêu cầu hoàn tiền nghiệp vụ khác nhau:

- R1: 300.000 đồng.
- R2: 200.000 đồng.
- Yêu cầu thứ hai R2 được gửi trùng.

Đây là ca độc lập với duyệt chi. Không áp dụng ngưỡng trưởng bộ phận/giám đốc vào ca hoàn tiền.

Để thực hành khôi phục, bổ sung các dữ kiện giả lập:

- R1 đã được đối soát thành công một lần.
- Lần truyền R2 lúc 10:00 hết thời gian chờ phản hồi lúc 10:01.
- Lúc 10:02 có bản gửi lại cùng yêu cầu R2, cùng số tiền và cùng định danh nghiệp vụ.
- Nguồn đối soát lúc 10:05 xác nhận R2 đã thành công một lần, có tham chiếu kết quả tương ứng.

Nguồn đối soát xác nhận kết quả trong dữ liệu học tập. Bài không giả định mạng tự bảo đảm thực hiện đúng một lần.

### 9.2. Phân biệt yêu cầu nghiệp vụ và lần truyền

| Đối tượng | Số lượng | Ý nghĩa |
|---|---:|---|
| Yêu cầu nghiệp vụ hoàn tiền | 2 | R1 và R2 |
| Lần truyền R2 trong tình huống | 2 | Bản đầu và bản gửi lại cùng yêu cầu |
| Kết quả thành công được xác nhận | 2 | R1 thành công một lần, R2 thành công một lần |

Không đếm bản gửi lại R2 thành R3. Không nhận biết trùng chỉ bằng số tiền: hai yêu cầu thật sự khác nhau có thể cùng số tiền, còn một yêu cầu gửi lại phải giữ liên kết với yêu cầu ban đầu.

Một khóa liên kết thực hành có thể gồm mã đơn hàng và mã yêu cầu hoàn tiền. Cách mã đó được dùng ở cả hai phía, và bên nhận xử lý lặp ra sao, phải được xác nhận trong hợp đồng tích hợp.

### 9.3. Đường xử lý khôi phục đề xuất

```text
Nhận R2
  -> Ghi yêu cầu nghiệp vụ và liên kết lần truyền
  -> Gửi đến bên thực hiện
     -> Có kết quả xác nhận: cập nhật theo bằng chứng
     -> Timeout: giữ trạng thái chưa rõ
        -> Tra cứu/đối soát theo cùng mã
           -> Thành công: ghi nhận kết quả một lần
           -> Có bằng chứng chưa thực hiện: xử lý theo cơ chế thử lại đã chốt
           -> Vẫn chưa rõ: chuyển đầu mối điều phối, tiếp tục giữ chưa rõ
```

Sơ đồ chữ chỉ minh họa logic, không phải bản vẽ đầy đủ ký pháp BPMN.

Khi bản R2 gửi trùng đến lúc 10:02, hệ thống cần liên kết với yêu cầu đang có. Không tự tạo một tác động hoàn tiền mới vì bản đầu chưa có phản hồi.

Nếu cơ chế bên nhận hỗ trợ xử lý lặp theo cùng khóa, có thể sử dụng đúng theo hợp đồng. Nếu chưa biết cơ chế đó, không tuyên bố gửi lại chắc chắn an toàn; cần tra cứu và làm rõ thiết kế.

### 9.4. Kết quả sau đối soát

Khi đã xác nhận cả hai yêu cầu thành công một lần:

```text
Tổng đã hoàn = 300.000 + 200.000 = 500.000 đồng
Phần còn lại của đơn = 900.000 − 500.000 = 400.000 đồng
```

Không tính 300.000 + 200.000 + 200.000 = 700.000 đồng chỉ vì R2 có hai lần truyền.

Tại thời điểm timeout, chỉ biết R1 đã thành công và R2 chưa rõ; không tự ghi R2 thất bại hoặc cho rằng toàn bộ phần 200.000 đồng đó chưa tạo tác động. Nếu hệ thống cần giữ chỗ cho yêu cầu đang chờ để kiểm soát các yêu cầu tiếp theo, phải đặc tả quy tắc riêng. Bài không tự đặt một chính sách số dư hoặc quyền tạo yêu cầu mới.

### 9.5. Đóng ngoại lệ dựa trên bằng chứng

Vụ việc timeout R2 có thể được đóng khi:

- Kết quả từ nguồn phù hợp liên kết đúng R2 và đơn hàng.
- Bản ghi nghiệp vụ phản ánh một kết quả thành công.
- Các lần truyền vẫn truy được.
- Tổng và phần còn lại được tính nhất quán.
- Không còn bản xử lý cục bộ độc lập có thể tạo tác động R2 thêm lần nữa theo thiết kế.

Phản hồi đến muộn sau khi đã đối soát vẫn phải liên kết cùng R2. Không tạo một lần hoàn mới hoặc ghi thêm một thành công vì đó là kênh thông tin khác.

Nếu dữ liệu mâu thuẫn, giữ vụ việc cần làm rõ; không chọn kết quả thuận lợi để đóng cảnh báo. Nếu đã có tác động bên ngoài, sửa trạng thái cục bộ không làm tác động đó tự biến mất.

## 10. Dữ liệu và trách nhiệm cho khôi phục

| Dữ liệu | Mục đích |
|---|---|
| Mã phiếu/yêu cầu nghiệp vụ | Giữ cùng đơn vị xuyên qua sửa hoặc thử lại |
| Phiên bản đầu vào | Biết kết quả áp dụng cho dữ liệu nào |
| Mã lần truyền/lần thử | Phân biệt các lần giao tiếp của cùng yêu cầu |
| Trạng thái nghiệp vụ đã biết | Không nhầm chưa rõ với thất bại |
| Thời điểm và nguồn kết quả | Tái hiện thứ tự, độ trễ và căn cứ |
| Người/thành phần thực hiện | Xác định nơi xử lý tiếp và phân tích nguyên nhân |
| Lịch sử phân công và chuyển | Giữ ảnh hưởng của sai lệch ban đầu |
| Vụ việc điều phối | Theo dõi vấn đề, đầu mối, hành động và bằng chứng đóng |
| Kết quả đối soát | Giải thích cách chuyển từ chưa rõ sang xác định |

Đầu mối nghiệp vụ xác nhận cách xử lý các tình huống chưa có quy tắc. Nhóm kỹ thuật hỗ trợ tra cứu và khôi phục theo đặc tả. Bên ngoài cung cấp bằng chứng trong phạm vi giao tiếp đã thống nhất. Vai trò cụ thể cần được tổ chức xác nhận; không ghi “IT xử lý mọi lỗi” cho cả vấn đề thẩm quyền hoặc dữ liệu nghiệp vụ.

## 11. Thực hành

Phần này chỉ chứa đề bài. Hãy tự thực hiện trước khi đọc phần tự đối chiếu.

### Bài 1. Thiết kế nhánh ngoại lệ duyệt chi

Với mỗi tình huống, nêu trạng thái đã biết, việc tiếp theo, người/bên thực hiện và điều kiện đóng:

1. Phiếu có số tiền 0, đã được nhận nhưng chưa kiểm tra.
2. Phiếu có số tiền 19.500.000,5 đồng.
3. Phiếu 20.000.000 đồng thiếu chứng từ.
4. Phiếu 19.999.999 đồng đủ chứng từ đã phân công nhưng chưa bắt đầu sau mốc nhắc minh họa.
5. Phiếu đúng 20.000.000 đồng đủ chứng từ bị phân công trưởng bộ phận.
6. Đã gửi yêu cầu tạo công việc duyệt nhưng chưa biết công việc đã được tạo hay chưa.

Giải thích vì sao không tự chuyển trường hợp 4 sang giám đốc hoặc trường hợp 3 vào hàng đợi giám đốc.

### Bài 2. Đo sau khi sửa phân công

Dữ liệu sau độc lập với ca hoàn tiền, thuộc cùng ngày và tính theo giờ lịch. Chốt lúc **10:00**.

| Phiếu | Số tiền, đồng | Chứng từ tại lần phân công đầu | Cấp đầu | Phân công đầu | Bắt đầu xem xét |
|---|---:|---|---|---|---|
| H01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:35 |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:20 | Chưa bắt đầu |
| H04 | 20.000.000 | Thiếu | Giám đốc | 09:30 | Chưa bắt đầu |

H02 được sửa sang giám đốc lúc 09:15; chưa có ai thực tế xem xét trước 09:35.

Yêu cầu:

1. Tính tỷ lệ sai cấp trên phiếu đủ điều kiện đã phân công.
2. Tính chờ kết thúc của các phiếu đủ điều kiện có đủ hai mốc và trung bình.
3. Báo riêng H03 và H04.
4. Theo cơ chế nhắc giả định 30 phút, H03 cần hành động gì, có được tự đổi cấp không?
5. Nêu dữ liệu phải giữ khi khôi phục H02 và H04.

### Bài 3. Khôi phục ca hoàn tiền

Dùng dữ liệu ở mục 9.

Yêu cầu:

1. Phân biệt số yêu cầu nghiệp vụ và số lần truyền R2.
2. Nêu trạng thái phù hợp ngay sau timeout và việc tiếp theo.
3. Nêu cách liên kết bản R2 gửi lại.
4. Tính tổng đã hoàn và phần còn lại sau đối soát.
5. Nếu phản hồi thành công đến muộn sau 10:05, nêu cách xử lý mà không tạo thêm khoản hoàn.
6. Liệt kê bằng chứng cần trước khi đóng ngoại lệ.

### Bài 4. Kiểm tra đề xuất chưa phù hợp

Đánh giá các đề xuất:

- A: Đợi quá 30 phút thì tự chấp thuận phiếu để tránh tồn đọng.
- B: Phiếu thiếu chứng từ nhưng đúng ngưỡng thì tạo trước cấp giám đốc.
- C: Sau timeout, luôn tạo mã hoàn tiền mới và gửi lại.
- D: Sửa cấp nhưng giữ lần phân công đầu và lịch sử.
- E: Chỉ đóng vụ việc chưa rõ khi có kết quả đối soát đủ căn cứ.
- F: Không có dấu bắt đầu thì dùng thời điểm hoàn tất để tính chờ.

## 12. Tự đối chiếu

### Đối chiếu Bài 1

Trường hợp 1 phải kiểm tra số tiền trước, kết luận 0 không hợp lệ rồi trả sửa theo giả định. Trường hợp 2 cũng không hợp lệ vì có phần thập phân; không làm tròn.

Trường hợp 3 đi bổ sung chứng từ, chưa chọn cấp. Sau bổ sung, kiểm tra dữ liệu hiện tại rồi mới xác định giám đốc nếu đủ điều kiện.

Trường hợp 4 giữ trưởng bộ phận là cấp theo quy tắc. Mốc 30 phút chỉ kích hoạt điều phối minh họa, không trao quyền cho giám đốc hoặc tự tạo quyết định. Đóng việc điều phối phải có hành động/nơi nhận được xác minh; phiếu chỉ hoàn tất khi có quyết định phù hợp.

Trường hợp 5 cần xác minh và sửa sang giám đốc, giữ sai lệch lần đầu. Nếu quyết định đã xảy ra ở sai cấp, cần cách xử lý nghiệp vụ được xác nhận; không đổi nhãn để coi như đúng.

Trường hợp 6 là kết quả chưa rõ. Tra cứu bằng mã phiếu/yêu cầu và kiểm tra công việc hiện có trước khi tạo lại. Nếu có cơ chế xử lý lặp, dùng đúng hành vi đã xác nhận; không giả định mọi lần thử lại đều không tạo trùng.

### Đối chiếu Bài 2

Quy ước đo:

```text
Chờ duyệt = Thực tế bắt đầu xem xét − Phân công lần đầu

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

H01, H02 và H03 đủ điều kiện đã phân công. H02 sai cấp lần đầu:

```text
Tỷ lệ sai cấp = 1 / 3 × 100% ≈ 33,33%
```

H04 thiếu chứng từ nhưng đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào tử số hoặc mẫu số trên. Không coi H04 hợp lệ vì tên cấp tương ứng ngưỡng sau khi đủ hồ sơ.

Chờ đã kết thúc:

- H01: 09:10 − 09:00 = 10 phút.
- H02: 09:35 − 09:05 = 30 phút.
- Trung bình trên hai phiếu: 20 phút.

Nếu chỉ tính H02 từ sau sửa 09:15 thì còn 20 phút, bỏ 10 phút trước sửa. Giữ cả hai đoạn nếu cần phân tích, nhưng tổng chờ theo quy ước vẫn là 30 phút.

H03 chưa bắt đầu, tuổi hàng đợi 40 phút tại 10:00. Không gán bằng 0 và không trộn thành khoảng chờ kết thúc. Theo đề xuất nhắc 30 phút, cần thông báo đầu mối điều phối, kiểm tra nơi nhận và hành động tiếp theo; không tự đổi thẩm quyền.

H04 cần quay về đúng đường bổ sung theo cơ chế khôi phục được xác nhận, đồng thời giữ việc đã phân công sớm như một sai lệch lịch sử. Không xóa sự kiện để báo cáo không còn lỗi. H02 giữ cấp đầu, thời điểm đầu, lần sửa, cấp mới và mốc bắt đầu thực tế.

Mẫu số 0 thì tỷ lệ chưa xác định. Phiếu đã bắt đầu nhưng thiếu mốc phải báo thiếu dữ liệu. Thời gian chuẩn bị/bổ sung ngoài hàng đợi được đo riêng; mốc hoàn tất không thay cho bắt đầu.

### Đối chiếu Bài 3

Có hai yêu cầu nghiệp vụ R1 và R2; R2 có hai lần truyền trong tình huống. Sau timeout, R2 chưa rõ kết quả, không mặc nhiên thất bại. Cần tra cứu/đối soát theo định danh liên kết.

Bản gửi lại dùng cùng yêu cầu R2 với dữ liệu phù hợp, được liên kết vào lịch sử của R2. Không tạo R3 hoặc đếm thêm 200.000 đồng.

Sau bằng chứng thành công một lần cho mỗi yêu cầu:

```text
Đã hoàn = 300.000 + 200.000 = 500.000 đồng
Còn lại = 900.000 − 500.000 = 400.000 đồng
```

Phản hồi muộn được đối chiếu với R2 và tham chiếu kết quả đã có. Nếu nhất quán, bổ sung dấu vết nhận phản hồi, không tạo tác động hoàn tiền mới. Nếu mâu thuẫn, mở hoặc giữ vụ việc làm rõ theo thiết kế.

Bằng chứng đóng gồm định danh đúng yêu cầu, kết quả từ nguồn phù hợp, tham chiếu giao dịch, lịch sử các lần truyền và bản ghi cục bộ nhất quán. Cần bảo đảm đường xử lý còn lại không tiếp tục tạo thêm tác động R2 theo cơ chế được thiết kế.

### Đối chiếu Bài 4

A không có căn cứ và thay đổi quyền quyết định. Mốc nhắc không phải quy tắc tự chấp thuận.

B vi phạm thứ tự bổ sung trước chọn cấp.

C có nguy cơ tạo một yêu cầu nghiệp vụ mới trong khi yêu cầu cũ đã thực hiện hoặc đang xử lý. Cần liên kết, tra cứu và thử lại theo cơ chế đã xác nhận.

D phù hợp với truy vết và cách đo sai cấp lần đầu.

E phù hợp với đóng ngoại lệ dựa trên bằng chứng, với điều kiện nguồn và liên kết kết quả đủ rõ.

F cộng cả thời gian xử lý vào chờ và che thiếu dữ liệu. Cần mốc bắt đầu thực tế hoặc báo chưa tính được.

## 13. Kiểm chứng thiết kế bằng các đường đi khó

Bộ kiểm tra nên bao gồm:

| Trường hợp | Kết quả cần thấy |
|---|---|
| Số tiền 0, âm hoặc thập phân | Không đến chọn cấp |
| Đúng 20 triệu, thiếu chứng từ | Bổ sung trước, chưa tạo cấp |
| Đúng 20 triệu, đủ chứng từ | Giám đốc |
| Phiếu dưới 20 triệu đang chờ lâu | Điều phối theo quy tắc nhắc, không tự đổi thẩm quyền |
| Sai cấp rồi sửa | Lịch sử và sai lệch lần đầu vẫn truy được |
| Timeout rồi có xác nhận thành công | Khôi phục theo kết quả thực tế, không tạo tác động lặp |
| Cùng yêu cầu được gửi lại | Cùng đơn vị nghiệp vụ, giữ các lần truyền |
| Phản hồi muộn sau đối soát | Liên kết với kết quả đã có, xử lý mâu thuẫn nếu xuất hiện |
| Có tác động ngoài nhưng ghi nhận cục bộ bị gián đoạn | Tra cứu và tái lập bản ghi có căn cứ, không chỉ khôi phục trạng thái cũ |

Mô hình cần làm rõ cả điểm dừng an toàn khi chưa biết kết quả và đường tiếp tục khi đã có bằng chứng. Nếu một ngoại lệ không có đầu mối, hành động hoặc điều kiện đóng, thiết kế vẫn còn khoảng trống vận hành.

Khi đưa vào hồ sơ BA, lưu ma trận ngoại lệ, quy tắc chuyển cấp, quyền hạn, dữ liệu truy vết và tiêu chí kiểm tra cùng với luồng thuận lợi. Nhờ đó, khôi phục trở thành một phần có thể thực hiện và nghiệm thu của To-Be.
