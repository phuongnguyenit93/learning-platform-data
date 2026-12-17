# Phân cấp mục tiêu, năng lực, tính năng và yêu cầu chi tiết

“Giảm thời gian chờ”, “quản lý thẩm quyền”, “tự động phân cấp” và “phiếu đúng 20 triệu phải đến giám đốc” đều liên quan cùng một thay đổi, nhưng trả lời các câu hỏi khác nhau. Nếu đặt tất cả vào một danh sách ngang hàng, nhóm khó biết vì sao phải làm một chức năng, phần nào tạo giá trị và chi tiết nào bắt buộc phải giữ.

Phân cấp giúp nối lý do thay đổi với khả năng cần có, nhóm hành vi giải pháp và các điều kiện có thể kiểm tra. Mục đích là tạo mạch giải thích và quản lý phạm vi, không phải chia mọi thứ thành một cây hoàn hảo hoặc buộc tổ chức dùng cùng một bộ tên gọi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt mục tiêu, năng lực, tính năng và yêu cầu chi tiết bằng câu hỏi mỗi cấp trả lời.
- Phân rã từ kết quả mong muốn xuống các hành vi cùng điều kiện cần có.
- Giữ quy tắc, dữ liệu và chất lượng dùng chung khi một nội dung liên quan nhiều tính năng.
- Dùng truy vết để tìm thiếu sót, việc chưa có lý do và tác động thay đổi.
- Chọn phạm vi nhỏ nhưng trọn luồng, thay vì cắt mất điều kiện bắt buộc để có ít công việc hơn.

## 1. Bốn cấp với bốn câu hỏi

| Cấp | Câu hỏi chính | Ví dụ |
|---|---|---|
| Mục tiêu | Tổ chức hoặc bên liên quan cần đạt kết quả gì và vì sao? | Phiếu đủ điều kiện được xử lý kịp thời, đúng thẩm quyền. |
| Năng lực | Tổ chức hoặc giải pháp cần làm được việc gì để hỗ trợ mục tiêu? | Kiểm soát đầu vào, phân công theo thẩm quyền, theo dõi hàng chờ. |
| Tính năng | Nhóm hành vi nào của giải pháp thể hiện một phần năng lực? | Kiểm tra phiếu và trả bổ sung, phân cấp theo ngưỡng, xem chỉ số. |
| Yêu cầu chi tiết | Trong điều kiện cụ thể, giải pháp phải làm gì hoặc đáp ứng giới hạn nào? | Với phiếu đủ chứng từ đúng 20 triệu đồng, phân đến giám đốc. |

Tên “tính năng” có thể được tổ chức khác dùng cho một phạm vi rộng hoặc hẹp hơn. Một số nhóm còn dùng epic, story hoặc use case. Không nên chỉ đổi tên rồi coi đã phân tích xong. Cần thống nhất ý nghĩa, mức chi tiết và liên kết trong bối cảnh đang làm.

### Không phải bốn loại tài liệu tách biệt

Có thể quản lý bốn cấp trong một công cụ, bảng liên kết hoặc bộ tài liệu có mã. Điều cần giữ là câu hỏi, phạm vi, lý do và cách kiểm chứng. Một dòng ngắn vẫn có thể ở cấp mục tiêu; một đoạn dài vẫn có thể chỉ mô tả tính năng mơ hồ.

Độ chi tiết không phải số từ. “Hệ thống xử lý đúng mọi phiếu” ngắn nhưng chưa đủ cụ thể để kiểm tra. “Từ 20 triệu đồng, nếu số tiền nguyên dương và đủ chứng từ, phân giám đốc” rõ hơn vì có điều kiện cùng kết quả.

## 2. Mục tiêu: mô tả kết quả, không đặt sẵn phương án

Mục tiêu tốt cần làm rõ đối tượng, kết quả, phạm vi, thời gian, cách đo và điều kiện bảo vệ phù hợp. Nếu chưa có mức nền hoặc mức mục tiêu, ghi việc cần xác nhận, không tự bịa một cam kết.

