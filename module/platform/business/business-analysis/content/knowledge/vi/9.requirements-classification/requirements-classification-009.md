# Chọn mô hình và mức chi tiết theo nhu cầu của người đọc

Một sơ đồ đúng có thể vẫn không giúp người đọc làm việc. Người quyết định phạm vi cần nhìn ranh giới và giá trị; người vận hành cần biết vai trò, nhánh xử lý và việc tiếp theo; người kiểm thử cần xác định kết quả cho từng điều kiện. Nếu dùng cùng một hình quá tổng quát hoặc quá chi tiết cho mọi người, thông tin quan trọng dễ bị che.

BA cần chọn **góc nhìn, mô hình và mức chi tiết theo câu hỏi mà người đọc phải trả lời**. Trong module BUSINESS_ANALYSIS, các lựa chọn có thể gồm sơ đồ bối cảnh, hành trình, BPMN, bảng quyết định/DMN, mô hình trạng thái, mô hình dữ liệu, yêu cầu và ví dụ nghiệm thu. Mục tiêu là tạo cách hiểu dùng được, giữ nhất quán giữa các góc nhìn và không sinh tài liệu chỉ để đủ bộ.

Sau bài học, bạn có thể:

- Xác định người sử dụng kết quả, quyết định và phần thông tin họ cần.
- Chọn mô hình theo quan hệ cần làm rõ: phạm vi, trình tự, điều kiện, trạng thái, dữ liệu hoặc trải nghiệm.
- Phân lớp chi tiết mà vẫn giữ nguyên nghĩa và các điều kiện trọng yếu.
- Liên kết nhiều mô hình để tránh mâu thuẫn hoặc sao chép khó duy trì.
- Kiểm tra mô hình bằng nhiệm vụ của người đọc và trường hợp cụ thể.

## 1. Chọn theo công việc, không chỉ theo chức danh

Câu hỏi “tài liệu dành cho quản lý hay kỹ thuật?” còn quá rộng. Cùng một người có thể cần tổng quan để quyết định phạm vi, rồi cần ví dụ chi tiết để xác nhận một quy tắc.

Trước khi tạo mô hình, hỏi:

1. Người đọc chuẩn bị quyết định hoặc thực hiện việc gì?
2. Họ cần hiểu quan hệ nào và ở phạm vi nào?
3. Điều gì họ đã biết; thuật ngữ hoặc ký pháp nào cần giải thích?
4. Hiểu sai phần nào sẽ làm công việc hoặc quyết định sai?
5. Họ cần đọc một lần để trao đổi hay dùng lại để vận hành, phát triển, kiểm thử?
6. Cần căn cứ và trạng thái xác nhận ở mức nào?

Không suy ra năng lực hiểu mô hình từ chức danh. Có thể dùng ký pháp chuẩn và diễn giải bằng tình huống, hoặc tạo góc nhìn đơn giản liên kết tới phần chi tiết. Việc rút gọn phải dựa trên mục đích, không phải giả định một nhóm không thể hiểu kỹ thuật.

## 2. Mỗi mô hình làm nổi bật một loại quan hệ

