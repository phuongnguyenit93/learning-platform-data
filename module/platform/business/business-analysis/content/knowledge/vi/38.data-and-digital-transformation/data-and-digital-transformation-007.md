# Phân tích yêu cầu giải thích, giám sát và can thiệp của con người

## 1. Kết quả cần đạt

Trong một sáng kiến số hóa, “hệ thống tự xử lý” chưa phải là một yêu cầu đầy đủ. Người dùng còn cần hiểu vì sao có kết quả đó, đơn vị vận hành cần phát hiện sai lệch và người có thẩm quyền cần có cách xử lý khi tự động hóa không còn đáng tin cậy.

Sau bài này, bạn có thể:

- Xác định ai cần lời giải thích, vào thời điểm nào và để làm quyết định gì.
- Chuyển yêu cầu “minh bạch” thành nội dung, dữ liệu và tiêu chí nghiệm thu kiểm tra được.
- Thiết kế chỉ số, ngưỡng cảnh báo và trách nhiệm phản hồi cho một quy trình số.
- Phân biệt quyền xem, sửa dữ liệu, chuyển xử lý, duyệt và dừng tự động hóa.
- Viết kịch bản kiểm thử cho cả quyết định đúng, quyết định sai và cơ chế cứu hộ khi có lỗi.

Đây là công việc của BA ở giao điểm giữa yêu cầu nghiệp vụ, dữ liệu, vận hành và quản trị thay đổi. BA không cần tự xây mô hình học máy để làm được việc này, nhưng phải làm rõ hệ thống đang quyết định điều gì và ai chịu trách nhiệm cho hậu quả của quyết định đó.

## 2. Ba lớp yêu cầu không thể thay thế cho nhau

| Lớp | Câu hỏi phải trả lời | Sản phẩm BA có thể đặc tả |
|---|---|---|
| Giải thích | Vì sao hồ sơ này có kết quả này? Dựa trên dữ liệu nào? | Mẫu giải thích, mã lý do, thông tin phiên bản và quyền xem |
| Giám sát | Hệ thống đang hoạt động đúng và tạo giá trị không? | Định nghĩa chỉ số, dữ liệu sự kiện, bảng theo dõi và cảnh báo |
| Can thiệp của con người | Ai được làm gì khi cần thay đổi hoặc dừng xử lý? | Ma trận quyền, hàng đợi ngoại lệ, luồng xử lý và dấu vết kiểm toán |

Ba lớp liên kết với nhau nhưng không đồng nghĩa:

- Một hồ sơ có lời giải thích rõ vẫn có thể áp dụng quy tắc sai phiên bản.
- Một bảng theo dõi đẹp không giúp xử lý nếu không có người nhận cảnh báo.
- Có nút “duyệt thủ công” không bảo đảm an toàn nếu người duyệt thiếu dữ liệu hoặc không có quyền từ chối.
- Có nhật ký kỹ thuật không có nghĩa người đề nghị hiểu được kết quả.

Một cách đặc tả xuyên suốt là:

> Khi xảy ra **tình huống nào**, hệ thống phải cung cấp **bằng chứng gì**, phát hiện **sai lệch nào**, giao cho **ai**, cho phép **hành động gì**, trong **bao lâu**, và xác nhận **kết quả xử lý thế nào**?

## 3. Bắt đầu từ quyết định và mức độ ảnh hưởng

### 3.1. Xác định đúng đối tượng được giải thích

Không hỏi chung “có cần giải thích AI không?”. Trước tiên, hãy lập danh sách các quyết định thực tế:

| Quyết định hoặc đầu ra | Người bị ảnh hưởng | Ví dụ hậu quả nếu sai |
|---|---|---|
| Trả lại phiếu vì dữ liệu không hợp lệ | Người đề nghị | Chậm xử lý, phải nhập lại |
| Trả lại để bổ sung chứng từ | Người đề nghị, bộ phận hỗ trợ | Bổ sung sai tài liệu, gửi lại nhiều lần |
| Chọn cấp duyệt | Người đề nghị, người duyệt | Chờ lâu hoặc duyệt sai thẩm quyền |
| Đề xuất mức ưu tiên xử lý | Nhân viên vận hành | Bỏ sót hồ sơ quan trọng |
| Tạo bản tóm tắt hồ sơ | Người xem bản tóm tắt | Hiểu sai thông tin nếu bản tóm tắt thiếu hoặc bịa chi tiết |

Phân biệt **đề xuất**, **quyết định** và **thực thi**. Ví dụ, gợi ý cấp duyệt không phải là phê duyệt chi tiền. Nếu hệ thống tự đưa hồ sơ vào hàng đợi, đó đã là một hành động vận hành và cần kiểm soát riêng.

### 3.2. Đặt mức kiểm soát theo hậu quả