| Cách viết | Đánh giá |
|---|---|
| Xây bảng điều khiển hàng chờ. | Đầu ra hoặc tính năng, chưa nói kết quả cần đạt. |
| Giảm thời gian chờ trong phạm vi thử nghiệm, giữ đúng kiểm tra và phân cấp. | Có hướng kết quả, cần làm rõ mức, mốc đo, kỳ và trách nhiệm. |
| Hoàn thành 20 tính năng. | Chỉ số bàn giao, chưa chứng minh giá trị hoặc kết quả nghiệp vụ. |
| Mọi người hài lòng. | Quá rộng, cần nhóm, tình huống, dấu hiệu và cách kiểm chứng. |

Có thể đề xuất mục tiêu giả lập như “giảm thời gian chờ trung bình từ 150 xuống không quá 60 phút trong bốn tuần thử nghiệm ở đơn vị A”. Các con số là giả định học tập hoặc đề xuất cần xác nhận trong tổ chức thật, không tự phát sinh từ quy tắc ngưỡng tiền.

Mục tiêu không tự cấp quyền bỏ kiểm soát. Nếu cần nhanh hơn, nhóm phải tìm cách phù hợp với điều kiện bắt buộc hoặc đề nghị thay đổi qua đúng thẩm quyền khi bối cảnh cho phép. Không âm thầm sửa quy tắc để chỉ số đẹp hơn.

## 3. Năng lực: khả năng làm việc, rộng hơn một màn hình

Trong bài, năng lực nghiệp vụ là khả năng tổ chức thực hiện một nhóm công việc có ý nghĩa, ví dụ quản lý tiếp nhận, quyết định theo thẩm quyền hoặc đối soát giao dịch. Nó có thể cần con người, quy trình, thông tin và công nghệ phối hợp.

Nếu đang nói về năng lực của riêng giải pháp, cần ghi rõ phạm vi đó. “Phần mềm có khả năng tính cấp phân công” hẹp hơn “tổ chức có khả năng duyệt phiếu đúng thẩm quyền”. Tổ chức còn cần người được giao quyền, lịch xử lý, cách giải quyết ngoại lệ và căn cứ nghiệp vụ.

| Năng lực nghiệp vụ | Những thành phần có thể cần |
|---|---|
| Kiểm soát đầu vào phiếu. | Quy tắc số tiền/chứng từ, người xác nhận nội dung, biểu mẫu, dữ liệu, cách trả bổ sung. |
| Phân công đúng thẩm quyền. | Chính sách ngưỡng, vai trò, cơ chế thực thi, dấu vết phân đầu và xử lý sai lệch. |
| Theo dõi và cải thiện hàng chờ. | Mốc thời gian đúng nghĩa, phép đo, người xem và khả năng hành động khi có chậm. |

Một báo cáo không tự tạo đầy đủ năng lực cải thiện hàng chờ. Nếu không ai nhận trách nhiệm theo dõi hoặc không có khả năng điều phối, năng lực còn khoảng trống dù tính năng báo cáo đã có.

Không mô tả năng lực bằng tên công cụ quá sớm. “Sử dụng công cụ X” thường là một lựa chọn hiện thực hóa, chưa nói khả năng nghiệp vụ nào cần có hoặc vì sao công cụ đó phù hợp.

## 4. Tính năng: nhóm hành vi có ý nghĩa sử dụng

Tính năng gom một phần hành vi giải pháp để thảo luận phạm vi, giá trị và phụ thuộc. Tên tính năng cần đủ rõ để không gợi một hành vi vượt phạm vi.

Ví dụ:

- Tiếp nhận và phản hồi kết quả kiểm tra đầu vào.
- Trả phiếu thiếu chứng từ để bổ sung.
- Phân công cấp duyệt theo ngưỡng khi đủ điều kiện.
- Ghi nhận và tra cứu hàng chờ, dữ liệu sai cấp.

