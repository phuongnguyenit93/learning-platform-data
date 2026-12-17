# Dùng prototype, thử nghiệm hoặc proof of concept để giảm bất định

## 1. Mục tiêu và nguyên tắc cốt lõi

Sau bài này, bạn có thể:

- chỉ ra điều chưa biết nào có thể làm một phương án không còn phù hợp;
- chọn prototype, proof of concept hoặc một thử nghiệm vận hành theo câu hỏi cần trả lời;
- viết giả thuyết, phạm vi, tiêu chí và bằng chứng trước khi thử;
- dùng dữ liệu biên, dữ liệu thiếu và chuỗi gửi trùng để phân biệt các cơ chế;
- đọc kết quả với đúng mức chắc chắn, không biến demo thành bằng chứng triển khai toàn diện;
- cập nhật phương án, yêu cầu và bước tiếp theo từ điều đã học được.

Mục đích của một thử nghiệm khám phá là hỗ trợ một quyết định cụ thể bằng bằng chứng mới. Một màn hình đẹp chưa chứng minh người dùng hiểu việc cần làm. Một phép gọi API thành công chưa chứng minh nguồn dữ liệu đủ. Một POC chạy đúng bộ ca chưa chứng minh giảm thời gian chờ trong vận hành.

Bắt đầu bằng câu hỏi “Nếu điều gì sai thì phương án này phải đổi hoặc dừng?”, sau đó tạo vật mẫu hoặc phép thử đủ để trả lời. Không bắt đầu bằng “Làm một prototype cho có” rồi mới tìm điều để đo.

Tất cả tình huống, kế hoạch, tiêu chí minh họa và kết quả ví dụ trong bài là giả lập hoặc đề xuất. Bài không ghi nhận một buổi nghiên cứu người dùng, một lần chạy engine hoặc pilot thực tế. Các kết quả mong đợi được suy từ dữ kiện học tập; dự án thật cần người có phạm vi phù hợp xác nhận trước khi dùng để chấp nhận phương án.

## 2. Phân biệt vật mẫu, phép thử và mức kết luận

### 2.1. Chọn theo câu hỏi thay vì theo tên gọi

| Hình thức | Câu hỏi thường phù hợp | Cách tạo bằng chứng | Chưa tự chứng minh |
|---|---|---|---|
| Prototype giao diện hoặc dịch vụ | người dùng hiểu, tìm và thực hiện được bước cần thiết không? | quan sát làm nhiệm vụ trên bản mô phỏng; có thể dùng giấy hoặc tương tác |
| Prototype theo một lát chức năng | yêu cầu và tương tác giữa các lớp đã được hiểu đúng chưa? | thực hiện một phần hành vi có giới hạn và xem phản hồi |
| Proof of concept — POC | một cơ chế, thiết kế hoặc tích hợp có thực hiện được trong điều kiện xác định không? | chạy phần cần chứng minh, đối chiếu đầu vào/đầu ra và các ràng buộc liên quan |
| Thử nghiệm quy trình | cách phân công, bàn giao hoặc kiểm tra có hoạt động như giả thuyết không? | diễn tập hoặc thử phạm vi nhỏ, giữ dấu vết từng bước |
| Pilot vận hành giới hạn | phương án được dùng trong bối cảnh gần hoặc đúng vận hành có thực hiện và theo dõi được không? | phạm vi người, hồ sơ, thời gian và hỗ trợ xác định, đo hành vi thực tế |
| Thử nghiệm so sánh | cách A và B khác nhau về một kết quả nào trong điều kiện xét? | cùng nhiệm vụ/tiêu chí, kiểm soát khác biệt bối cảnh và phân tích giới hạn |

“Thử nghiệm” là hoạt động; prototype hoặc POC có thể là phương tiện của hoạt động đó. Các hình thức có thể chồng lấn và không bắt buộc đi theo một chuỗi cứng. Một prototype có mã cũng có thể giúp kiểm tra tích hợp; hãy ghi phần nào chạy thật, phần nào được mô phỏng và câu hỏi nào chưa được xét.