Không có một mức giải thích và giám sát phù hợp với mọi quyết định. BA cần cùng chủ quy trình xem xét:

- Sai có làm mất tiền, mất quyền lợi, lộ thông tin hay gây gián đoạn không?
- Kết quả có dễ sửa lại không? Hành động tiếp theo có thể đảo ngược không?
- Người dùng có cơ hội kiểm tra trước khi hành động được thực hiện không?
- Dữ liệu đầu vào có thiếu, thay đổi thường xuyên hoặc khó xác minh không?
- Có đủ nhân lực để xử lý ngoại lệ và khiếu nại không?

Với tác động cao, có thể cần kiểm tra trước khi thực thi, tách quyền và giữ bằng chứng chi tiết hơn. Với tác động thấp, giải thích ngắn cùng khả năng sửa dữ liệu có thể đủ. Quyết định mức kiểm soát phải do người có thẩm quyền nghiệp vụ chấp thuận, không để nhóm phát triển tự suy đoán.

## 4. Đặc tả yêu cầu giải thích

### 4.1. Giải thích cho ai, để làm gì?

Cùng một quyết định cần những mức thông tin khác nhau.

| Đối tượng | Nhu cầu chính | Thông tin phù hợp |
|---|---|---|
| Người đề nghị | Hiểu kết quả và biết bước tiếp theo | Kết quả, lý do dễ hiểu, dữ liệu cần sửa hoặc bổ sung |
| Người duyệt | Kiểm tra tính hợp lệ trước khi quyết định | Dữ liệu liên quan, chứng từ, quy tắc áp dụng, cảnh báo ngoại lệ |
| Nhóm vận hành | Chẩn đoán lỗi, khôi phục xử lý | Mã hồ sơ, mã lần gửi, sự kiện, phiên bản, thời điểm, tình trạng chuyển xử lý |
| Người kiểm soát | Tái dựng điều đã xảy ra | Ảnh chụp dữ liệu tại thời điểm quyết định, quyền và hành động đã sử dụng, lịch sử thay đổi |

Không gửi toàn bộ nhật ký cho mọi người. Yêu cầu giải thích phải đi kèm yêu cầu phân quyền, thời hạn lưu giữ và che dữ liệu không cần thiết.

### 4.2. Một lời giải thích hữu ích có cấu trúc

Đối với một quyết định dựa trên quy tắc, tối thiểu nên làm rõ:

1. **Kết quả:** hồ sơ đã được trả lại, chuyển cấp nào hay đang chờ kiểm tra.
2. **Lý do:** điều kiện nào thực sự tạo ra kết quả.
3. **Dữ liệu liên quan:** giá trị đã dùng, không chỉ giá trị hiện đang hiển thị sau khi sửa.
4. **Quy tắc và phiên bản:** chính sách nào được áp dụng tại thời điểm đó.
5. **Bước tiếp theo:** ai cần làm gì, người dùng có thể yêu cầu xem xét ở đâu.
6. **Phạm vi kết luận:** kết quả này có và không có ý nghĩa gì.

Ví dụ:

> Phiếu CT-204, lần gửi 1, được chuyển tới giám đốc vì số tiền hợp lệ là 20.000.000 đồng và hồ sơ đã đủ chứng từ. Quy tắc AP-1.0 áp dụng cấp giám đốc từ 20.000.000 đồng. Đây là kết quả chọn cấp duyệt, chưa phải kết quả phê duyệt hoặc thanh toán.

Với phiếu thiếu chứng từ, không nên viết:

> Phiếu 22.000.000 đồng cần giám đốc duyệt.

Câu đó bỏ qua bước kiểm tra chứng từ và khiến người dùng tưởng hồ sơ đã vào hàng đợi. Lời giải thích đúng phải là:

> Phiếu được trả lại để bổ sung chứng từ. Hệ thống chưa chọn cấp duyệt. Sau khi hồ sơ được bổ sung và gửi lại, hệ thống sẽ kiểm tra lại.

### 4.3. Giải thích phải khớp với cách ra quyết định

**Hệ thống dựa trên quy tắc:** có thể chỉ ra điều kiện, giá trị đầu vào, nhánh quyết định và phiên bản quy tắc. Đây thường là nền tảng tốt để tái hiện kết quả.

**Mô hình dự đoán:** cần làm rõ đầu ra là điểm số, xác suất ước lượng hay nhãn; cách chuyển đầu ra thành hành động; giới hạn sử dụng và dữ liệu liên quan. Danh sách yếu tố ảnh hưởng không tự chứng minh quan hệ nhân quả. Không diễn giải “yếu tố đóng góp lớn” thành “chắc chắn đây là nguyên nhân thực tế”.