| Câu hỏi cần trả lời | Mô hình có thể phù hợp | Quan hệ làm nổi bật | Điều chưa tự mô tả đầy đủ |
|---|---|---|---|
| Thay đổi nằm ở đâu, giao tiếp với ai? | Sơ đồ bối cảnh, phạm vi | Bên tham gia, đầu vào/đầu ra, ranh giới | Mọi bước, điều kiện và ngoại lệ |
| Khách hàng cố đạt điều gì qua các điểm tiếp xúc? | Hành trình khách hàng | Mục tiêu, hành động, thông tin và trải nghiệm | Cách hệ thống thực hiện giao dịch phía sau |
| Ai làm gì, theo thứ tự và điều kiện nào? | Quy trình, BPMN khi phù hợp | Hoạt động, sự kiện, nhánh và bàn giao | Mọi thuộc tính dữ liệu hoặc mọi điều kiện quyết định phức tạp |
| Điều kiện nào dẫn đến kết quả nào? | Bảng quyết định, DMN khi phù hợp | Đầu vào, điều kiện, kết quả và phụ thuộc quyết định | Toàn bộ luồng công việc và trách nhiệm |
| Đối tượng có thể ở trạng thái nào và chuyển khi nào? | Mô hình trạng thái | Trạng thái, sự kiện và điều kiện chuyển | Mọi tương tác giữa nhiều vai trò |
| Thông tin có nghĩa gì và liên hệ ra sao? | Mô hình dữ liệu, từ điển thuật ngữ | Đối tượng, thuộc tính, khóa và quan hệ | Thứ tự xử lý hoặc trải nghiệm người dùng |
| Giải pháp phải thực hiện hành vi gì? | Đặc tả yêu cầu/use case theo nhu cầu | Điều kiện, hành vi, dữ liệu và ngoại lệ | Mọi phẩm chất vận hành nếu chưa bổ sung |
| Làm sao biết kết quả đúng? | Ví dụ, kịch bản và tiêu chí nghiệm thu | Đầu vào, hành động, kết quả quan sát được | Quy tắc tổng quát nếu chỉ có vài ví dụ |
| Một phương án đáp ứng nhu cầu đến đâu? | Ma trận Fit-Gap hoặc phân tích phương án | Yêu cầu, bằng chứng đáp ứng, khoảng thiếu và đánh đổi | Luồng vận hành chi tiết và tính đúng của nguồn nếu chưa kiểm tra |

Không cần dùng hết bảng. Chọn mô hình giải đáp phần chưa biết quan trọng, rồi bổ sung khi giới hạn của mô hình ảnh hưởng quyết định.

### Một mô hình không thay mọi loại bằng chứng

BPMN có thể đúng hình thức mà sai nội dung. Bảng quyết định có thể dễ đọc nhưng thiếu điều kiện đầu vào. Một mô hình dữ liệu có thể thể hiện khóa dự kiến nhưng chưa chứng minh dữ liệu thực tế duy nhất. Phải giữ nguồn, trạng thái và cách kiểm chứng.

## 3. Mức chi tiết là mức đủ cho mục đích

Có thể tổ chức thành các lớp liên kết:

| Lớp nhìn | Nội dung thường cần | Dùng khi |
|---|---|---|
| Bối cảnh và kết quả | Mục tiêu, ranh giới, bên liên quan, đầu ra và điều chưa biết lớn | Quyết định ưu tiên, phạm vi hoặc hướng tiếp tục |
| Nghiệp vụ | Luồng, vai trò, quy tắc, trạng thái và khái niệm | Thống nhất cách vận hành và điều kiện đúng |
| Hành vi và thông tin giải pháp | Điều kiện, dữ liệu, sự kiện, giao tiếp, ngoại lệ trong phạm vi | Phát triển, kiểm thử, đối soát và chuẩn bị vận hành |
| Kiểm chứng | Ví dụ biên, kết quả mong muốn, nguồn bằng chứng và cách đo | Xác nhận đáp ứng và đánh giá sau thay đổi |

Đây là cách chia để lựa chọn góc nhìn, không phải thứ tự bắt buộc hoặc mức trưởng thành của người đọc. Có thể cần nhiều lớp cùng lúc.

### Khi nào cần tăng chi tiết?

Cần tăng ở phần dễ hiểu sai, có tác động lớn, nhiều ngoại lệ, nhiều bên bàn giao hoặc khó hỏi trực tiếp về sau. Những từ như “hợp lệ”, “đúng người”, “kịp thời” cần định nghĩa nếu người thực hiện phải quyết định từ chúng.

Không cần đi vào thiết kế nội bộ khi câu hỏi chỉ là ranh giới thay đổi. Cũng không nên giữ một mô hình ở mức “xử lý phiếu” nếu người kiểm thử cần biết dữ liệu nào phải bị chặn.

### Rút gọn không có nghĩa bỏ điều kiện làm đổi kết quả

Có thể gộp nhiều thao tác thành “kiểm tra điều kiện”, nhưng phải cho biết nhóm điều kiện đó gồm những gì hoặc liên kết tới nguồn chi tiết. Nếu rút mất thứ tự chứng từ trước phân cấp, góc nhìn tổng quan có thể dẫn tới quyết định sai.

## 4. Dữ kiện chung để tạo nhiều góc nhìn

Tình huống giả lập phiếu đề nghị chi có quy tắc bắt buộc:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc khi đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ phải trả lại, chưa chọn cấp.