“Ứng dụng tự duyệt” là tên mơ hồ. Nó có thể bị hiểu là tự phân công hoặc tự chấp thuận chi. Nếu phạm vi chỉ là phân cấp, cần dùng tên thể hiện phân công và nêu rõ người có thẩm quyền vẫn thực hiện xem xét.

Một tính năng có thể phục vụ nhiều năng lực. Ghi nhật ký vừa hỗ trợ theo dõi hàng chờ vừa hỗ trợ đối chiếu phân cấp. Ngược lại, một năng lực có thể cần nhiều tính năng cùng thay đổi ngoài phần mềm.

Tính năng cũng có thể phụ thuộc nhau. Phân cấp đúng phải đặt sau kiểm tra đầu vào; màn hình hàng chờ cần dữ liệu sự kiện. Chỉ đếm số tính năng không cho biết luồng đã trọn hoặc đủ điều kiện phát hành.

## 5. Yêu cầu chi tiết: rõ điều kiện, hành vi và bằng chứng

Yêu cầu chi tiết có thể là chức năng, thuộc tính chất lượng hoặc ràng buộc đã có căn cứ. Nó cần đủ rõ để người thực hiện và người kiểm tra cùng hiểu.

Một khung:

```text
Mã và nội dung:
Liên kết mục tiêu/năng lực/tính năng:
Nguồn và quy tắc liên quan:
Điều kiện, dữ liệu và sự kiện kích hoạt:
Hành vi hoặc mức chất lượng/ràng buộc:
Kết quả, ngoại lệ, điều bị ngăn:
Tiêu chí kiểm tra và ví dụ:
Người xác nhận, trạng thái, phiên bản:
```

Một yêu cầu không nên gộp nhiều hành vi độc lập đến mức khó biết phần nào đạt. Tuy vậy, không tách điều kiện khỏi kết quả làm mất ý nghĩa. “Phiếu thiếu chứng từ” chưa là yêu cầu; “khi số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung và chưa phân cấp” mới nêu hành vi cần bảo vệ.

### Chi tiết không đồng nghĩa với chốt thiết kế

BA có thể đặc tả kết quả phải giữ, dữ liệu, quyền và ngoại lệ mà chưa quyết định cấu trúc cơ sở dữ liệu. Nếu một công nghệ hoặc cách triển khai là ràng buộc thật, ghi nguồn cùng lý do. Không đưa sở thích thành bắt buộc chỉ vì đang ở cấp “chi tiết”.

### Đừng để chất lượng biến mất khi phân rã

Yêu cầu hiệu năng, phân quyền, khả năng sử dụng hoặc ràng buộc dữ liệu có thể cắt ngang nhiều tính năng. Cần liên kết rõ đối tượng cùng điều kiện áp dụng; không để chúng nằm ở một phụ lục mà không ai biết chức năng nào phải kiểm tra.

Cũng không gắn cùng một mức mặc định cho mọi tính năng nếu chưa có căn cứ. Tải, dữ liệu, mốc thời gian và cách xác minh cần được làm rõ theo nhu cầu.

## 6. Tình huống: phân rã luồng duyệt phiếu

### 6.1. Căn cứ nghiệp vụ giả lập

Số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ; 0 và số âm không hợp lệ. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc. Phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Phân cấp không tự chấp thuận khoản chi.

### 6.2. Bản đồ bốn cấp minh họa