**Hệ thống tạo sinh:** lời giải thích nghe hợp lý không bảo đảm phản ánh đúng cơ chế hoặc đúng hồ sơ. Nếu dùng hệ thống tạo sinh để diễn đạt lý do, nội dung phải dựa vào dữ kiện và mã lý do đã được kiểm chứng. Không cho phép tự bịa lý do sau khi đã có kết quả.

BA nên đặc tả bằng chứng nghiệp vụ có thể kiểm tra, không yêu cầu công bố dòng suy nghĩ nội bộ. Khi không có bằng chứng đáng tin cậy, kết quả nên được gắn trạng thái chưa thể giải thích hoặc cần kiểm tra, thay vì tạo một câu chuyện thuyết phục.

### 4.4. Hồ sơ của một yêu cầu giải thích

Một yêu cầu có thể được ghi như sau:

| Thuộc tính | Ví dụ EXPL-01 |
|---|---|
| Sự kiện kích hoạt | Kết thúc đánh giá một lần gửi phiếu |
| Đối tượng xem | Người tạo phiếu và người duyệt có quyền |
| Nội dung | Kết quả, mã lý do, dữ liệu liên quan, phiên bản, bước tiếp theo |
| Thời điểm có sẵn | Cùng lúc hiển thị kết quả đánh giá |
| Nguồn | Bản ghi quyết định đã lưu, không tính lại bằng cấu hình hiện hành |
| Ngoại lệ | Thiếu bằng chứng thì báo cần kiểm tra; không tự sinh lý do |
| Hạn chế truy cập | Không hiện tài liệu hoặc dữ liệu ngoài quyền của người xem |
| Cách nghiệm thu | Đối chiếu lời giải thích với đầu vào và quy tắc của từng ca kiểm thử |

Điểm quan trọng là “không tính lại bằng cấu hình hiện hành”. Nếu chính sách đổi sau đó, một phép tính mới không thay thế được bằng chứng của quyết định cũ.

## 5. Đặc tả giám sát từ câu hỏi nghiệp vụ

### 5.1. Theo dõi cả đúng quy tắc lẫn hiệu quả thực tế

Đối với một quy trình duyệt, nên tách ít nhất bốn nhóm:

| Nhóm | Câu hỏi | Ví dụ chỉ số |
|---|---|---|
| Chất lượng đầu vào | Hồ sơ có đủ điều kiện xử lý không? | Tỷ lệ số tiền không hợp lệ; tỷ lệ thiếu chứng từ |
| Tính đúng của quyết định | Hệ thống có chọn đúng cấp không? | Tỷ lệ sai cấp; số lần chuyển phiếu chưa đủ điều kiện vào hàng đợi |
| Dòng chảy công việc | Hồ sơ bị chờ ở đâu? | Thời gian chờ; số hồ sơ chưa bắt đầu; tuổi hồ sơ chờ lâu nhất |
| Khả năng vận hành kiểm soát | Cảnh báo có được xử lý không? | Thời gian xác nhận cảnh báo; ngoại lệ quá hạn; số can thiệp chưa đóng |

Đừng chỉ đo tốc độ. Quy trình nhanh hơn nhưng chuyển sai cấp nhiều hơn có thể làm tăng chi phí xử lý lại và rủi ro.

### 5.2. Mỗi chỉ số cần một “hợp đồng đo”

Tên chỉ số chưa đủ. BA cần đặc tả:

- Đơn vị đếm: phiếu, lần gửi, quyết định hay sự kiện.
- Quần thể: những trường hợp nào được tính.
- Tử số, mẫu số hoặc mốc bắt đầu và kết thúc.
- Cửa sổ thời gian, múi giờ, thời điểm chốt dữ liệu.
- Cách xử lý gửi lại, bản ghi trùng, dữ liệu thiếu và hồ sơ chưa kết thúc.
- Nguồn dữ liệu, chủ sở hữu và người chịu trách nhiệm phản hồi.
- Ngưỡng, hành động khi vượt ngưỡng và điều kiện đóng cảnh báo.

Ví dụ: phiếu bị trả lại rồi gửi lại là hai lần đánh giá đầu vào, nhưng không nhất thiết là hai phiếu độc lập. Nếu không thống nhất đơn vị đếm, cùng một tình huống có thể tạo ra những tỷ lệ khác nhau.

### 5.3. Đo thời gian chờ không được giấu hồ sơ đang chờ

Trong tình huống của bài, quy ước:

```text
Thời gian chờ của một lần gửi đủ điều kiện
= thời điểm người đúng cấp bắt đầu xem xét
  - thời điểm lần gửi đó đủ điều kiện vào luồng duyệt
```

Nếu chuyển sai cấp rồi sửa lại, thời gian sửa sai vẫn nằm trong khoảng chờ. Điều này phản ánh trải nghiệm thực tế thay vì làm chỉ số đẹp hơn bằng cách đặt lại đồng hồ.

Với lần gửi chưa có người đúng cấp bắt đầu:

- Không coi thời gian chờ là 0.
- Không gọi đó là thời gian chờ đã hoàn tất.
- Báo số lượng đang chờ và tuổi chờ hiện tại.
- Khi công bố trung bình của ca đã bắt đầu, ghi rõ số ca được tính và số ca đang chờ.

Nếu nghiệp vụ chỉ tính giờ làm việc, cần có lịch làm việc và quy tắc ngày nghỉ rõ ràng. Bài thực hành bên dưới dùng phút trôi qua liên tục để có thể tự tính.

### 5.4. Đo tỷ lệ sai cấp

Quy ước cho bài này:

```text
Tỷ lệ sai cấp
= số lần gửi đủ điều kiện từng được chuyển tới ít nhất một cấp sai
  / tổng số lần gửi đủ điều kiện trong cùng tập đo
  × 100%
```

Một lần gửi bị chuyển sai hai lần vẫn chỉ đóng góp một đơn vị vào tử số. Có thể đo thêm số lượt chuyển sai để phân tích vận hành, nhưng đó là chỉ số khác.

Phiếu không hợp lệ hoặc thiếu chứng từ không có cấp duyệt hợp lệ ở bước này. Nếu chúng bị chuyển vào hàng đợi, phải ghi nhận lỗi vi phạm điều kiện đầu vào riêng; không âm thầm đưa chúng vào mẫu số “đủ điều kiện” để pha loãng tỷ lệ sai cấp.

### 5.5. Cảnh báo phải có người và hành động

Ví dụ quy tắc cảnh báo giả lập:

| Dấu hiệu | Điều kiện | Người nhận | Phản ứng cần có |
|---|---|---|---|
| Chuyển sai cấp | Một lần chuyển không khớp cấp bắt buộc | Điều phối vận hành | Kiểm tra và chuyển lại đúng cấp, giữ lịch sử |
| Chuyển phiếu chưa đủ điều kiện | Bất kỳ phiếu nào chưa qua đủ kiểm tra vẫn vào hàng đợi | Chủ quy trình và vận hành | Chặn hành động tiếp theo, kiểm tra phạm vi ảnh hưởng |
| Chờ lâu | Đủ điều kiện nhưng chưa có người đúng cấp bắt đầu sau 45 phút | Điều phối vận hành | Xác định tồn đọng, điều phối người có thẩm quyền |
| Thiếu dữ liệu giám sát | Thiếu sự kiện bắt buộc của một quyết định | Nhóm vận hành hệ thống | Xác minh nguồn; gắn kết quả đo là chưa đầy đủ |

Đây là ngưỡng minh họa để luyện đặc tả, không phải chuẩn áp dụng cho mọi tổ chức.

Cần làm rõ cả vòng đời cảnh báo: mở, giao người xử lý, xác nhận, điều tra, khắc phục và đóng. Tránh tạo một cảnh báo mới mỗi phút cho cùng một hồ sơ đang chờ. Nên cập nhật cảnh báo đang mở theo khóa hồ sơ và lần gửi; nâng cấp xử lý khi quá hạn theo quy định đã thống nhất.

## 6. Đặc tả can thiệp của con người

### 6.1. “Có người giám sát” phải thành quyền và nghĩa vụ cụ thể

| Hành động | Ai thực hiện trong tình huống | Giới hạn |
|---|---|---|
| Sửa số tiền, bổ sung chứng từ | Người đề nghị theo quyền của quy trình | Tạo lần gửi mới, kiểm tra lại từ đầu |
| Xác minh dữ liệu chưa rõ | Người kiểm tra hồ sơ được chỉ định | Không tự suy diễn dữ liệu thiếu thành hợp lệ |
| Chuyển lại đúng hàng đợi | Điều phối có quyền chuyển xử lý | Không thay đổi cấp bắt buộc hoặc tự duyệt |
| Phê duyệt hoặc từ chối | Người có thẩm quyền của cấp tương ứng | Chỉ thao tác trên hồ sơ đủ điều kiện và đúng quyền |
| Tạm dừng tự động chuyển hồ sơ | Người phụ trách vận hành được ủy quyền | Không đồng nghĩa hủy phiếu hoặc phê duyệt hàng loạt |
| Thay đổi quy tắc cấp duyệt | Chủ quy trình phê chuẩn, nhóm được phân quyền triển khai | Có phiên bản, ngày hiệu lực và kiểm thử trước áp dụng |

Không dùng một quyền “admin” mơ hồ cho tất cả hành động. Quyền kỹ thuật truy cập hệ thống không mặc nhiên là thẩm quyền nghiệp vụ duyệt phiếu.

### 6.2. Can thiệp không có nghĩa được bỏ qua kiểm soát

Trong bài này:

- Không duyệt phiếu có số tiền không hợp lệ.
- Không chọn cấp duyệt khi chưa đủ chứng từ.
- Không chuyển phiếu từ 20 triệu đồng trở lên xuống trưởng bộ phận chỉ vì giám đốc bận.
- Không xóa lần chuyển sai để làm báo cáo hết lỗi.
- Không cho phép sửa dữ liệu rồi giữ nguyên quyết định cũ như thể chưa có gì thay đổi.

Nếu thực tế cần cơ chế ủy quyền hoặc ngoại lệ, BA phải khai thác và đặc tả thành quy tắc riêng được phê chuẩn. Không tự thêm ngoại lệ vào bài toán.

### 6.3. Một luồng xử lý ngoại lệ tối thiểu

```text
Phát hiện vấn đề
  → Gắn hồ sơ/cảnh báo với người chịu trách nhiệm
  → Chặn hoặc tạm giữ hành động có thể gây hậu quả
  → Người có quyền xem dữ kiện và xác minh
  → Chọn hành động trong phạm vi được phép
  → Lưu người thực hiện, lý do, bằng chứng và kết quả
  → Kiểm tra hồ sơ trở lại trạng thái hợp lệ
  → Đóng cảnh báo hoặc chuyển lên cấp xử lý tiếp theo
```

Cần đặc tả tình huống người xử lý không phản hồi, từ chối nhận việc hoặc không còn quyền. “Gửi email cho người phụ trách” không phải một cơ chế cứu hộ hoàn chỉnh nếu không có hạn xử lý và tuyến thay thế.

### 6.4. Dừng và khởi động lại cũng là yêu cầu nghiệp vụ

Một nút dừng tự động hóa cần trả lời:

- Dừng quyết định mới, dừng chuyển hàng đợi hay dừng cả hành động tiếp theo?
- Hồ sơ đang xử lý giữ nguyên, đưa về chờ kiểm tra hay chuyển thủ công?
- Ai được kích hoạt, ai được cho chạy lại?
- Khi chạy lại có kiểm tra dữ liệu và phiên bản quy tắc không?
- Làm sao tránh xử lý lại một hành động đã thành công?
- Ai kiểm tra các hồ sơ trong khoảng bị ảnh hưởng?

Trong ví dụ này, tạm dừng có thể chặn các lượt tự động chuyển mới, giữ hồ sơ ở trạng thái “chờ kiểm tra” và bảo toàn các hàng đợi hiện có. Không diễn giải việc dừng là tự động chấp thuận, xóa hồ sơ hay thực hiện thanh toán.

## 7. Dữ liệu bằng chứng và ranh giới trách nhiệm hệ thống

BA nên thống nhất một bộ sự kiện đủ để nối giải thích, giám sát và can thiệp. Ví dụ:

| Trường | Ý nghĩa |
|---|---|
| request_id | Mã phiếu |
| submission_id | Mã lần gửi để phân biệt gửi lại |
| event_id | Mã sự kiện duy nhất, tránh đếm trùng khi nhận lại |
| event_type | Kiểm tra đầu vào, đủ điều kiện, chuyển cấp, bắt đầu xem xét, can thiệp |
| occurred_at | Thời điểm sự kiện nghiệp vụ xảy ra |
| recorded_at | Thời điểm hệ thống ghi nhận sự kiện |
| input_snapshot_ref | Tham chiếu dữ liệu tại thời điểm quyết định, trong phạm vi được phép lưu |
| rule_version | Phiên bản quy tắc thực sự dùng |
| decision, reason_code | Kết quả và lý do có cấu trúc |
| required_level, actual_level | Cấp bắt buộc và cấp thực tế được chuyển |
| actor_id, actor_role | Người hoặc hệ thống thực hiện |
| intervention_reason, outcome | Lý do và kết quả can thiệp nếu có |

Không nhất thiết sao chép toàn bộ chứng từ vào nhật ký. Có thể lưu tham chiếu và thông tin phiên bản để giảm lộ dữ liệu, miễn vẫn bảo đảm khả năng tra cứu theo quyền và chính sách lưu giữ.

Các ranh giới cần làm rõ:

- Nơi tiếp nhận phiếu chịu trách nhiệm xác thực đầu vào nào?
- Thành phần đánh giá quy tắc trả quyết định hay tự chuyển hồ sơ?
- Hệ thống hàng đợi kiểm tra quyền cấp duyệt ở đâu?
- Sự kiện “đã chuyển” nghĩa là đã yêu cầu chuyển hay phía nhận đã tiếp nhận?
- Bộ phận nào sở hữu chỉ số khi dữ liệu nằm ở nhiều hệ thống?

Khi sự kiện gửi lại hoặc đến trễ, không được suy ra số lần nghiệp vụ chỉ bằng số bản tin nhận được. Cần nhận diện sự kiện bằng mã, gắn đúng lần gửi và phân biệt thời điểm xảy ra với thời điểm nhận. Đây là điều kiện để báo cáo không đếm đôi và không kết luận sai rằng “không có sự kiện” đồng nghĩa “nghiệp vụ chưa xảy ra”.