Bài chưa có danh mục chứng từ, cơ chế gửi lại, nguồn xác định người giữ vai trò hoặc ngoại lệ ủy quyền. Những phần đó phải được ghi là cần khảo sát khi ảnh hưởng mức đặc tả. Không tự bổ sung để mô hình trông hoàn chỉnh.

## 5. Minh họa các góc nhìn từ cùng dữ kiện

### 5.1. Góc nhìn người quyết định phạm vi

Họ có thể cần một bản mô tả ngắn:

> Phạm vi đang xem xét là tiếp nhận, kiểm tra điều kiện, trả lại thiếu hồ sơ và giao cấp duyệt lần đầu. Quy tắc đầu vào và thẩm quyền phải được giữ. Cần làm rõ danh mục chứng từ, nguồn người giữ vai trò và dữ liệu để đo chờ/sai cấp. Phần thanh toán hoặc hạch toán chưa tự thuộc phạm vi chỉ vì có phiếu đề nghị chi.

Kèm sơ đồ bối cảnh có các bên và thông tin trao đổi nếu nó giúp quyết định. Chưa cần mọi trường dữ liệu hoặc mọi hành vi giao diện, nhưng các phụ thuộc có thể làm thay đổi phạm vi phải hiện ra.

Không viết “đã giảm chờ” khi mới mô tả khả năng dự kiến. Mục tiêu, giả thuyết đóng góp và kết quả quan sát là các trạng thái khác nhau.

### 5.2. Góc nhìn người vận hành

Họ cần thứ tự và trách nhiệm. Một diễn giải logic rút gọn:

```text
Tiếp nhận phiếu
  → Kiểm tra số tiền
      Không hợp lệ: chưa chuyển duyệt
      Hợp lệ: kiểm tra chứng từ
          Thiếu: trả lại bổ sung, chưa chọn cấp
          Đủ: xác định và giao cấp theo ngưỡng
```

Đây là diễn giải luồng, không phải sơ đồ BPMN chuẩn. Nếu dùng BPMN, cần thể hiện rõ vai trò, hoạt động, điều kiện và các nhánh; trách nhiệm cụ thể phải được xác nhận.

Luồng trên chưa trả lời chi tiết cách sửa/gửi lại hoặc xử lý nguồn vai trò thiếu. Nếu người vận hành cần dùng để thực hiện đầy đủ, phải làm rõ các phần đó hoặc nêu phạm vi sử dụng có điều kiện.

### 5.3. Góc nhìn người xác nhận quy tắc

Bảng logic giúp kiểm tra điều kiện và biên:

| Điều kiện số tiền | Chứng từ | Kết quả | Cấp duyệt |
|---|---|---|---|
| Không phải số nguyên dương | Chưa dùng để quyết định tiếp | Dữ liệu không hợp lệ, chưa chuyển duyệt | Chưa chọn |
| Số nguyên dương | Thiếu | Trả lại bổ sung | Chưa chọn |
| Số nguyên dương, dưới 20.000.000 | Đủ | Đủ điều kiện giao | Trưởng bộ phận |
| Số nguyên dương, từ 20.000.000 | Đủ | Đủ điều kiện giao | Giám đốc |

Bảng minh họa logic, chưa là tệp DMN có thể thực thi. Khi cần DMN, phải định nghĩa đầu vào, kiểu dữ liệu, phụ thuộc giữa các quyết định và cách xử lý đầu vào không hợp lệ phù hợp công cụ.

Bảng này bổ sung cho luồng, không thể hiện đầy đủ người nào kiểm tra hoặc cách bàn giao. Người đọc cần cả phần nguồn quy tắc và trạng thái xác nhận.

### 5.4. Góc nhìn người làm dữ liệu và đối soát

Cần các khái niệm cùng quan hệ:

| Khái niệm | Điều cần xác nhận |
|---|---|
| Phiếu | Mã ổn định, số tiền, dữ kiện chứng từ và phạm vi thời điểm |
| Lượt giao | Mã hoặc cách nhận diện, cấp thực tế, người nhận, thứ tự và thời điểm |
| Sự kiện bắt đầu | Lượt nào bắt đầu, thời điểm và ý nghĩa nghiệp vụ |
| Cấp chuẩn | Quy tắc và dữ kiện dùng để xác định tại thời điểm giao |
| Nguồn vai trò | Cách xác định người giữ vai trò theo bộ phận/hiệu lực nếu cần |