```mermaid
flowchart TD
    G01[G01: Xử lý phiếu kịp thời, đúng thẩm quyền]
    C01[C01: Kiểm soát đầu vào]
    C02[C02: Phân công theo thẩm quyền]
    C03[C03: Theo dõi và cải thiện hàng chờ]
    F01[F01: Kiểm tra và phản hồi đầu vào]
    F02[F02: Phân cấp khi đủ điều kiện]
    F03[F03: Ghi sự kiện và cung cấp dữ liệu theo dõi]
    R01[R01: Kiểm tra tiền nguyên dương trước]
    R02[R02: Thiếu chứng từ trả bổ sung, chưa phân cấp]
    R03[R03: Dưới 20 triệu trưởng bộ phận; từ 20 triệu giám đốc]
    R04[R04: Giữ lần phân đầu và các mốc đúng nghĩa]
    G01 --> C01
    G01 --> C02
    G01 --> C03
    C01 --> F01
    C02 --> F02
    C02 --> F03
    C03 --> F03
    F01 --> R01
    F01 --> R02
    F02 --> R03
    F03 --> R04
```

Sơ đồ là bản đồ đóng góp/phân rã, không phải quy trình thực hiện. Trình tự tiền → chứng từ → cấp vẫn cần được thể hiện bằng quy trình hoặc bảng quy tắc. Các đường không chứng minh mọi kết quả sẽ tự xảy ra sau khi tính năng hoàn thành.

### 6.3. Bảng truy vết cho các điểm dễ bỏ sót

| Yêu cầu | Phần hỗ trợ | Quy tắc/phụ thuộc | Bằng chứng kiểm tra |
|---|---|---|---|
| R01 | C01, F01. | Kiểm tra số tiền trước; chưa phân cấp nếu không hợp lệ. | 0, âm, phần lẻ; ca 0 đồng thời thiếu chứng từ để kiểm tra thứ tự. |
| R02 | C01, F01; là điều kiện trước F02. | Tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp. | 25 triệu thiếu chứng từ không phát sinh phân công giám đốc. |
| R03 | C02, F02. | Chỉ sau R01, R02; đúng dấu so sánh ở 20 triệu. | 19.999.999 và 20.000.000 đủ chứng từ đi đúng hai cấp khác nhau. |
| R04 | C02/C03, F03. | Liên kết đúng phiếu, ý nghĩa mốc được xác nhận; giữ lịch sử. | Truy xuất lần phân đầu, mốc giao và bắt đầu xem xét trên dữ liệu mẫu. |

Nếu sao chép quy tắc ngưỡng vào nhiều nơi, cần nguồn chính thức cùng liên kết để tránh một bản sửa, một bản cũ. Nếu có yêu cầu dùng chung, có thể quản lý một nội dung với nhiều liên kết thay vì nhân bản thành các bản không còn nhất quán.

## 7. Phân rã đủ dùng, tránh quá rộng hoặc vụn

| Dấu hiệu | Vấn đề | Cách chỉnh |
|---|---|---|
| Mục tiêu là danh sách màn hình. | Chưa rõ kết quả mong muốn. | Hỏi nhu cầu, mức nền, phạm vi và cách đánh giá. |
| Năng lực là tên công nghệ. | Nhảy sớm đến hiện thực hóa. | Mô tả tổ chức cần làm được gì trước. |
| Tính năng tên “xử lý tất cả”. | Không thấy nhóm hành vi hoặc giới hạn. | Tách theo công việc và giá trị sử dụng phù hợp. |
| Yêu cầu gồm nhiều kết quả không liên quan. | Khó kiểm tra, giao người và quản lý thay đổi. | Tách nhưng giữ điều kiện/phụ thuộc. |
| Mỗi từ hoặc trường thành một yêu cầu không có ngữ cảnh. | Vụn, mất ý nghĩa hành vi. | Ghép lại đủ điều kiện, kết quả và lý do. |
| Mỗi nội dung chỉ được phép có một cha. | Mất liên kết dùng chung. | Cho phép nhiều quan hệ được giải thích; tránh đếm trùng phạm vi/lợi ích. |
| Đếm phần việc để kết luận đã đủ giá trị. | Không kiểm tra trọn luồng và kết quả. | Dùng giao dịch đầu–cuối cùng phép đo sau sử dụng. |