## 8. Tình huống thực hành: luồng duyệt phiếu chi

### 8.1. Dữ kiện và quy tắc

Doanh nghiệp giả lập đang số hóa việc tiếp nhận và chọn cấp duyệt phiếu chi. Phạm vi bài này kết thúc ở việc người đúng cấp bắt đầu xem xét; không bao gồm chi tiền.

Áp dụng quy tắc AP-1.0 theo đúng thứ tự:

1. Số tiền phải là **số nguyên dương**, đơn vị đồng. Số 0, số âm, số thập phân, giá trị thiếu hoặc không chuyển đổi hợp lệ đều không đạt. Không tự làm tròn để biến thành hợp lệ.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận.
   - Từ 20.000.000 đồng: giám đốc.

Trong dữ liệu thực hành, số tiền đã được biểu diễn bằng số nguyên, tình trạng chứng từ là “đủ” hoặc “thiếu”. Hệ thống thực tế phải đặc tả thêm cách nhập và chuẩn hóa nếu giao diện nhận chuỗi ký tự, cũng như cách xử lý khi tình trạng chứng từ chưa xác minh được.

Khung xử lý có thể diễn đạt như sau; đây là mã giả nghiệp vụ, không phải một mô hình DMN hoàn chỉnh:

```text
nếu số tiền không phải số nguyên dương:
    trả kết quả KHÔNG_HỢP_LỆ
    chưa chọn cấp duyệt
ngược lại nếu thiếu chứng từ:
    trả kết quả BỔ_SUNG_CHỨNG_TỪ
    chưa chọn cấp duyệt
ngược lại nếu số tiền < 20.000.000:
    cấp bắt buộc = TRƯỞNG_BỘ_PHẬN
ngược lại:
    cấp bắt buộc = GIÁM_ĐỐC
```

### 8.2. Dữ liệu để tự phân tích

Tất cả giờ trong bảng thuộc ngày giả lập **15/06/2026, múi giờ UTC+07:00**. Dùng phút trôi qua liên tục. Mỗi dòng là một lần gửi riêng, không có sự kiện trùng trong tập này.

| Phiếu/lần gửi | Số tiền (đồng) | Chứng từ | Đủ điều kiện lúc | Cấp được chuyển lần đầu | Người đúng cấp bắt đầu |
|---|---:|---|---|---|---|
| CT-201/1 | 12.000.000 | Đủ | 09:00 | Trưởng bộ phận | 09:10 |
| CT-202/1 | 20.000.000 | Đủ | 09:05 | Giám đốc | 09:35 |
| CT-203/1 | 25.000.000 | Đủ | 09:10 | Giám đốc | 09:30 |
| CT-204/1 | 18.000.000 | Đủ | 09:15 | Giám đốc | 10:15 |
| CT-205/1 | 0 | Đủ | Không có | Không chuyển | Không có |
| CT-206/1 | 22.000.000 | Thiếu | Không có | Không chuyển | Không có |

Thông tin bổ sung:

- CT-204/1 được điều phối chuyển lại tới trưởng bộ phận lúc 09:40. Trưởng bộ phận bắt đầu xem xét lúc 10:15. Việc chuyển lại không đặt lại mốc đủ điều kiện 09:15.
- CT-205/1 được báo số tiền không hợp lệ.
- CT-206/1 được trả lại để bổ sung chứng từ.
- Tập đo được chốt lúc 10:30. Cả bốn lần gửi đủ điều kiện đều đã có người đúng cấp bắt đầu xem xét.
- Cảnh báo chờ lâu mở khi thời gian chờ đạt 45 phút và hồ sơ vẫn chưa được người đúng cấp bắt đầu xem xét. Cơ chế minh họa đánh giá mỗi phút, đúng mốc phút.

### 8.3. Nhiệm vụ

Hãy tự làm trước khi đọc phần đối chiếu:

1. Viết lời giải thích cho CT-202/1, CT-205/1 và CT-206/1. Nêu rõ trường hợp nào chưa có cấp duyệt.
2. Xác định cấp bắt buộc của từng lần gửi đủ điều kiện và lỗi của CT-204/1.
3. Tính thời gian chờ từng ca, thời gian chờ trung bình và tỷ lệ sai cấp.
4. Xác định hồ sơ phát sinh cảnh báo chờ lâu và thời điểm cảnh báo.
5. Viết ba yêu cầu: một yêu cầu giải thích, một yêu cầu giám sát và một yêu cầu can thiệp.
6. Đề xuất kiểm thử để bảo đảm người điều phối không thể dùng nút chuyển xử lý để thay đổi ngưỡng cấp duyệt.

## 9. Tự đối chiếu