Mô hình dữ liệu hoặc từ điển cần giúp phân biệt một phiếu với nhiều lượt/sự kiện của nó. Chỉ có hình chữ nhật “Phiếu” và “Người duyệt” chưa đủ để tính giao lần đầu nếu lịch sử không được thể hiện.

Chưa nên quyết định mọi tên bảng/cột vật lý nếu nhiệm vụ chỉ cần thống nhất nghĩa. Khi chuyển sang giao tiếp hoặc triển khai, mức tên trường, kiểu và điều kiện phải cụ thể theo phạm vi đã chọn.

### 5.5. Góc nhìn người kiểm thử

Họ cần đầu vào và kết quả có thể quan sát:

| Ca | Đầu vào | Kết quả mong muốn |
|---|---|---|
| TC-01 | 0 đồng, đủ chứng từ | Chưa chuyển duyệt vì số tiền không hợp lệ |
| TC-02 | 19.999.999 đồng, đủ chứng từ | Cấp trưởng bộ phận |
| TC-03 | 20.000.000 đồng, đủ chứng từ | Cấp giám đốc |
| TC-04 | 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung; chưa chọn cấp |
| TC-05 | 20.000.000,5 đồng, đủ chứng từ | Chưa chuyển duyệt; không làm tròn ngầm |

Dấu phẩy ở TC-05 là dấu thập phân. Các ví dụ giúp kiểm tra cách hiểu, chưa là toàn bộ bộ kiểm thử. Tùy phạm vi còn cần thiếu giá trị, số âm, gửi lại, dữ kiện thay đổi và nguồn vai trò không xác định.

Chỉ kiểm tra thông báo “cần bổ sung” chưa chứng minh phiếu chưa được giao cấp. Bằng chứng phải phù hợp hành vi bị chặn hoặc được phép.

## 6. Dùng định nghĩa chỉ số để nối mô hình và nguồn dữ liệu

Một định nghĩa làm việc của bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, tính theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu tiên; lịch sử giao lại hoặc bản ghi trùng không tự tạo phiếu mới.

Các lớp mô hình cần giữ nhất quán:

- Quy trình cho biết sự kiện giao và bắt đầu xử lý là gì.
- Quy tắc cho biết cấp chuẩn trong điều kiện nào.
- Mô hình dữ liệu cho biết khóa, quan hệ và nguồn mốc.
- Yêu cầu quy định khả năng cần ghi hoặc cung cấp dữ liệu.
- Tiêu chí nghiệm thu và SQL kiểm tra dữ liệu mẫu theo cùng định nghĩa.

Một sơ đồ tổng quan không cần thể hiện mọi trường, nhưng phải liên kết được tới phần giải thích. Nếu thiếu mốc bắt đầu ở nguồn, báo khoảng thiếu; không thay thời điểm kết thúc rồi gọi là cùng thời gian chờ.

## 7. Giữ nhiều góc nhìn nhất quán

### 7.1. Có nguồn nội dung chính

Xác định nơi giữ quy tắc, thuật ngữ và quyết định hiện hành. Các góc nhìn có thể tham chiếu cùng mã thay vì chép nguyên câu ở nhiều nơi.

Ví dụ, TC-03 liên kết quy tắc ngưỡng, dòng bảng quyết định và nhánh giao giám đốc. Nếu một nơi ghi “trên 20 triệu”, nơi khác ghi “từ 20 triệu”, đó là mâu thuẫn cần sửa theo dữ kiện bài.

### 7.2. Ghi trạng thái mô hình

Mỗi mô hình quan trọng cần biết phạm vi, phiên bản, ngày hoặc mốc áp dụng, nguồn và mức xác nhận. Phân biệt hiện trạng có bằng chứng, giả thuyết, phương án đề xuất và trạng thái tương lai được chọn.

Đừng để người phát triển dùng một sơ đồ khám phá chưa xác nhận như đặc tả đã chốt. Cũng không dùng bản hiện trạng để khẳng định tổ chức muốn giữ mọi cách làm hiện có.

### 7.3. Kiểm tra thay đổi theo quan hệ