Không có một số cấp hoặc số yêu cầu tối ưu cố định cho mọi sáng kiến. Mức phân rã cần đủ cho quyết định, giao việc, ước lượng, kiểm tra và thay đổi trong bối cảnh đó.

### Kiểm tra từ trên xuống và từ dưới lên

Từ mục tiêu, hỏi năng lực nào còn thiếu, tính năng nào tạo khả năng và chi tiết nào bảo vệ hành vi. Từ một yêu cầu, hỏi nó phục vụ gì, có căn cứ bắt buộc không và nếu bỏ thì điều gì bị ảnh hưởng.

Một yêu cầu không có liên kết chưa chắc vô ích; có thể còn thiếu ghi nhận lý do. Cần kiểm tra trước khi loại. Một mục tiêu chưa có đầu ra hoặc trách nhiệm hỗ trợ là khoảng trống cần làm rõ.

## 8. Dùng phân cấp để chọn một phạm vi trọn luồng

Một phạm vi nhỏ có thể chỉ áp dụng một đơn vị hoặc một nhóm loại phiếu, nhưng mọi phiếu trong phạm vi phát hành vẫn cần tuân thủ quy tắc áp dụng. Không thể chọn làm phân cấp theo tiền và để điều kiện chứng từ “sau này” nếu luồng mới đã đưa phiếu đến người duyệt.

Có thể bàn giao theo lát cắt có ý nghĩa, chẳng hạn tiếp nhận–kiểm tra–trả bổ sung–phân cấp cho phạm vi đã xác định, kèm dữ liệu tối thiểu để đo. Bảng điều khiển nâng cao có thể làm sau nếu cách theo dõi thay thế đủ đáp ứng yêu cầu đã được chấp thuận. Phần nào được dời cần được phân tích tác động, không tự giả định mọi báo cáo đều tùy chọn.

Tách nội dung phát hành khỏi thứ tự phát triển. Nhóm có thể xây điều kiện phân cấp trước trong môi trường thử, nhưng điều đó không cho phép phát hành thiếu kiểm tra đầu vào. Cần đánh giá sự kết hợp khi người dùng thực sự sử dụng.

### Không tính trùng giá trị

Hai tính năng cùng hỗ trợ giảm chuyển lại không có nghĩa cộng được hai ước lượng lợi ích. Cần xác định chúng tác động vào nhóm nào, cơ chế nào và có trùng phần kết quả không. Đường truy vết là căn cứ hỏi, chưa phải phép tính giá trị.

## 9. Kiểm tra kết quả ở đúng cấp

Trong tình huống có thể dùng:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu, sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Mốc có quyết định gồm cả thời gian xử lý; thời gian chuẩn bị/bổ sung nằm ngoài chỉ số hàng đợi này và cần đo riêng nếu liên quan mục tiêu.

R04 đáp ứng và báo cáo chạy đúng là bằng chứng đầu ra. Thời gian chờ giảm là kết quả vận hành cần dữ liệu sau áp dụng. Tỷ lệ sai cấp còn có thể bị ảnh hưởng bởi kênh ngoài giải pháp, dữ liệu hoặc việc sử dụng; cần giữ phạm vi và kiểm tra nguyên nhân thay vì quy toàn bộ kết quả cho một tính năng.

## 10. Bài thực hành: danh sách đang lẫn cấp

### Đề bài

Dùng nguyên quy tắc cùng định nghĩa ở mục 6, 9. Các thẻ dưới đây là dữ liệu giả lập, chưa phải mọi thẻ đều là yêu cầu được xác nhận:

| Mã thẻ | Nội dung |
|---|---|
| A | Giảm chờ của phiếu đủ điều kiện trong phạm vi thử nghiệm, giữ đúng thẩm quyền. Chưa chốt mức và kỳ đo. |
| B | Tổ chức có khả năng kiểm soát điều kiện đầu vào trước khi đưa phiếu vào hàng duyệt. |
| C | Phần mềm cung cấp kiểm tra đầu vào và phản hồi lý do cần sửa/bổ sung. |
| D | Số tiền không phải số nguyên dương phải bị báo không hợp lệ trước các bước tiếp và chưa phân cấp. |
| E | Số tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp. |
| F | Tổ chức có khả năng phân công và theo dõi việc xử lý theo thẩm quyền. |
| G | Phần mềm phân cấp theo ngưỡng khi phiếu đủ điều kiện. |
| H | Phiếu đúng 20.000.000 đồng, đủ chứng từ đến giám đốc. |
| I | Phần mềm ghi và tra cứu dữ liệu hàng chờ cùng lần phân đầu. |
| J | Ghi nhận thời điểm giao và bắt đầu xem xét đúng ý nghĩa, liên kết mã phiếu, giữ lần phân đầu. |
| K | “Ứng dụng tự duyệt mọi khoản chi.” Chưa làm rõ là phân công hay tự chấp thuận, chưa có thẩm quyền cho tự chấp thuận. |
| L | Dùng công nghệ cơ sở dữ liệu X vì một thành viên quen dùng. Chưa có quyết định ràng buộc hoặc phân tích phương án. |

Nhóm định phát hành đầu tiên gồm C, D, G, H và I; để E cùng J sang sau vì “đó là chi tiết nhỏ”. Chưa có cách thay thế đã được chứng minh để giữ điều kiện chứng từ hoặc dữ liệu theo dõi trong phạm vi mới.

Thực hiện:

1. Phân loại A–L, nhận diện điều chưa đủ rõ hoặc không thuộc đúng bốn cấp nếu chưa có căn cứ.
2. Lập bản đồ liên kết từ A qua B/F đến các tính năng và yêu cầu; chỉ ra quan hệ có thể dùng chung.
3. Nêu những điều A còn cần để thành mục tiêu đánh giá được; không tự điền thành cam kết.
4. Đánh giá phạm vi phát hành đề xuất, giải thích E và J có thực sự là phần tùy ý vì ở cấp chi tiết không.
5. Viết hai tiêu chí chấp nhận cho C/G và một câu hỏi về năng lực ngoài phần mềm.
6. Đề xuất cách đổi tên, làm rõ K và xử lý L.
7. Giải thích vì sao hoàn thành mọi thẻ được chọn chưa chứng minh thời gian chờ đã giảm.

Hãy tự phân loại và nối trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Phân loại**

A là mục tiêu hướng kết quả, còn thiếu mức/phạm vi chi tiết/kỳ và trách nhiệm. B, F là năng lực nghiệp vụ. C, G, I là các tính năng giải pháp. D, E, H, J là yêu cầu chi tiết; E đồng thời thể hiện quy tắc đầu vào cần thực thi, không vì có ít chữ mà ít quan trọng.

K là tên/đề xuất mơ hồ và có thể vượt phạm vi; cần làm rõ trước khi đưa vào cấu trúc. L là lựa chọn thiết kế đề xuất chưa có căn cứ làm ràng buộc, không phải mục tiêu hoặc năng lực nghiệp vụ.

**2. Liên kết gợi ý**

A được hỗ trợ bởi B và F, cùng năng lực theo dõi/cải thiện có thể cần nêu rõ hơn. B liên kết C; C dẫn D, E. F liên kết G và I; G dẫn H cùng quy tắc đầy đủ dưới/từ 20 triệu, không chỉ một ca đúng ngưỡng. I dẫn J và các yêu cầu cung cấp chỉ số cần được làm rõ.

E là điều kiện trước khi G được phép phân cấp nên liên kết cả C và phụ thuộc của G. J hỗ trợ kiểm tra phân cấp lẫn theo dõi hàng chờ. Không cần nhân bản E/J thành các bản nội dung khác nhau cho từng cha.

H là một trường hợp quan trọng nhưng chưa thay thế quy tắc R03 đầy đủ. Cần giữ cả điều kiện đủ, dưới ngưỡng và từ ngưỡng trong đặc tả cùng kiểm tra.