### 9.1. Kết quả và giải thích

- **CT-202/1:** số tiền 20.000.000 đồng hợp lệ, chứng từ đủ, nên cấp bắt buộc là giám đốc theo AP-1.0. Giá trị bằng ngưỡng không thuộc trưởng bộ phận.
- **CT-205/1:** số tiền 0 không phải số nguyên dương. Phiếu không hợp lệ, cần sửa số tiền và gửi lại. Chưa đánh giá tới bước chọn cấp duyệt.
- **CT-206/1:** số tiền hợp lệ nhưng thiếu chứng từ, nên trả lại để bổ sung. Chưa chọn cấp duyệt, dù giá trị phiếu nằm từ 20 triệu đồng trở lên.
- **CT-204/1:** cấp bắt buộc là trưởng bộ phận nhưng lần đầu chuyển tới giám đốc. Chuyển lên cấp cao hơn vẫn là sai quy tắc được giao; không tự xem đó là ngoại lệ chấp nhận được.

### 9.2. Tính chỉ số

| Lần gửi đủ điều kiện | Cấp bắt buộc | Thời gian chờ | Từng chuyển sai cấp? |
|---|---|---:|---|
| CT-201/1 | Trưởng bộ phận | 10 phút | Không |
| CT-202/1 | Giám đốc | 30 phút | Không |
| CT-203/1 | Giám đốc | 20 phút | Không |
| CT-204/1 | Trưởng bộ phận | 60 phút | Có |

```text
Thời gian chờ trung bình = (10 + 30 + 20 + 60) / 4 = 30 phút
Tỷ lệ sai cấp = 1 / 4 × 100% = 25%
```

Mẫu số là bốn lần gửi đủ điều kiện, không phải sáu lần gửi nhận được. Hai lần gửi không đủ điều kiện vẫn phải được báo ở nhóm chất lượng đầu vào. Tại thời điểm chốt không có hồ sơ đủ điều kiện còn chờ bắt đầu; vì vậy không có ca đang chờ bị loại khỏi phép tính trung bình này.

CT-204/1 chạm 45 phút chờ lúc **10:00** nên phát sinh cảnh báo. Việc sửa hàng đợi lúc 09:40 không kết thúc thời gian chờ. Khi trưởng bộ phận bắt đầu lúc 10:15, điều kiện “chưa bắt đầu” kết thúc; cảnh báo chuyển sang bước xác nhận kết quả theo quy trình vận hành.

Bốn ca là dữ liệu minh họa nhỏ. Tỷ lệ 25% mô tả đúng tập dữ liệu này, chưa đủ để suy rộng thành chất lượng dài hạn của hệ thống hoặc kết luận chắc chắn về nguyên nhân lỗi.

## 10. Ví dụ yêu cầu và tiêu chí nghiệm thu

Các yêu cầu dưới đây dùng chính tình huống thực hành.

### EXPL-02: Giải thích kết quả trả lại để bổ sung

**Yêu cầu:** Sau khi xác định số tiền hợp lệ nhưng thiếu chứng từ, hệ thống hiển thị trạng thái “Bổ sung chứng từ”, mã lý do, thông tin cần bổ sung và hướng dẫn gửi lại. Trường cấp duyệt chưa được gán. Nội dung giải thích phải lấy từ quyết định đã lưu.

**Tiêu chí nghiệm thu:**

- Với CT-206/1, không tạo tác vụ duyệt cho giám đốc hoặc trưởng bộ phận.
- Thông báo nêu thiếu chứng từ, không nói hồ sơ đang chờ giám đốc duyệt.
- Người xem không có quyền không truy cập được chứng từ qua đường dẫn trong thông báo.
- Sau khi gửi lại, lần đánh giá mới được phân biệt với CT-206/1 và kiểm tra lại từ bước số tiền.

### MON-01: Đo chờ và sai cấp

**Yêu cầu:** Báo cáo theo lần gửi đủ điều kiện, dùng mốc đủ điều kiện đến lúc người đúng cấp bắt đầu. Một lần gửi từng chuyển sai cấp chỉ được đếm một lần trong tử số tỷ lệ sai cấp.

**Tiêu chí nghiệm thu:**

- Với tập dữ liệu trên, kết quả là 30 phút và 25%, mẫu số bằng 4.
- CT-204/1 có thời gian chờ 60 phút, không phải 35 phút tính từ 09:40.
- Khi nhận lại cùng một sự kiện có cùng event_id, chỉ số không tăng đôi.
- Nếu thiếu sự kiện bắt đầu, hồ sơ được báo là chưa xác định đã bắt đầu hoặc đang chờ xác minh; không tự gán thời gian bằng 0.
- Báo cáo cho biết thời điểm chốt và tình trạng dữ liệu chưa đầy đủ nếu có.