Trong thuật ngữ IIBA, prototype là mô phỏng một phần giải pháp để làm rõ hoặc kiểm tra yêu cầu; POC tập trung chứng minh thiết kế mà không nhất thiết tái hiện toàn bộ vẻ ngoài và quy trình cuối. Xem [IIBA BABOK glossary](https://production.iiba.org/career-resources/a-business-analysis-professionals-foundation-for-success/babok/glossary/).

### 2.2. Độ giống thật phải phù hợp với bất định

Không cần xây toàn bộ giao diện để biết người dùng có phân biệt “trả bổ sung” và “từ chối” hay không. Nhưng một hình chụp giao diện không kiểm tra được việc API có bỏ qua điều kiện chứng từ.

Prototype có thể từ bản phác thảo đến bản có tương tác. Chọn mức đủ thực tế cho câu hỏi; công sức làm giống thật chỉ có ích khi giúp thu bằng chứng cần thiết. Hướng dẫn [GOV.UK — Making prototypes](https://www.gov.uk/service-manual/design/making-prototypes) cũng phân biệt các mức vật mẫu và lưu ý mã prototype không mặc nhiên đạt yêu cầu của dịch vụ vận hành.

Nếu dự định phát triển tiếp từ mã thử, cần đánh giá phần còn thiếu về chất lượng, dữ liệu, hỗ trợ và khả năng triển khai. Không coi một bản được demo là đã sẵn sàng dùng thật. Ngược lại, không phải mọi vật mẫu đều bắt buộc phải vứt bỏ; quyết định tái sử dụng cần căn cứ vào phần đã làm và tiêu chuẩn của hệ thống đích.

## 3. Lập bản đồ bất định cho một phương án

### 3.1. Tách nhu cầu khỏi giả định về cách làm

Giả sử nhóm đang xem hướng cấu hình công cụ hiện có hoặc bổ sung một thành phần quyết định cho tiếp nhận phiếu. Nhu cầu là xử lý đúng điều kiện và nhìn được nơi chờ. Những khẳng định sau vẫn cần bằng chứng:

| Mã | Giả định cần kiểm tra | Nếu sai, ảnh hưởng gì? | Phép thử phù hợp ban đầu |
|---|---|---|---|
| H1 | người nộp hiểu thông báo và biết cách bổ sung | thiết kế tương tác/nội dung phải đổi | prototype có nhiệm vụ thực hiện |
| H2 | cơ chế kiểm tra giữ đúng tiền → chứng từ → cấp | phương án không đáp ứng quy tắc bắt buộc | POC logic và đầu ra |
| H3 | nguồn có trạng thái chứng từ đã xác minh đủ | cần thêm bước hoặc nguồn xác minh | khảo sát hợp đồng/dữ liệu và POC adapter |
| H4 | mọi kênh gửi đều đi qua kiểm tra | có luồng bỏ qua điều kiện tiếp nhận | thử tích hợp từng kênh trong phạm vi |
| H5 | log đủ mốc chờ và cấp lần đầu | chưa đo được giá trị và lỗi định tuyến | diễn tập hoặc pilot có đối soát log |
| H6 | cách làm mới giúp giảm chờ | lợi ích kỳ vọng có thể không xảy ra | dữ liệu vận hành trước/sau hoặc thiết kế đánh giá phù hợp |

H1 đạt không làm H2 đạt. H2 đạt trong môi trường cô lập không làm H4 đạt. Một lần chạy nhanh không làm H6 đạt nếu phần chờ chủ yếu nằm ở phân công người xử lý.

### 3.2. Ưu tiên phần quyết định phương án có đáng đi tiếp không

Xem mức ảnh hưởng nếu giả định sai, độ thiếu bằng chứng hiện tại, chi phí kiểm tra và quyết định đang chờ. Một dữ kiện nguồn chưa rõ có thể cần làm sáng tỏ trước khi xây POC; nếu không có trạng thái chứng từ đáng tin thì phần logic chọn cấp chưa đủ đầu vào.

Không cần chấm điểm rủi ro bằng số khi chưa có thang được thống nhất. Có thể ghi “quan trọng để đi tiếp”, “cần làm rõ sớm” hoặc “có thể xét sau”, kèm lý do và người xác nhận.

Ưu tiên cũng có thể thay đổi sau một phép thử. Nếu POC phát hiện hệ thống không giữ cấp lần đầu, câu hỏi tiếp theo có thể là cách bổ sung log, thay vì tiếp tục làm đẹp prototype.

## 4. Dữ kiện và kết quả chuẩn cho tình huống phiếu

### 4.1. Quy tắc hiện hành của dữ liệu giả lập

1. Trước tiên kiểm tra số tiền là số nguyên dương, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung trước khi chọn cấp duyệt.
3. Chỉ với tiền hợp lệ và đủ chứng từ: trưởng bộ phận duyệt dưới `20000000` đồng, giám đốc duyệt từ `20000000` đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đúng `20000000` thuộc giám đốc. Không làm tròn số thập phân để chuyển phiếu sai thành hợp lệ. Chọn cấp chưa đồng nghĩa phê duyệt cuối cùng, gán người cụ thể hoặc thanh toán.

Bài đề xuất thêm trạng thái chứng từ chưa biết: cần xác minh và chưa chọn cấp. `FULL` nghĩa đã xác minh đủ; `MISSING` nghĩa đã xác định thiếu; `UNKNOWN`, `null` hoặc mã không được hiểu chưa tạo đủ căn cứ cho `FULL`. Phần xử lý dữ liệu chưa biết phải được xác nhận khi dùng trong dự án thật.

### 4.2. Hợp đồng kết quả đề xuất

```text
code: INVALID_AMOUNT / DOCS_MISSING / DOCS_UNKNOWN / ROUTABLE
nextAction: FIX_AMOUNT / RETURN_FOR_DOCS / VERIFY_DOCS / ROUTE
targetLevel: null / DEPARTMENT_HEAD / DIRECTOR
ruleVersion:
```

Mã trường chỉ là thiết kế minh họa. Với phiếu không được định tuyến, `targetLevel` là `null` có chủ ý. Kết quả đánh giá kỹ thuật thất bại cần được ghi riêng, không giả làm phiếu `INVALID_AMOUNT`.

Nếu mô hình trả `DOCS_MISSING` nhưng vẫn có `targetLevel = DIRECTOR`, kết quả chưa đúng dù câu thông báo trông hợp lý. Cần đối chiếu cả mã, hành động, cấp và việc có tạo tác vụ nếu hành vi đó thuộc phạm vi thử.

## 5. Viết thẻ thử nghiệm trước khi tạo vật mẫu

### 5.1. Mẫu thẻ

```text
experimentId, phương án, phiên bản:
Quyết định cần được hỗ trợ:
Giả thuyết/câu hỏi:
Vì sao điều này quan trọng:
Phương pháp, phần chạy thật và phần mô phỏng:
Người/dữ liệu/kênh/môi trường được xét:
Điều kiện ban đầu và các yếu tố giữ cố định:
Nhiệm vụ hoặc bộ ca:
Kết quả mong đợi, nguồn/người xác nhận:
Cách đo và bằng chứng cần giữ:
Tiêu chí tiếp tục / sửa / dừng / chưa đủ kết luận:
Giới hạn thời gian và nguồn lực đã thống nhất:
Vai trò thực hiện, rà soát và quyết định tiếp:
Giới hạn suy rộng và phần chưa được kiểm tra:
```

Thẻ giúp tránh thay mục tiêu sau khi thấy kết quả. Nếu phải đổi tiêu chí vì phát hiện yêu cầu mới, giữ lý do và phiên bản; không viết lại như thể tiêu chí mới đã có từ đầu.

### 5.2. Tiêu chí học tập khác mục tiêu sản xuất

Trong POC, có thể yêu cầu tất cả ca bắt buộc về tiền, chứng từ và ngưỡng phải khớp chuẩn. Đó là tiêu chí chức năng của bộ ca hữu hạn, chưa phải cam kết “không bao giờ sai” trong mọi đầu vào.

Với prototype, cần ghi điều gì được coi là hoàn thành nhiệm vụ, có được hỗ trợ không, thế nào là hiểu đúng và quan sát nào buộc sửa thiết kế. “Người dùng thích” chưa đủ cho ca cần bổ sung chứng từ đúng cách.

Với pilot, cần phạm vi, dữ liệu nền và mốc đo. Không tự gán số người, lưu lượng, độ trễ, phần trăm giảm chờ hoặc ngân sách làm chuẩn ngành. Các số dùng minh họa trong bài không thay cho yêu cầu thực tế đã được người sở hữu xác nhận.

### 5.3. Bằng chứng làm giả thuyết yếu đi vẫn có giá trị

Một phép thử có thể cho thấy phương án cần thêm thành phần, chưa đủ dữ liệu hoặc nên dừng hướng đó. Đây là kết quả học được, không phải lý do che quan sát hoặc chỉ chọn ca dễ.

“Không chạy được vì môi trường chưa cấp quyền” chưa chứng minh cơ chế không thể thực hiện. Ghi thử nghiệm bị chặn và điều kiện còn thiếu. “Chạy đúng trực tiếp nhưng sai qua API” lại là bằng chứng cụ thể về phạm vi tích hợp cần xử lý.

## 6. Thiết kế prototype cho câu hỏi người dùng

### 6.1. Câu hỏi H1 và phạm vi

**EXP-UX-01, kế hoạch giả lập:** người nộp và người tiếp nhận có hiểu khác biệt giữa sửa số tiền, bổ sung chứng từ và phiếu đã vào hàng đợi duyệt không?

Tạo các màn hình hoặc trạng thái mô phỏng:

- phiếu tiền lẻ bị chặn và yêu cầu sửa dữ liệu;
- phiếu tiền hợp lệ thiếu chứng từ, có hướng dẫn bổ sung;
- phiếu đủ điều kiện có cấp đích và trạng thái chờ;
- phiếu chứng từ chưa xác minh, chưa được chọn cấp.

Các kết quả quy tắc được cài sẵn để tập trung vào cách hiểu và thao tác. Điều này phải được ghi rõ trong thẻ: prototype chưa chứng minh hệ thống kiểm tra số nguyên hoặc chặn API. Nếu người điều phối chuyển màn hình thủ công, giữ dấu vết can thiệp để không nhầm đó là xử lý tự động.

### 6.2. Giao nhiệm vụ trung lập

Nhiệm vụ ví dụ:

> “Bạn gửi phiếu 12 triệu và nhận được trạng thái này vì còn thiếu chứng từ. Hãy cho biết phiếu đang ở đâu và thực hiện bước bạn cho là cần thiết tiếp theo.”

Không mở đầu bằng “Hãy bấm nút bổ sung ở bên phải”, vì nó đã cung cấp đáp án. Câu hỏi sau thao tác có thể là: “Bạn nghĩ cấp duyệt đã nhận phiếu chưa? Điều gì làm bạn hiểu như vậy?”.

Với tiền lẻ, cho người tham gia một dữ kiện cố định `12500000.50`, yêu cầu họ xử lý trạng thái được hiển thị. Nếu prototype cho làm tròn để tiếp tục, đó là thiết kế lệch yêu cầu; người nghiên cứu không được hợp thức hóa chỉ vì người thử thấy thuận tiện.

### 6.3. Chọn người và ghi quan sát

Cần người có bối cảnh phù hợp với câu hỏi: người nộp phiếu, người tiếp nhận hoặc người xử lý có nhiệm vụ khác nhau. Một chuyên gia nội bộ thuộc lòng thiết kế không thay thế hoàn toàn người thực hiện nhiệm vụ chưa quen.

Ghi theo từng nhiệm vụ:

| Nội dung | Cách ghi đề xuất |
|---|---|
| Phiên bản | prototype, nội dung và kịch bản nào? |
| Kết quả | hoàn thành không hỗ trợ / có hỗ trợ / không hoàn thành |
| Cách hiểu | người tham gia nghĩ phiếu đã được gửi duyệt hay còn bổ sung? |
| Hành vi | bước đã làm, nơi dừng, thao tác quay lại |
| Can thiệp | câu nhắc, hướng dẫn hoặc chuyển màn hình của người điều phối |
| Lý do/giải thích | lời người tham gia, tách khỏi diễn giải của nhóm |
| Vấn đề thiết kế | vị trí, mức ảnh hưởng và giả thuyết cần sửa |

Nếu thử hai biến thể, giữ nhiệm vụ và điều kiện tương đương, xem ảnh hưởng của việc đã học ở lần trước. Có thể đổi thứ tự giữa người tham gia hoặc dùng nhóm khác phù hợp; chọn cách theo mục tiêu và ghi giới hạn. Không so một bản được hướng dẫn kỹ với một bản hoàn toàn không được giúp rồi kết luận thiết kế nào tốt hơn.

### 6.4. Đọc kết quả prototype đúng mức

Ví dụ kết quả **hoàn toàn giả lập**: năm người làm nhiệm vụ bổ sung, bốn người hoàn thành không được nhắc, một người chỉ hoàn thành sau khi điều phối viên chỉ vị trí. Có thể báo “4/5 hoàn thành không hỗ trợ trong vòng này”, đồng thời ghi vấn đề của người còn lại.

Không gọi đó là “độ chính xác nghiệp vụ 80%” hoặc dự báo tỷ lệ hoàn thành của mọi người dùng. Mẫu nhỏ có chủ đích giúp tìm vấn đề và sửa thiết kế; chưa tự tạo bằng chứng thống kê đại diện. Cũng chưa chứng minh kiểm tra chứng từ hay tích hợp hoạt động thật.

## 7. Thiết kế POC cho logic và hợp đồng đầu ra

### 7.1. Câu hỏi H2 và quyết định cần hỗ trợ

**EXP-LOGIC-01, kế hoạch giả lập:** cơ chế ứng viên có thể thực hiện đúng điều kiện tiếp nhận và cấp duyệt trên dữ liệu đã chuẩn hóa, đồng thời trả kết quả đủ để ứng dụng không định tuyến phiếu bị chặn không?

Quyết định tiếp theo là giữ hướng kỹ thuật để khảo sát sâu hơn, sửa thiết kế hoặc loại biến thể chưa đáp ứng. POC này chưa dùng để thay chính sách ngưỡng hay cho phép triển khai thật.

Phạm vi tối thiểu:

- nhận số tiền theo đồng và trạng thái chứng từ;
- thực hiện điều kiện theo đúng thứ tự;
- trả đầy đủ hợp đồng kết quả;
- giữ thông tin lỗi kỹ thuật riêng;
- ghi phiên bản và dữ liệu thực được đánh giá.

Không cần xây toàn bộ luồng hồ sơ để kiểm tra logic trực tiếp. Nhưng phải ghi phần bị loại khỏi phạm vi: xác minh chứng từ thật, dữ liệu từ hệ thống nguồn, người xử lý, log hàng đợi và hành động tích hợp. Nếu thử thêm những phần đó, mở rõ phạm vi và thu bằng chứng tương ứng.

### 7.2. Bộ ca có khả năng làm lộ lỗi

Bảng dưới là kết quả mong đợi đề xuất từ dữ kiện bài. C05 dùng hợp đồng chỉ nhận số, không tự chuyển chuỗi. C08 dùng cách xử lý chưa biết đã đề xuất ở mục 4, cần được xác nhận trong dự án thật.

| Ca | `amount` | `docsStatus` | `code` | `nextAction` | `targetLevel` |
|---|---|---|---|---|---|
| C01 | `0` | `FULL` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C02 | `-100` | `MISSING` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C03 | `12500000.50` | `FULL` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C04 | `null` | `FULL` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C05 | chuỗi `"20000000"` | `FULL` | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| C06 | `12000000` | `MISSING` | `DOCS_MISSING` | `RETURN_FOR_DOCS` | `null` |
| C07 | `20000000` | `MISSING` | `DOCS_MISSING` | `RETURN_FOR_DOCS` | `null` |
| C08 | `25000000` | `UNKNOWN` | `DOCS_UNKNOWN` | `VERIFY_DOCS` | `null` |
| C09 | `19999999` | `FULL` | `ROUTABLE` | `ROUTE` | `DEPARTMENT_HEAD` |
| C10 | `20000000` | `FULL` | `ROUTABLE` | `ROUTE` | `DIRECTOR` |
| C11 | `20000001` | `FULL` | `ROUTABLE` | `ROUTE` | `DIRECTOR` |
| C12 | `1` | `FULL` | `ROUTABLE` | `ROUTE` | `DEPARTMENT_HEAD` |

C02 phân biệt thứ tự kiểm tra: sai tiền phải được xử lý trước, không dùng chứng từ thiếu để bỏ qua lỗi tiền. C07 phân biệt việc đúng ngưỡng với việc được phép chọn cấp: thiếu chứng từ thì chưa chọn giám đốc. C09–C11 phân biệt toán tử ở đúng ngưỡng.

Thêm ca cho trường vắng, mã chứng từ lạ, đơn vị và giới hạn số nếu chúng thuộc hợp đồng. Không coi mười hai ca là phủ mọi miền đầu vào chỉ vì các ca bắt buộc đã có.

### 7.3. Chốt cách so sánh trước khi xem actual

Với mỗi ca, so:

1. đánh giá có hoàn tất hợp lệ hay lỗi kỹ thuật;
2. trường bắt buộc có mặt và đúng kiểu;
3. mã kết quả, hành động và cấp đúng toàn bộ;
4. chẩn đoán hoặc vi phạm hit policy, nếu có;
5. hành động phía ứng dụng, nếu phần tích hợp thuộc phạm vi thử.

Không dùng khác biệt tên hiển thị thay cho so mã hợp đồng. Không bỏ qua `targetLevel` ở các ca bị chặn. Không xem kết quả `null` do engine lỗi như một cấp rỗng nghiệp vụ hợp lệ.

Nếu cơ chế dùng bảng hit policy `U`, cần duy nhất một dòng khớp. Hai dòng khớp cùng trả một cấp chưa đủ chứng minh cấu trúc đúng. Nếu lớp bọc tùy ý lấy dòng đầu, nó có thể che lỗi mô hình.

### 7.4. Bằng chứng và tính tái hiện

Mẫu ghi cho mỗi lần chạy:

```text
experimentId, runId, caseId
phiên bản mô hình, quy tắc, phụ thuộc
engine/thành phần và phiên bản
môi trường, cấu hình, adapter hoặc hàm mô phỏng
đầu vào thực gửi và ảnh chụp bối cảnh
kết quả mong đợi, nguồn và phiên bản chuẩn
đầu ra nguyên bản, trạng thái đánh giá, chẩn đoán
chênh lệch theo trường và trace cần thiết
hành động phát sinh/không phát sinh nếu thuộc phạm vi
kết luận, phần còn chưa biết
```

Có thể dùng thực thi thủ công hoặc tự động hóa phù hợp. Điều cần giữ là người khác biết ca nào đã chạy trên bản nào và thấy được đầu ra thực, không chỉ ảnh màu xanh “passed”.

Mỗi ca độc lập phải có trạng thái ban đầu phù hợp. Nếu một ca trước đã đặt `targetLevel`, ca sau thiếu chứng từ không được giữ lại cấp đó vì bộ chạy không xóa dữ liệu. Chuỗi cần trạng thái như hoàn tiền và sự kiện API phải được đặc tả theo thứ tự riêng.

### 7.5. Kết quả POC làm thay đổi phương án thế nào?

Một ví dụ **giả lập**: mười một ca khớp, C07 lại trả `ROUTABLE`, `ROUTE`, `DIRECTOR`. Không kết luận “gần 92% nên đủ tốt” nếu tiêu chí đã đặt là mọi ca bắt buộc phải đúng. Ca còn sai vi phạm điều kiện chứng từ và có thể tạo công việc không được phép.

Kết luận phù hợp là hướng đã có bằng chứng ở mười một ca, nhưng biến thể hiện tại chưa đạt điều kiện đi tiếp đã đặt. Cần tìm nguyên nhân, sửa và chạy lại phần bị ảnh hưởng. Nguyên nhân có thể là logic nhánh giám đốc, dữ liệu gửi sai hoặc bộ chạy dùng bản cũ; chưa được gán lỗi cho engine chỉ từ nhãn đầu ra.

Nếu cơ chế thật sự không hỗ trợ điều kiện cần thiết, có thể thêm bước bù, thay thành phần hoặc loại biến thể. Ghi lại phương án mới cùng chi phí và phụ thuộc; không tiếp tục gọi nó là “chỉ cấu hình” nếu đã cần một dịch vụ bổ sung.

## 8. POC dữ liệu và tích hợp: dùng nguồn thật tới đâu?

### 8.1. Câu hỏi H3 và H4

Hai phép thử khác nhau:

- **Nguồn dữ liệu:** có thể tạo số tiền và trạng thái chứng từ đúng nghĩa cho quyết định không?
- **Tích hợp:** mọi kênh trong phạm vi có áp dụng kết quả và chặn hành động khi chưa đủ điều kiện không?

Nguồn trả một trường `documentsUploaded = true` chưa chứng minh chứng từ đầy đủ. Một API phản hồi HTTP thành công chưa cho biết hồ sơ đã vào đúng hàng đợi. Tiêu chí phải xét dữ liệu và hành vi nghiệp vụ, không chỉ trạng thái giao tiếp.

### 8.2. Ví dụ chuẩn hóa tiền có đơn vị

Giả định bổ sung để thử adapter: một nguồn giả lập gửi cặp `amountValue`, `unit`, trong đó `THOUSAND_VND` nghĩa nghìn đồng. Quy tắc nghiệp vụ vẫn yêu cầu số tiền nguyên dương theo đồng; mã đơn vị này là hợp đồng giả lập của bài.

| Dữ liệu nguồn | Giá trị chuẩn hóa | Kết quả cần kiểm tra |
|---|---:|---|
| `20000`, `THOUSAND_VND` | `20000000` | nếu chứng từ đủ thì giám đốc |
| `19999.999`, `THOUSAND_VND` | `19999999` | nếu chứng từ đủ thì trưởng bộ phận |
| `20000.0005`, `THOUSAND_VND` | `20000000.5` | không nguyên đồng, chặn trước chọn cấp |
| `20000`, đơn vị vắng | chưa xác định | không đoán đơn vị, chưa chọn cấp |

Hợp đồng adapter trong ví dụ cho phép phần lẻ ở đơn vị nghìn nếu chuyển chính xác thành nguyên đồng. Nếu nguồn chỉ cho số nguyên nghìn đồng, khả năng biểu diễn khác đi và cần phân tích riêng. Không tự làm tròn `20000000.5` thành một số nguyên.

Giữ cả dữ liệu thô và số đã chuẩn hóa trong bằng chứng. Một số bị nhân dư vẫn có thể trả giám đốc, nên chỉ nhìn cấp đúng không chứng minh chuyển đơn vị đúng.

### 8.3. Phần mô phỏng tạo giới hạn nào?

| Cách thiết lập | Có thể học điều gì? | Điều cần thử thêm |
|---|---|---|
| tự điền sẵn `FULL` | logic xử lý một trạng thái đã đủ | ai xác minh, nguồn có thực sự cung cấp được không |
| API nguồn mô phỏng trả đúng mẫu | hợp đồng phía nhận với mẫu đã định | kiểu, mã, độ đầy đủ và lỗi của nguồn triển khai |
| gọi quyết định trực tiếp | kết quả của cơ chế quyết định | form/API có gọi đúng và dùng kết quả đúng không |
| bỏ qua danh mục người nhận | chọn đúng cấp | ánh xạ vai trò sang người giữ vị trí và quyền xem hồ sơ |
| dùng dữ liệu nhỏ trong máy thử | hành vi trên tập đó | hiệu năng, lỗi đồng thời, vận hành theo yêu cầu thật |

Không cần loại bỏ mọi mô phỏng ngay. Hãy dùng nó có chủ đích để cô lập câu hỏi, rồi chỉ ra quyết định nào chưa đủ bằng chứng. Một POC không phải thất bại chỉ vì có mock; vấn đề là kết luận vượt quá phần đã chạy thật.

### 8.4. Thử hành động ở ranh giới hệ thống

Trong môi trường thử đã xác định, gửi ca thiếu chứng từ và kiểm tra không tạo tác vụ duyệt; gửi ca đủ điều kiện đúng 20 triệu và kiểm tra cấp giám đốc. Lặp qua các kênh thực tế thuộc phạm vi như form, API hoặc nhập hàng loạt nếu chúng tồn tại.

Kiểm tra thêm hành vi khi quyết định không đánh giá được hoặc nguồn chứng từ chưa sẵn sàng. Không để lỗi kỹ thuật tự đi vào nhánh cấp mặc định. Hành động phục hồi, thử lại hoặc chuyển xác minh cần hợp đồng rõ, tránh tạo tác vụ lặp.

Nếu chỉ gọi thẳng cơ chế quyết định, ghi rằng hành vi tích hợp chưa được kiểm tra. Nếu thử trong môi trường cô lập, không cần gọi dịch vụ sản xuất hoặc phát sinh phê duyệt thật để chứng minh một câu hỏi logic.

## 9. Thử nghiệm chuỗi có trạng thái

### 9.1. Hoàn tiền và yêu cầu gửi trùng

Dữ kiện giả lập độc lập với phiếu duyệt: đơn hàng `900000` đồng, hai lần hoàn gốc R1 `300000`, R2 `200000`, yêu cầu R2 gửi lại với cùng mã. Giả định R1 và R2 là hai khoản riêng đã được ghi nhận thành công, không có giao dịch khác trong phạm vi đối soát.

Giả thuyết cần kiểm tra: cơ chế dùng khóa yêu cầu và trạng thái đã xử lý để không tạo lần hoàn thứ ba khi R2 gửi lại.

| Bước | Bản tin | Số dư mong đợi | Bằng chứng khác cần xem |
|---|---|---:|---|
| 1 | R1 `300000` | `600000` | đúng một lần ghi nhận R1 |
| 2 | R2 `200000` | `400000` | đúng một lần ghi nhận R2 |
| 3 | bản gửi lại R2 `200000` | vẫn `400000` | nhận diện trùng, không thêm giao dịch hoàn |

Nếu chỉ đối chiếu số dư cuối, có thể bỏ sót hệ thống đã trừ lặp rồi điều chỉnh lại hoặc gửi thông báo hai lần. Tiêu chí cần xác định tác động nào phải xảy ra đúng một lần và cách kiểm tra.

Hai yêu cầu cùng tiền chưa đủ chứng minh trùng; dùng khóa theo hợp đồng, phạm vi đơn hàng và trạng thái. Cần thử thêm gửi lại khi phản hồi bị mất, hai bản đến gần đồng thời hoặc lịch sử chưa tải được nếu những điều đó quyết định khả thi của phương án.

POC một Boolean `duplicate = true` chỉ chứng minh xử lý nhánh với cờ đã có. Nó chưa chứng minh tạo cờ đúng hoặc tính nguyên tử khi nhận đồng thời. Phần chống lặp thật phải được hệ thống thực thi bảo đảm, không chỉ bằng biểu thức phân loại.

### 9.2. Sự kiện giao hàng đến sai thứ tự, trùng hoặc chưa nhận

Đối soát theo cặp mã vận đơn và mã sự kiện. Giả định bổ sung: nguồn có danh sách kỳ vọng cho WB001 là E1, E2, E3, với thứ tự nghiệp vụ tương ứng 1, 2, 3. Thực nhận E1, E3, gửi lại E3 rồi E2.

| Lần nhận | Kết quả mong đợi của đối soát trong ví dụ |
|---|---|
| E1 | biết một sự kiện duy nhất cho WB001 |
| E3 | biết E1/E3, E2 chưa nhận; giữ khoảng trống cần đối soát |
| E3 gửi lại | không tăng số sự kiện duy nhất, không áp tác động nghiệp vụ lần hai |
| E2 đến muộn | có đủ ba sự kiện duy nhất; khép khoảng trống và xác định trạng thái theo hợp đồng thứ tự nghiệp vụ |

Không dùng dòng nhận sau cùng làm trạng thái nghiệp vụ mới nhất một cách mặc định. Không suy số thứ tự từ ký tự trong `eventId` nếu hợp đồng không quy định. Cùng mã nhưng nội dung khác cần ca xung đột riêng, không tự coi là bản trùng an toàn để bỏ qua.

Thêm một nhánh thử: E2 không đến. Để đánh dấu nghi thất lạc cần nguồn kỳ vọng, phạm vi ảnh chụp và thời hạn chờ đã được thống nhất. Ngay sau E3, E2 có thể đến muộn. Một sự kiện hoàn toàn chưa nhận không phải bản ghi có `eventId = null`; bản nhận thiếu mã là vấn đề dữ liệu khác.

Giữ lịch sử trước mỗi bước và cách reset giữa các chuỗi. Nếu cùng thử nghiệm dùng lại kho sự kiện đã có E2, kết quả “đủ bộ” không chứng minh cơ chế phát hiện mất sự kiện. Nếu danh sách lịch sử không tải được, giữ trạng thái chưa sẵn sàng, không thay thành `[]` rồi coi mọi bản tin là mới.

### 9.3. Chọn lát thử đủ để phân biệt cơ chế

Không cần triển khai cả nền tảng giao hàng để biết một cơ chế đang dùng sai thứ tự nhận. Nhưng muốn chứng minh phát lại, chống lặp hoặc khôi phục sau lỗi, phải có phần lưu và cập nhật trạng thái liên quan. Ghi rõ phần chạy thật, phần giả lập và điều chưa được xét.

Một chuỗi có kết quả cuối đúng chưa đủ nếu các tác động trung gian là điều kiện bắt buộc. Vì vậy ca chuỗi cần chuẩn theo từng bước, số lần xử lý và hành động ngoài mô hình trong đúng phạm vi thử.

## 10. Pilot để học về vận hành và dữ liệu đo

### 10.1. Khi nào cần chuyển từ mô phỏng sang phạm vi vận hành?

Nếu câu hỏi là người tiếp nhận có ghi được mốc và chuyển đúng trạng thái trong công việc hay không, một POC logic chưa đủ. Có thể diễn tập quy trình với hồ sơ giả lập trước, rồi xem xét pilot trong phạm vi được giao khi đã có điều kiện phù hợp.

Pilot đề xuất cần xác định:

- loại phiếu, nhóm người, kênh, khoảng thời gian và điều kiện tham gia;
- quy tắc hiện hành, phiên bản cấu hình và dữ liệu ban đầu;
- người tiếp nhận, người xử lý, hỗ trợ và chủ sở hữu kết quả;
- cách xử lý phiếu đang mở, lỗi kỹ thuật và dữ liệu chưa xác minh;
- chỉ số, nguồn dữ liệu và cách đối soát;
- điều kiện dừng, sửa, tiếp tục hoặc mở rộng;
- ai được quyền cho phép bắt đầu và quyết định bước tiếp theo.

Thử nghiệm sử dụng vận hành thật có thể phát sinh công việc thật. Việc cho phép pilot không tự là cho phép thay ngưỡng, thực hiện lại giao dịch hoặc mở rộng toàn tổ chức. Các câu hỏi đó cần được giải quyết trong phạm vi quyền đã giao; bài chỉ thiết kế kế hoạch, không thực hiện pilot.

### 10.2. Định nghĩa hai loại thời gian

Định nghĩa đề xuất cho tình huống:

```text
Chờ đã kết thúc = lúc bắt đầu xử lý − lúc vào hàng đợi cấp duyệt
Tuổi hàng đợi đang mở = mốc báo cáo − lúc vào hàng đợi cấp duyệt
```

Hàng đợi cấp duyệt bắt đầu sau khi phiếu hợp lệ và đủ chứng từ. Lúc phê duyệt xong không thay cho lúc bắt đầu xử lý. Nếu cần đo chờ tiếp nhận hoặc bổ sung chứng từ, dùng một chỉ số riêng có mốc rõ.

Cần phân biệt “chưa bắt đầu” với “không có log bắt đầu”. Nếu hệ thống thiếu cả trạng thái đáng tin, chưa đủ căn cứ coi phiếu đang mở. Không gán thời gian chờ bằng không cho log thiếu hoặc phiếu chưa được xử lý.

### 10.3. Ví dụ bảng ghi pilot giả lập

Bảng hoàn toàn là dữ liệu học tập, không phải kết quả triển khai. Các mốc cùng ngày và múi giờ; mốc báo cáo là 11:00. `FULL` đã được xác minh đủ.

| Phiếu | Số tiền, chứng từ | Vào hàng đợi cấp duyệt | Bắt đầu xử lý | Cấp lần đầu ghi nhận |
|---|---|---|---|---|
| P1 | `15000000`, `FULL` | 08:00 | 08:30 | trưởng bộ phận |
| P2 | `20000000`, `FULL` | 08:10 | 08:50 | trưởng bộ phận |
| P3 | `25000000`, `FULL` | 08:10 | chưa bắt đầu; trạng thái mở đã xác nhận | giám đốc |
| P4 | `19000000`, `FULL` | 08:20 | 09:00 | trưởng bộ phận |

Kết quả tính:

- P1 chờ đã kết thúc `30` phút.
- P2 chờ đã kết thúc `40` phút.
- P4 chờ đã kết thúc `40` phút.
- P3 có tuổi hàng đợi mở `170` phút tại 11:00; thời gian chờ đã kết thúc chưa có.

Trung bình chờ của ba phiếu đã có đủ hai mốc là `(30 + 40 + 40) / 3`, xấp xỉ `36.67` phút. Đây không phải trung bình thời gian chờ cuối cùng của cả bốn phiếu. Báo kèm một phiếu còn mở; không đưa `170` vào cùng tập chờ đã kết thúc hoặc thêm `0` để làm trung bình thấp đi.

### 10.4. Tỷ lệ sai cấp và lỗi tiếp nhận

Định nghĩa đề xuất:

```text
Tỷ lệ sai cấp lần đầu =
  số phiếu hợp lệ, đủ chứng từ bị định tuyến sai ngay lần đầu
  / số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu × 100%
```

P2 sai vì đúng `20000000` phải đến giám đốc. Trong bốn phiếu đủ điều kiện, tỷ lệ là `1 / 4 = 25%`. Việc chuyển lại P2 sau đó không xóa cấp lần đầu.

Giả sử có thêm một phiếu `12000000` thiếu chứng từ nhưng vẫn được đưa tới trưởng bộ phận. Đây là vi phạm tiếp nhận cần ghi riêng, không thêm vào mẫu số bốn phiếu đủ điều kiện. Phiếu tiền lẻ cũng phải bị chặn trước khi có hàng đợi cấp duyệt.

Nếu thiếu log cấp lần đầu, báo số phiếu chưa xác định và độ bao phủ. Không điền cấp mong đợi vào cấp thực tế. Mẫu số bằng không nghĩa chưa có dữ liệu đo tỷ lệ, không phải `0%` sai cấp.

### 10.5. Đánh giá giá trị cần bối cảnh và đường cơ sở

Để hỏi cách làm mới có giảm chờ hoặc sai cấp không, cần dữ liệu trước/sau hoặc thiết kế so sánh phù hợp, cùng định nghĩa và chất lượng dữ liệu. Xem lại sự khác nhau về loại phiếu, lưu lượng, nhóm tiền, kinh nghiệm người dùng, người xử lý, lịch làm việc và các thay đổi đồng thời.

Một nhóm được hỗ trợ trực tiếp trong pilot có thể làm tốt hơn mà chưa chứng minh sẽ giữ kết quả khi mở rộng. Một hàng đợi được phân thêm người có thể giảm chờ dù giao diện không đổi. Quan sát cải thiện và kết luận nguyên nhân là hai mức khác nhau.

GOV.UK khuyến nghị định nghĩa phép đo, tìm nguồn dữ liệu, đặt đường cơ sở và dùng phân nhóm/bối cảnh khi diễn giải hiệu suất. Đây là cách tham khảo cho thiết kế đánh giá, không phải bộ chỉ số bắt buộc cho mọi doanh nghiệp. Xem [GOV.UK — How to set performance metrics for your service](https://www.gov.uk/service-manual/measuring-success/how-to-set-performance-metrics-for-your-service).

Bài không có dữ liệu trước/sau của một thay đổi, nên không thể kết luận đã giảm chờ hay sai cấp bao nhiêu phần trăm. Các phép tính P1–P4 minh họa định nghĩa đo, độc lập với mười hai ca POC và năm người trong ví dụ prototype; không cộng các mẫu số này.

## 11. Đọc kết quả để giảm bất định, không để bảo vệ ý tưởng

### 11.1. Các trạng thái kết luận

| Kết luận đề xuất | Khi dùng | Bước tiếp theo |
|---|---|---|
| Có bằng chứng hỗ trợ trong phạm vi thử | dữ liệu phù hợp với giả thuyết, tiêu chí được xét đã đạt | đi tiếp với giới hạn đã ghi, chọn câu hỏi kế tiếp |
| Có bằng chứng trái giả thuyết/không đạt tiêu chí | quan sát cho thấy cơ chế hoặc thiết kế hiện tại chưa đáp ứng | sửa, thêm thành phần hoặc loại biến thể |
| Chưa đủ kết luận | dữ liệu ít, trái chiều hoặc không phân biệt được các cách giải thích | điều chỉnh phép thử, lấy thêm bằng chứng cần thiết |
| Bị chặn | môi trường, dữ liệu hoặc điều kiện chưa cho phép thử đúng phạm vi | xử lý điều kiện, không giả là đã kiểm tra |
| Chưa được thử | phần ngoài phạm vi hoặc chưa thực hiện | công bố rõ trước khi ra quyết định |

Một báo cáo có thể đồng thời có cả năm trạng thái cho những giả định khác nhau. Đừng gộp thành một chữ “POC thành công” rồi để người đọc hiểu mọi bất định đã được giải.

### 11.2. Quan sát, giải thích và khuyến nghị

Ví dụ giả lập về prototype:

```text
Quan sát: một người nghĩ phiếu thiếu chứng từ đã được gửi cho cấp duyệt.
Giải thích hiện tại: nhãn trạng thái hoặc vị trí thông báo có thể gây hiểu nhầm.
Điều chưa biết: có phải cùng vấn đề xảy ra ở các nhóm người khác không?
Khuyến nghị: sửa cách thể hiện trạng thái, thử lại nhiệm vụ với phiên bản mới.
```

Ví dụ giả lập về POC:

```text
Quan sát: C07 trả giám đốc dù chứng từ MISSING.
Giải thích đang xét: nhánh từ ngưỡng bỏ qua kiểm tra chứng từ,
hoặc dữ liệu/cấu hình thực gửi khác bộ ca.
Khuyến nghị: giữ bằng chứng, tái hiện, xác định nguyên nhân rồi sửa và chạy lại.
```

Chưa có trace hoặc đầu vào thực thì không khẳng định chắc nguyên nhân. Nếu actual khác chuẩn, cần xem cả khả năng chuẩn đang sai hoặc thiếu bối cảnh; chỉ sửa chuẩn khi có căn cứ và xác nhận mới, không sửa theo mô hình để làm đủ số ca đạt.

### 11.3. Hạn chế thường gặp trong suy rộng

- Một mẫu có chủ đích giúp tìm vấn đề, không tự đại diện tỷ lệ trong quần thể.
- Một máy thử và dữ liệu ít chưa chứng minh tải thật hoặc lỗi đồng thời.
- Một người thực hiện được thao tác chưa chứng minh cả đội đủ thời gian duy trì.
- Một bản demo khác cấu hình chưa chứng minh phiên bản triển khai đáp ứng.
- Một lần chạy không lỗi không chứng minh phục hồi tốt khi lỗi.
- Một bộ ca đúng không chứng minh quyền áp dụng chính sách hoặc cho phép phát hành.

Nếu cần kết luận về quy mô hoặc hiệu quả nhân quả, thiết kế nghiên cứu và dữ liệu phải phù hợp mục tiêu đó. Không tự đặt một số người cố định như bảo đảm mọi vấn đề sẽ được tìm thấy.

### 11.4. Khi nào tiếp tục, sửa hoặc dừng?

So kết quả với quy tắc quyết định đã ghi trong thẻ. Ví dụ:

- nếu giao diện gây hiểu nhầm bổ sung thành phê duyệt, sửa prototype trước khi mở rộng thử;
- nếu cơ chế không chặn được ca bắt buộc, biến thể hiện tại chưa đạt điều kiện xét tiếp đã đặt;
- nếu nguồn không có bằng chứng chứng từ, bổ sung bước xác minh hoặc đổi nguồn, cập nhật phương án;
- nếu pilot thiếu log, sửa đường đo trước khi tuyên bố giá trị;
- nếu giả định cốt lõi không thể đáp ứng trong phạm vi đã chốt, loại biến thể và lưu điều kiện để xem lại.

Không kéo dài POC chỉ để tránh ra quyết định khi câu hỏi đã có đáp án đủ dùng. Cũng không dừng ở một kết quả thuận lợi nếu phần chưa thử có thể làm phương án không phù hợp.

## 12. Dùng thử nghiệm trong Fit-Gap và lựa chọn nhà cung cấp

### 12.1. Hai phương án CRM

Bài Fit-Gap dùng hai phương án CRM giả lập `CRM_A`, `CRM_B`. Không gán tính năng hoặc giá cho sản phẩm thực tế. Chọn cùng một nhu cầu và dữ liệu thử cho cả hai, ghi rõ khả năng có sẵn, cấu hình, mở rộng và phần do người demo làm thay.

Ví dụ câu hỏi: mỗi phương án giữ và cho tìm lại lịch sử tương tác đúng đối tượng như thế nào? Cần nhiệm vụ, dữ liệu có thể phân biệt đúng/sai, chuẩn kết quả và bằng chứng. Không chỉ xem một video hoặc hỏi “có chức năng lịch sử không?”.

Nếu A đã được thử và B chưa có môi trường, ghi A có bằng chứng trong phạm vi, B còn `UNKNOWN`. Không tự gán B là không đáp ứng vì chưa được thử; cũng không coi B đã đạt từ một tuyên bố. Nếu một gap cần mở rộng, cập nhật thành phần, công việc và chi phí của phương án thay vì giữ nhãn “có sẵn”.

Prototype giao diện có thể làm rõ yêu cầu CRM trước khi so Fit-Gap. POC có thể kiểm tra một tích hợp quan trọng. Không dùng kết quả một nhiệm vụ giao diện để kết luận mọi năng lực CRM đã phù hợp.

### 12.2. Ba hồ sơ nhà cung cấp độc lập

Bài lựa chọn nhà cung cấp dùng ba hồ sơ khác: NCC_1, NCC_2, NCC_3. Giả định NCC_1 và NCC_3 đã chứng minh đủ điều kiện vào vòng đánh giá; NCC_2 chưa chứng minh đủ. Trong vòng hiện tại, loại NCC_2 trước khi chấm điểm.

Nếu tổ chức cho phép bổ sung bằng chứng điều kiện, có thể thiết kế việc xác minh riêng để người có quyền xem xét lại tư cách. Trong thời gian chưa được xác nhận đủ điều kiện, không cho một demo hấp dẫn hoặc điểm POC cao bù điều kiện còn thiếu. Không gán điểm `0` rồi đưa vào xếp hạng như đã được chấm.

Với các bên đủ điều kiện, dùng bộ ca, phạm vi dữ liệu, cơ hội làm rõ và tiêu chí nhất quán. Ghi cả phần chưa thử và phụ thuộc vào người demo. Xác nhận kết quả POC không tự là chọn nhà cung cấp, ký hợp đồng hay chứng minh đầy đủ dịch vụ hỗ trợ lâu dài.

Hai CRM và ba hồ sơ là các bài thực hành độc lập. Không chuyển điểm, bằng chứng hoặc trạng thái đủ điều kiện từ tập này sang tập kia.

## 13. Hồ sơ học được và vai trò ra quyết định

### 13.1. Mẫu báo cáo thử nghiệm

```text
Mã thử nghiệm, giả thuyết và quyết định cần hỗ trợ:
Phương án/phiên bản được xét:
Phương pháp và phạm vi:
  người, dữ liệu, môi trường, kênh, thời kỳ.
Phần chạy thật và phần mô phỏng:
Tiêu chí ban đầu và các sửa đổi có lý do:
Kết quả quan sát:
  hoàn thành nhiệm vụ / kết quả ca / log / tác động theo từng bước.
Sai lệch, lỗi và dữ liệu thiếu:
Giải thích đang được bằng chứng hỗ trợ:
Kết luận theo từng giả định:
Giới hạn, phần chưa thử và cách giải thích khác:
Tác động tới phương án, yêu cầu và chi phí/phụ thuộc:
Khuyến nghị tiếp tục / sửa / dừng / thử thêm:
Người xác nhận chuyên môn và người quyết định bước tiếp:
Liên kết dữ liệu, phiên bản, chuẩn và báo cáo lần trước:
```

Giữ các kết quả không thuận lợi và ca bị chặn. Sau khi sửa prototype hoặc POC, tạo lần thử mới; không thay đầu ra cũ bằng kết quả mới rồi mất dấu cách nhóm học được.

### 13.2. Phân vai theo loại bằng chứng

| Vai trò đề xuất | Phần việc |
|---|---|
| BA | nối bất định với nhu cầu/phương án, thẻ thử, tiêu chí và kết luận có giới hạn |
| Chủ sở hữu quy trình/quyết định | xác nhận giá trị cần học, phạm vi vận hành và trách nhiệm tiếp nhận |
| Chuyên gia tiền/chứng từ | xác nhận ý nghĩa dữ liệu, thứ tự và kết quả mong đợi |
| Người nghiên cứu/điều phối | nhiệm vụ trung lập, quan sát và ghi hỗ trợ trong thử người dùng |
| Đội mô hình/tích hợp | thiết lập POC, giữ phiên bản, đầu vào, lỗi và phạm vi chạy thật |
| Đầu mối nguồn dữ liệu | kiểu, đơn vị, độ đầy đủ, trạng thái xác minh và khả năng tái hiện |
| Vận hành/dữ liệu báo cáo | mốc chờ, cấp lần đầu, log và chất lượng phép đo |
| Người có quyền cho bước tiếp | xem bằng chứng rồi quyết định phạm vi tiếp tục theo quyền đã giao |

Người duyệt một phiếu từ 20 triệu chưa tự được suy là người có quyền thay ngưỡng, chấp nhận sản phẩm hoặc triển khai. Thử nghiệm làm giảm phần chưa biết, không tạo quyền phê duyệt mới.

### 13.3. Giữ phạm vi nhỏ nhưng đủ trả lời

Thống nhất giới hạn công sức và thời điểm xem lại. Nếu phát hiện POC đang xây thêm quản lý người dùng, toàn bộ báo cáo và hàng đợi để trả lời một câu hỏi về toán tử ngưỡng, cần xem lại phạm vi. Nếu câu hỏi thật sự về toàn luồng, phần đó có thể cần thiết nhưng phải được mô tả lại rõ ràng.

Không bịa số ngày hoặc ngân sách để hồ sơ hoàn chỉnh. Ước lượng cần từ người thực hiện với giả định. Quyết định sau thử có thể là thêm dữ liệu, khảo sát một hướng khác hoặc không tiếp tục, chứ không nhất thiết là phát triển sản phẩm ngay.

## 14. Bài tập

### Bài 1 — Chọn đúng hình thức để giảm bất định

Với mỗi câu hỏi, chọn cách thử ban đầu và nêu điều nó chưa chứng minh:

1. người nộp có hiểu phiếu thiếu chứng từ chưa được gửi duyệt không;
2. công cụ hiện có có chặn số tiền lẻ và xử lý đúng 20 triệu không;
3. nguồn có cung cấp trạng thái chứng từ đã xác minh đủ không;
4. quy trình mới có ghi đủ mốc chờ và cấp lần đầu trong công việc không;
5. cách làm mới có giảm chờ trong toàn tổ chức không.

Không bắt buộc chọn năm phương pháp khác nhau. Giải thích theo câu hỏi và phạm vi bằng chứng.

### Bài 2 — Viết thẻ POC và chuẩn đầu ra

Viết một thẻ cho EXP-LOGIC-01, chỉ thử logic trực tiếp. Có ít nhất các ca:

- `20000000`, `FULL`;
- `20000000`, `MISSING`;
- `12500000.50`, `FULL`;
- `-100`, `MISSING`.

Ghi cả mã, hành động, cấp, nguồn chuẩn, phần mô phỏng, tiêu chí đi tiếp và phần chưa được kết luận. Nêu vì sao cùng nhãn bổ sung nhưng vẫn trả cấp giám đốc là không đạt.

### Bài 3 — Đọc kết quả giả lập

Prototype có năm người làm nhiệm vụ; bốn người hoàn thành không hỗ trợ, một người chỉ hoàn thành sau khi được chỉ vị trí. POC có mười một trong mười hai ca khớp, nhưng C07 thiếu chứng từ vẫn được chọn giám đốc. Tiêu chí POC đã thống nhất là mọi ca bắt buộc phải đúng.

1. viết kết luận riêng cho prototype và POC;
2. chỉ ra hai tuyên bố vượt bằng chứng;
3. đề xuất việc tiếp theo và bằng chứng cần giữ;
4. nêu vì sao chưa biết nguyên nhân kỹ thuật chỉ từ đầu ra C07.

### Bài 4 — Chuỗi trạng thái và phần mô phỏng

1. Với đơn `900000`, R1 `300000`, R2 `200000`, R2 gửi trùng: ghi số dư từng bước và tiêu chí ngoài số dư.
2. Nếu POC chỉ nhận cờ `duplicate = true`, nó đã chứng minh chống lặp đồng thời chưa?
3. Với WB001 kỳ vọng E1, E2, E3 nhưng nhận E1, E3, E3, E2: mô tả chuẩn từng bước và dữ kiện cần cho nhánh E2 không đến.
4. Nếu dùng danh sách lịch sử luôn đầy đủ do người thử tự điền, điều gì còn chưa được kiểm tra?

### Bài 5 — Đọc pilot và giữ ranh giới các vòng đánh giá

1. Tính chờ đã kết thúc của P1/P2/P4, tuổi mở của P3 tại 11:00 và trung bình chỉ trên phiếu đã bắt đầu xử lý.
2. Tính tỷ lệ sai cấp lần đầu; nếu có thêm một phiếu thiếu chứng từ vẫn được chọn cấp, xử lý thế nào?
3. Nêu dữ kiện còn thiếu để kết luận phương án giảm chờ hoặc sai cấp.
4. Trong ba hồ sơ nhà cung cấp độc lập với hai CRM, NCC_2 chưa chứng minh đủ điều kiện nhưng demo được yêu thích nhất: có cho vào chấm để bù không? Nếu muốn làm rõ điều kiện, việc xác minh đó có ý nghĩa gì?

## 15. Tự đối chiếu đáp án

### Đáp án Bài 1

Câu 1 phù hợp prototype và nhiệm vụ quan sát cách hiểu/thao tác; chưa chứng minh logic hoặc API thật. Câu 2 phù hợp POC chức năng với ca biên, đối chiếu đủ đầu ra; chưa chứng minh mọi kênh và tải thật. Câu 3 cần kiểm tra hợp đồng, dữ liệu và chuyên gia nguồn, có thể thêm POC adapter; một trường `UPLOADED` chưa thay cho xác minh đủ.

Câu 4 phù hợp diễn tập rồi pilot có đối soát log trong phạm vi được giao; chưa đủ suy hiệu quả toàn tổ chức từ mẫu nhỏ. Câu 5 cần kế hoạch đánh giá giá trị với đường cơ sở, phạm vi, dữ liệu và bối cảnh so sánh; không có prototype hoặc POC đơn lẻ nào tự trả lời đầy đủ.

### Đáp án Bài 2

| Ca | Mã | Hành động | Cấp |
|---|---|---|---|
| `20000000`, đủ | `ROUTABLE` | `ROUTE` | `DIRECTOR` |
| `20000000`, thiếu | `DOCS_MISSING` | `RETURN_FOR_DOCS` | `null` |
| `12500000.50`, đủ | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |
| `-100`, thiếu | `INVALID_AMOUNT` | `FIX_AMOUNT` | `null` |

Nguồn là dữ kiện giả lập của bài, cần người đúng phạm vi xác nhận khi dùng thật. Kiểm tra tiền trước, không làm tròn. POC phải ghi cơ chế/phiên bản, dữ liệu chuẩn hóa, tiêu chí mọi ca bắt buộc khớp đủ trường và chẩn đoán kỹ thuật.

Phần chưa chứng minh gồm xác minh chứng từ từ nguồn, hành động của form/API, phân công người xử lý và hiệu quả vận hành. Trả cấp ở ca thiếu chứng từ vi phạm hợp đồng dù nhãn đúng; ứng dụng có thể dùng cấp đó để định tuyến.

### Đáp án Bài 3

Prototype có `4/5` hoàn thành không hỗ trợ trong vòng giả lập; ghi quan sát người thứ năm và sửa/kiểm tra lại chỗ gây vướng. Không gọi đó là độ chính xác nghiệp vụ hoặc tỷ lệ đại diện cho toàn người dùng.

POC chưa đạt tiêu chí đi tiếp vì C07 vi phạm điều kiện bắt buộc. Giữ mười một ca khớp như bằng chứng có phạm vi, nhưng không dùng tổng tỷ lệ để bỏ qua ca sai. Cần đầu vào thực, cấu hình, phiên bản, đầu ra, trace và tiêu chí so sánh để tái hiện; nguyên nhân có thể ở logic, dữ liệu, lớp bọc, cấu hình hoặc chuẩn.

Hai tuyên bố vượt bằng chứng có thể là “giải pháp đã sẵn sàng triển khai vì POC gần 92%” và “80% người dùng trong tổ chức sẽ làm được”. Việc tiếp theo là sửa thiết kế theo quan sát, tìm nguyên nhân C07, chạy lại phần bị ảnh hưởng và ghi phần tích hợp/vận hành còn chưa thử.

### Đáp án Bài 4

Số dư sau R1 là `600000`, sau R2 là `400000`, sau R2 gửi lại vẫn `400000`. Đối chiếu số lần ghi nhận, khóa, trạng thái và hành động, không chỉ số dư cuối. Cờ đã điền `duplicate = true` chỉ kiểm tra nhánh; chưa chứng minh tạo cờ, lịch sử và tính nguyên tử khi nhận đồng thời.

Với API, sau E1 biết một sự kiện; sau E3 còn E2 chưa nhận; E3 lặp không tăng sự kiện duy nhất/không áp tác động lần hai; E2 đến muộn khép khoảng trống và đối soát theo thứ tự nghiệp vụ. Muốn nghi thất lạc cần nguồn kỳ vọng và thời hạn chờ đã chốt. Không coi thiếu E2 ngay sau E3 là đã mất.

Lịch sử tự điền đầy đủ chưa kiểm tra việc truy xuất, độ mới, lỗi đồng bộ hoặc lịch sử chưa sẵn sàng. Cần thử phần đó riêng trước khi kết luận toàn cơ chế khôi phục/chống trùng đáp ứng.

### Đáp án Bài 5

P1 chờ `30` phút, P2 `40` phút, P4 `40` phút. Trung bình của ba phiếu đã bắt đầu là `110 / 3`, xấp xỉ `36.67` phút. P3 có tuổi mở `170` phút, chưa có chờ đã kết thúc; không nhập `0` hoặc `170` vào trung bình đó.

P2 sai, nên tỷ lệ là `1 / 4 = 25%`. Phiếu thiếu chứng từ bị chọn cấp là lỗi tiếp nhận riêng, không cộng vào mẫu số các phiếu đủ điều kiện. Chưa có đường cơ sở, tập so sánh, thời kỳ và bối cảnh phù hợp nên chưa chứng minh cải thiện do phương án.

NCC_2 phải bị loại trước chấm trong vòng hiện tại vì chưa chứng minh đủ điều kiện, dù demo được yêu thích. Nếu cơ chế đánh giá cho phép bổ sung bằng chứng, việc xác minh có thể giúp người có quyền xem lại điều kiện; nó chưa tạo quyền tham gia chấm khi điều kiện còn thiếu. Hai CRM và ba hồ sơ dùng dữ kiện riêng, không chuyển kết luận giữa chúng.

## 16. Những lỗi làm thử nghiệm không giảm được bất định

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chọn công cụ làm mẫu trước câu hỏi | tốn công nhưng không hỗ trợ quyết định | gắn thử nghiệm với giả định có thể đổi phương án |
| Prototype cài sẵn được gọi là logic đã kiểm chứng | nhầm mô phỏng với thực thi | ghi phần chạy thật/mô phỏng và thử riêng phần cần |
| Chỉ thử ca thuận lợi | không phân biệt cơ chế đúng và sai | dùng ca biên, tiền lỗi, chứng từ thiếu và dữ liệu chưa biết |
| Chỉ so nhãn cuối | bỏ sót cấp rò rỉ hoặc tác động trung gian | so toàn hợp đồng và hành động thuộc phạm vi |
| Đổi tiêu chí sau khi thấy kết quả | không còn cơ sở quyết định rõ | giữ tiêu chí ban đầu, ghi thay đổi và lý do |
| Coi ca bị chặn là đã đạt | che điều chưa thử | báo bị chặn/chưa đủ kết luận riêng |
| Số ca đạt cao bù vi phạm bắt buộc | phương án vẫn cho hành động sai | xét điều kiện bắt buộc trước tổng tỷ lệ |
| Lấy mẫu nhỏ làm tỷ lệ toàn tổ chức | suy rộng không có căn cứ | báo người/ca và giới hạn mẫu |
| Dùng dữ liệu mock để khẳng định nguồn sẵn sàng | thiếu bằng chứng nguồn triển khai | xác minh hợp đồng, độ đầy đủ và lỗi thực tế |
| POC thành công được coi là quyền phát hành | bỏ qua phần chất lượng, vận hành và thẩm quyền | tách bằng chứng học được với quyết định bước tiếp |
| Không cập nhật phương án sau thử | tiếp tục dựa vào giả định đã sai | sửa phạm vi, thành phần, chi phí và việc cần xác minh |

Giá trị của prototype, thử nghiệm và POC nằm ở sự thay đổi hiểu biết có căn cứ. Kết luận cần nói rõ đã học được điều gì, trong điều kiện nào và điều đó cho phép quyết định gì tiếp theo; phần chưa biết vẫn phải được giữ nhìn thấy.