Nếu một quy tắc hoặc ranh giới thay đổi trong nhiệm vụ thật, xem lại mô hình và ví dụ liên quan. Một thay đổi trường dữ liệu có thể ảnh hưởng phép đo; một thay đổi nguồn vai trò có thể ảnh hưởng giao người nhận; một thay đổi phạm vi có thể làm thiếu sự kiện cần lấy từ hệ thống khác.

Bài này giữ nguyên ngưỡng và thứ tự đã cho. Không có quyết định thay thẩm quyền hoặc thêm ngoại lệ.

## 8. Thực hành: chọn gói mô hình theo sáu nhu cầu đọc

### Đề bài

Dùng dữ kiện ở phần 4. Nhóm có sáu yêu cầu sử dụng kết quả:

| Mã | Người đọc và công việc |
|---|---|
| R1 | Chủ sáng kiến cần quyết định ranh giới phân tích và các phụ thuộc lớn |
| R2 | Người tiếp nhận cần hiểu thứ tự kiểm tra, nhánh trả lại và bàn giao |
| R3 | Người có thẩm quyền quy tắc cần kiểm tra trường hợp đúng ngưỡng và điều kiện tiên quyết |
| R4 | Nhóm dữ liệu cần biết có thể tính chờ và sai cấp từ nguồn hiện có không |
| R5 | Phát triển/kiểm thử cần cùng xác định hành vi đúng và dữ liệu cần lưu |
| R6 | Người đề nghị cần hiểu khi phiếu bị trả lại thì biết việc gì phải bổ sung |

Hiện có một hình “Nhận phiếu → Giao duyệt → Xong” và một bảng tiền gồm “dưới 20 triệu: trưởng bộ phận; còn lại: giám đốc”. Chưa có nguồn danh mục chứng từ, lịch sử giao hoặc xác nhận mốc bắt đầu xử lý.

Hãy thực hiện:

1. Nêu vì sao hai sản phẩm hiện có chưa đủ và điểm nào có thể dẫn tới kết quả sai.
2. Với R1–R6, chọn mô hình/góc nhìn chính, mức chi tiết và cách kiểm tra với người đọc. Không bắt buộc tạo sáu tài liệu riêng.
3. Chọn ba nội dung phải giữ giống nhau ở các góc nhìn.
4. Đề xuất thứ tự phân tích có xét phần thông tin còn thiếu.
5. Nêu một mô hình bạn chưa tạo ở giai đoạn này và lý do theo câu hỏi.
6. Đặt điều kiện để gọi gói mô hình sẵn sàng cho phát triển/kiểm thử, gồm cách báo phần chưa biết.

### Tự đối chiếu: đánh giá sản phẩm hiện có

Hình ba bước không giữ nhánh dữ liệu sai, thiếu chứng từ và điều kiện trước giao cấp. Từ “xong” cũng không xác định xong giao, xong duyệt hay xong thanh toán. Bảng “còn lại” có thể nhận cả số tiền không hợp lệ và phiếu thiếu hồ sơ; nó chưa nêu số nguyên dương và điều kiện chứng từ.

Không chỉ cần làm hình đẹp hơn. Cần sửa nội dung và gắn trạng thái nguồn trước khi dùng cho quyết định hoặc thực hiện.

### Tự đối chiếu: lựa chọn góc nhìn

| Nhu cầu | Góc nhìn chính | Mức đủ và cách kiểm tra |
|---|---|---|
| R1 | Bối cảnh/phạm vi và phần chưa biết | Ranh giới, đầu ra, bên liên quan, nguồn chứng từ/vai trò/sự kiện; dùng lựa chọn phạm vi cụ thể để rà soát |
| R2 | Quy trình/BPMN khi cần | Vai trò, thứ tự, nhánh chặn/trả lại/giao; đi qua hồ sơ có số tiền sai và thiếu chứng từ |
| R3 | Bộ quy tắc, bảng quyết định và ca biên | Điều kiện đủ, kiểu/đơn vị, dưới/từ ngưỡng; người có quyền xác định cùng kết quả cho các ca |
| R4 | Khái niệm dữ liệu, sự kiện và đặc tả phép đo | Đơn vị phiếu/lượt, khóa, lịch sử, mốc và dữ liệu thiếu; kiểm tra mẫu nguồn và phép tính phù hợp |
| R5 | Yêu cầu hành vi liên kết luồng/quy tắc/dữ liệu, ví dụ nghiệm thu | Đầu vào, kết quả, ngoại lệ trong phạm vi và bằng chứng; độc lập xác định kết quả rồi đối chiếu |
| R6 | Tình huống hoặc bản mẫu phản hồi, liên kết nhánh bổ sung | Nội dung cần biết, lý do và bước tiếp; thử cách hiểu với người đề nghị, chưa coi bản mẫu là xử lý thật |