### HUM-01: Chuyển lại hồ sơ bị chuyển sai cấp

**Yêu cầu:** Điều phối được phân quyền có thể chuyển hồ sơ về cấp bắt buộc sau khi kiểm tra. Hệ thống giữ nguyên quyết định ban đầu, lưu hành động sửa, người thực hiện, lý do và kết quả tiếp nhận của hàng đợi đích.

**Tiêu chí nghiệm thu:**

- Với CT-204/1, điều phối chuyển lại tới trưởng bộ phận và không được tự phê duyệt phiếu.
- Với phiếu 20.000.000 đồng đủ chứng từ, thao tác chuyển xuống trưởng bộ phận bị từ chối vì trái cấp bắt buộc.
- Người không có quyền chuyển xử lý bị từ chối; không chỉ ẩn nút ở giao diện.
- Lỗi chuyển hàng đợi không được hiển thị là thành công; hồ sơ vẫn có người chịu trách nhiệm xử lý ngoại lệ.
- Nhật ký và chỉ số vẫn ghi nhận lần chuyển sai ban đầu sau khi đã sửa.

### Bộ kiểm thử bổ sung nên có

| Ca | Kết quả mong đợi |
|---|---|
| Số tiền âm hoặc có phần thập phân, chứng từ đủ | Không hợp lệ, chưa chọn cấp |
| Số tiền không hợp lệ và đồng thời thiếu chứng từ | Xử lý lỗi số tiền trước; không đi tới chọn cấp |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Giám đốc |
| 20.000.000 đồng, thiếu chứng từ | Trả lại bổ sung, chưa chọn cấp |
| Sửa số tiền sau khi đã có quyết định | Tạo dấu vết thay đổi, đánh giá lại theo lần gửi mới |
| Thay đổi cấu hình sau quyết định cũ | Giải thích cũ vẫn dùng phiên bản và dữ liệu lúc quyết định |
| Dừng tự động chuyển rồi khởi động lại | Không mất hồ sơ, không tạo tác vụ duyệt trùng, không bỏ qua kiểm tra đầu vào |

## 11. Đưa yêu cầu vào hồ sơ BA và nghiệm thu vận hành

Một bộ yêu cầu hoàn chỉnh cần liên kết được:

```text
Mục tiêu nghiệp vụ
  → Quyết định/quy tắc
  → Dữ liệu đầu vào và bằng chứng
  → Giải thích cho từng đối tượng
  → Chỉ số và cảnh báo
  → Quyền và luồng can thiệp
  → Kịch bản kiểm thử
  → Chủ sở hữu sau triển khai
```

Ngoài kiểm thử tính năng, cần có nghiệm thu vận hành: người nhận cảnh báo thử xử lý một hồ sơ sai cấp, người duyệt kiểm tra lời giải thích, người kiểm soát tái dựng một quyết định cũ và nhóm vận hành thử dừng rồi tiếp tục an toàn.

Sau thay đổi, so sánh thời gian chờ và tỷ lệ sai cấp với đường cơ sở được đo cùng định nghĩa. Ghi nhận thêm số hồ sơ, cơ cấu giá trị, tỷ lệ thiếu chứng từ và thay đổi nhân sự để tránh gán mọi cải thiện cho phần mềm. Nếu thời gian chờ giảm nhưng sai cấp tăng, cần đánh giá lại thay vì tuyên bố thành công chỉ bằng một chỉ số.

## 12. Danh sách kiểm tra cuối bài

Trước khi chốt yêu cầu, BA nên trả lời được:

- Đang giải thích quyết định nào, cho ai và để họ làm gì?
- Có lưu đủ dữ kiện và phiên bản để đối chiếu với kết quả thực tế không?
- Lời giải thích có nói rõ bước chưa thực hiện và việc người dùng cần làm tiếp không?
- Chỉ số đã có đơn vị đếm, mốc thời gian, tử số, mẫu số và cách xử lý ca chưa hoàn tất chưa?
- Cảnh báo có người nhận, quyền hành động, hạn xử lý và điều kiện đóng không?
- Người can thiệp có thể hiểu, từ chối hoặc sửa xử lý trong phạm vi được phép không?
- Có ngăn can thiệp trái thẩm quyền, xóa dấu vết và thực thi trùng không?
- Đã thử nghiệm dữ liệu sai, thiếu chứng từ, đúng ngưỡng, mất bằng chứng và dừng hệ thống chưa?

**Điểm cốt lõi:** giải thích giúp con người hiểu một kết quả; giám sát giúp tổ chức phát hiện hệ thống đang lệch; can thiệp giúp người có thẩm quyền đưa xử lý về trạng thái đúng. BA phải nối cả ba thành yêu cầu có bằng chứng, có chủ sở hữu và nghiệm thu được, thay vì chỉ ghi “hệ thống cần minh bạch và có con người giám sát”.