**3. Làm rõ A**

Xác định đơn vị/loại phiếu, mốc chờ, mức nền và nguồn, mức mong muốn, kỳ thử, người có quyền xác nhận mục tiêu, người đo cùng điều kiện bảo vệ. Nếu có mục tiêu tổng thời gian người đề nghị, cần thêm nguồn cho chuẩn bị/bổ sung, không chỉ hàng đợi duyệt.

Có thể đề xuất con số để thảo luận, nhưng chưa ghi như đã được chấp thuận. Cũng cần kiểm tra năng lực xử lý và giả định về nguyên nhân chờ trước cam kết.

**4. Phạm vi phát hành chưa trọn**

Bỏ E làm luồng mới có nguy cơ phân phiếu thiếu chứng từ, trái điều kiện bắt buộc. Không thể coi G hoàn thành trong vận hành mà chưa giữ điều kiện trước. Cần đưa E vào luồng phát hành hoặc có phương án thay thế đáp ứng được xác nhận; dữ kiện bài chưa có phương án đó.

I được chọn nhưng bỏ J khi chưa có dữ liệu thay thế làm tính năng theo dõi thiếu căn cứ. Cần xác định dữ liệu tối thiểu đúng nghĩa, nguồn và cách tính. Có thể thu hẹp hình thức hiển thị hoặc phân giai đoạn phần nâng cao, nhưng không tự tuyên bố đã có chỉ số đúng nếu các mốc chưa được ghi.

Cấp phân rã không xác định mức bắt buộc. Một chi tiết có thể quyết định toàn bộ tính đúng của luồng.

**5. Tiêu chí cùng câu hỏi ngoài phần mềm**

Tiêu chí C: với số tiền nguyên dương 25 triệu nhưng thiếu chứng từ, trả bổ sung và chưa phát sinh phân công. Tiêu chí G: với phiếu đủ chứng từ đúng 20 triệu, phân giám đốc; bộ kiểm tra đầy đủ còn phải có dưới ngưỡng và đầu vào không hợp lệ.

Câu hỏi năng lực: ai được giao theo dõi hàng chờ, phản ứng khi chậm và xử lý câu hỏi về chứng từ; họ có đủ nguồn cùng thời gian không? Một báo cáo hoặc điều kiện phần mềm không tự giao trách nhiệm cho người vận hành.

**6. K và L**

K nên được làm rõ theo phạm vi, chẳng hạn “tiếp nhận, kiểm tra và tự động phân công cấp duyệt”; ghi rõ người có thẩm quyền xem xét, không tự chấp thuận khoản chi trong dữ kiện này. Nếu người đề xuất muốn tự chấp thuận, đó là thay đổi cần được phân tích và xác nhận đúng thẩm quyền, chưa phải yêu cầu hợp lệ của bài.

L cần quay về câu hỏi thiết kế: ràng buộc thật là gì, phương án nào đáp ứng, ai được quyền quyết định và bằng chứng nào hỗ trợ? Sự quen dùng là một thông tin về năng lực thực hiện, chưa đủ tự làm mọi phương án khác bị loại.

**7. Kết quả phải được đo sau sử dụng**

Hoàn thành thẻ cung cấp bằng chứng hành vi/đầu ra trong phạm vi đã kiểm tra. Thời gian chờ còn phụ thuộc áp dụng, tải, lịch và khả năng xử lý của cấp duyệt. Cần cùng định nghĩa, mức nền, kỳ đo, số phiếu, việc đang chờ và những thay đổi khác để đánh giá.

Phân cấp đạt mục đích khi người đọc đi được từ mục tiêu xuống hành vi cần thực hiện, rồi quay lại giải thích đóng góp cùng giới hạn. Nó giúp giảm việc không có lý do và phát hiện điều kiện bị bỏ, đồng thời giữ cho một phạm vi nhỏ vẫn có ý nghĩa trong vận hành.