R1 không cần mọi tên cột vật lý để quyết định phạm vi, nhưng phải biết nếu nguồn mốc không có thì kế hoạch đo bị ảnh hưởng. R6 không cần đọc toàn bộ mô hình dữ liệu, nhưng thông tin phản hồi phải dựa trên danh mục chứng từ được xác nhận.

Có thể dùng một kho chung với trang tổng quan, liên kết tới quy tắc, dữ liệu và kịch bản. Không nhân bản tất cả chỉ để phục vụ từng nhóm.

### Tự đối chiếu: nhất quán, phụ thuộc và phần chưa tạo

Ba nội dung phải giữ là: kiểm tra số nguyên dương trước; thiếu chứng từ trả lại trước chọn cấp; dưới 20 triệu thuộc trưởng bộ phận, từ 20 triệu thuộc giám đốc khi đủ điều kiện. Các ví dụ và dữ liệu đối soát cũng phải dùng cùng nghĩa đó.

Có thể dựng bối cảnh và luồng nháp sớm, đồng thời xác minh danh mục chứng từ, nguồn vai trò và khả năng dữ liệu. Bộ quy tắc cùng ca biên giúp rà soát luồng. Mức chi tiết phản hồi và đo cần kết quả nguồn tương ứng; không tự điền danh mục hoặc mốc còn thiếu.

Một sơ đồ thiết kế chi tiết thanh toán ngân hàng chưa cần ở phạm vi này nếu chưa có quyết định phân tích khả năng đó. Một mô hình trạng thái chi tiết cũng có thể để sau nếu câu hỏi hiện đã được giải đáp bằng luồng và quy tắc; nếu phát hiện trạng thái gây hiểu khác, cần bổ sung có mục đích.

### Tự đối chiếu: điều kiện sẵn sàng

Gói dùng cho phát triển/kiểm thử cần hành vi trong phạm vi được xác nhận, quy tắc nhất quán, ca trọng yếu có kết quả rõ và dữ liệu/nguồn cần thiết đã làm rõ ở mức ảnh hưởng thực hiện. Phần còn mở phải có tác động, vai trò xử lý và quyết định phần nào được làm tiếp.

Chưa thể gọi kiểm tra chứng từ đã đặc tả đầy đủ nếu danh mục cốt lõi còn chưa có. Chưa thể cam kết báo cáo chờ tính được nếu nguồn mốc bắt đầu chưa xác nhận. Có thể bàn giao một phần đã rõ, với ranh giới và điều kiện được ghi minh bạch.

## 9. Kiểm tra hiệu quả bằng nhiệm vụ của người đọc

Đừng chỉ hỏi “sơ đồ có dễ nhìn không?”. Có thể yêu cầu:

- Người quyết định chỉ ra phần thuộc phạm vi và phụ thuộc cần giải quyết.
- Người vận hành mô tả bước tiếp với một phiếu thiếu hồ sơ.
- Người xác nhận quy tắc quyết định ca đúng ngưỡng.
- Người dữ liệu chỉ ra nguồn, khóa và mốc để tính một chỉ số.
- Người kiểm thử nêu bằng chứng chứng minh chưa giao cấp khi chưa đủ điều kiện.
- Người đề nghị diễn giải việc cần làm sau thông báo trả lại.

Nếu các câu trả lời khác nhau, kiểm tra nội dung, thuật ngữ, mức chi tiết hoặc nguồn trước khi kết luận người đọc không hiểu ký pháp. Sửa mô hình theo nguyên nhân và giữ liên kết để các góc nhìn không lệch nhau.

Lựa chọn mô hình tốt giúp người đọc trả lời đúng câu hỏi của mình, trong khi vẫn có đường đi tới chi tiết và căn cứ cần thiết. Đó là cách BA làm yêu cầu dễ dùng cho nhiều vai trò mà không làm mất nghĩa hoặc tạo một bộ tài liệu khó duy trì.