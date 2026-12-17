# Mô hình hóa lặp, nhiều thể hiện và xử lý ngoại lệ

“Thực hiện nhiều lần” có thể mang những nghĩa khác nhau: sửa một phiếu rồi kiểm tra lại, kiểm tra từng chứng từ trong một danh sách, hoặc truyền lại cùng yêu cầu vì mất phản hồi. Nếu đều vẽ bằng một mũi tên quay lại, mô hình có thể tạo thêm việc, bỏ qua điều kiện hoặc làm phát sinh tác động trùng.

Bài học thuộc chương **Mô hình BPMN** của module Business Analysis. Bạn sẽ chọn cách biểu diễn vòng lặp, multi-instance và đường xử lý theo sự kiện; xác định dữ liệu, phạm vi bị ngắt và bằng chứng nghiệm thu. Ví dụ chính là phiếu đề nghị. Hoàn tiền và sự kiện API giao hàng là các tình huống độc lập để kiểm tra việc thực hiện lại có an toàn hay không.

## 1. Mục tiêu và câu hỏi cần trả lời

Sau bài học, bạn có thể:

- Phân biệt lặp một công việc theo điều kiện với xử lý nhiều phần tử của một tập.
- Chọn vòng quay bằng sequence flow hoặc standard loop phù hợp mức chi tiết.
- Làm rõ multi-instance tuần tự/song song và điều kiện hoàn tất cả nhóm.
- Phân biệt nhánh nghiệp vụ dự kiến với sự kiện ngắt hoặc mở thêm đường xử lý.
- Mô tả điều gì tiếp tục, điều gì dừng và tác động nào cần đối soát sau ngoại lệ.
- Xây ca kiểm tra cho gửi lại, hết thời gian chờ, lỗi từng phần tử và lịch sử nhiều lượt.

Trước khi chọn ký hiệu, hỏi sáu câu:

1. Đang lặp vì điều kiện nào hay vì có một tập phần tử cần xử lý?
2. Một lượt/instance nhận dữ liệu nào và có định danh gì?
3. Khi nào bắt đầu lượt tiếp theo, và dữ liệu nào thay đổi?
4. Khi nào được rời vòng lặp hoặc hoàn tất nhóm?
5. Nếu một việc lỗi, hết thời gian hoặc bị ngắt thì phạm vi nào bị ảnh hưởng?
6. Thực hiện lại có thể tạo thêm tiền, thông báo hoặc việc duyệt hay không?

Không lấy việc công cụ cho phép gắn marker làm bằng chứng quy tắc đã đầy đủ. Một mô hình để trao đổi cần rõ nghĩa; mô hình để chạy còn cần cấu hình, dữ liệu và khả năng hỗ trợ của engine được xác nhận.

## 2. Chọn mẫu theo ý nghĩa công việc

| Nhu cầu | Mẫu nên xem xét | Điểm phải đặc tả |
|---|---|---|
| Cùng ca được sửa rồi kiểm tra lại, số vòng chưa biết trước | Vòng quay bằng sequence flow hoặc standard loop cho một activity/subprocess | Điều kiện lặp, điểm chờ, nội dung kiểm tra lại và điều kiện thoát |
| Thực hiện cùng loại việc cho từng phần tử của danh sách | Multi-instance | Tập đầu vào, nhận diện phần tử, tuần tự/song song, kết quả từng phần tử và cả nhóm |
| Hai loại việc khác nhau cùng phải làm | Các nhánh phù hợp, chẳng hạn parallel gateway khi đúng nghiệp vụ | Mỗi nhánh làm gì, điểm đồng bộ và dữ liệu dùng chung |
| Nhắc việc nhưng vẫn để hoạt động đang chờ tiếp tục | Non-interrupting boundary event phù hợp | Phạm vi theo dõi, thời hạn/sự kiện, đường nhắc và việc còn tiếp diễn |
| Khi một sự kiện xảy ra phải dừng hoạt động để xử lý theo đường khác | Interrupting boundary event hoặc event subprocess phù hợp phạm vi | Sự kiện, phạm vi dừng, xử lý tiếp và tác động đã phát sinh |
| Truyền lại cùng yêu cầu sau mất phản hồi | Quy tắc nhận diện và xử lý lại an toàn | Cùng yêu cầu hay yêu cầu mới, kết quả đã ghi và ngăn tác động trùng |

Parallel gateway không thay multi-instance chỉ vì cả hai có thể tạo việc đồng thời. Hai nhánh “kiểm tra pháp lý” và “kiểm tra kỹ thuật” khác với một activity “kiểm tra một tài liệu” được thực hiện cho từng phần tử danh sách. Chọn theo ý nghĩa, không theo mong muốn rút ngắn sơ đồ.

## 3. Lặp bằng sequence flow và standard loop

### 3.1. Vòng quay tường minh giúp thấy cả chờ và sửa

Vòng quay bằng sequence flow thể hiện trực tiếp các hoạt động được thực hiện lại. Ví dụ cấu trúc bằng chữ:

```text
Đánh giá bản gửi hiện tại
→ Quyết định cần sửa hay đủ điều kiện
→ Nếu cần sửa: gửi kết quả, chờ bản gửi mới
→ Nhận bản gửi mới: quay lại đánh giá từ đầu
→ Nếu đủ điều kiện: đi tiếp tới chọn cấp
```

Đường quay lại không có nghĩa tự tạo dữ liệu mới. Nếu người gửi phải sửa, cần có hoạt động hoặc điểm nhận bản mới; nếu chưa có bản mới thì quy trình chờ theo thiết kế, không chạy lại cùng kiểm tra thật nhanh với dữ liệu cũ.

Cách vẽ này hữu ích khi vòng gồm nhiều việc, có trao đổi giữa participant hoặc cần thấy nhánh sửa tiền khác nhánh bổ sung chứng từ. Mọi sequence flow vẫn phải tuân thủ ranh giới process/pool; thông điệp qua participant dùng message flow phù hợp.

### 3.2. Standard loop gói phần lặp trong một activity

Standard loop được nhận biết bằng marker mũi tên vòng ở đáy activity. Cần định nghĩa điều kiện lặp, thời điểm kiểm tra trước/sau và giới hạn nếu có. Tài liệu [IBM: Creating loops in tasks or subprocesses](https://www.ibm.com/docs/en/dma?topic=mbpbubd-creating-loops-in-tasks-subprocesses-in-bpmn-diagrams) liệt kê những thuộc tính cần làm rõ này.

Nếu kiểm tra trước, activity có thể không cần thực hiện lượt nào khi điều kiện ban đầu không thỏa. Nếu kiểm tra sau, thực hiện một lượt rồi mới quyết định lặp. Với standard loop, diễn đạt điều kiện là “còn cần lặp” để tránh nhầm với điều kiện “được phép kết thúc”. Xem [Camunda BPMN Reference: Loop](https://camunda.com/bpmn/reference/#activities).

Ví dụ đề xuất: một subprocess **“Tiếp nhận, kiểm tra và yêu cầu sửa một phiếu”** có thể bao phần công việc lặp nếu nội dung bên trong và điểm nhận bản gửi được xác định đầy đủ. Gắn marker vào riêng task **“Gửi yêu cầu bổ sung”** chỉ lặp việc gửi, chưa tự bao việc chờ người gửi và đánh giá bản mới.

### 3.3. Đường thoát cần có ý nghĩa nghiệp vụ

Điều kiện thoát phải trả lời bằng dữ liệu và kết quả quan sát, không chỉ nhãn “OK”. Ví dụ “số tiền nguyên dương và kết quả chứng từ đủ ở bản gửi hiện tại” cụ thể hơn “không lỗi”.

Nếu nghiệp vụ quy định số lần tối đa, cần biết giới hạn đếm lần nhận, lần gửi nghiệp vụ hay số lần yêu cầu sửa, và sau giới hạn làm gì. Không tự đặt “ba lần chưa đủ thì duyệt” hoặc “hai lần trả lại thì từ chối” khi chưa có chính sách.

Thiếu điều kiện thoát có thể để công việc chờ hoặc lặp mãi. Đó là câu hỏi phải làm rõ, nhưng không phải lý do tự tạo một kết quả duyệt cuối cùng. Trong phạm vi chưa đủ yêu cầu, ghi rõ phần còn mở và cách theo dõi việc đang chờ.

### 3.4. Không nhân đôi cùng hành vi bằng hai cơ chế

Nếu đã dùng một loop marker cho toàn subprocess, lại thêm vòng sequence flow bên ngoài để lặp cùng điều kiện, cần chứng minh hai tầng có mục đích khác nhau. Nếu chúng chỉ mô tả cùng một việc, có thể làm số lượt thực tế khác dự kiến.

Chọn một cách biểu diễn chính cho nhu cầu đang xét. Chỉ dùng vòng lặp bên trong một multi-instance khi thực sự có hai mức: mỗi phần tử là một ca riêng, và riêng ca đó có thể cần sửa rồi làm lại. Ghi nhận diện của cả phần tử lẫn lượt lặp.

## 4. Multi-instance: một loại việc cho nhiều phần tử

### 4.1. Tuần tự và song song

Multi-instance tuần tự có marker ba vạch ngang; song song có ba vạch dọc. Tuần tự xử lý từng instance lần lượt, song song cho phép các instance hoạt động đồng thời. Tài liệu [Camunda: Multi-instance](https://docs.camunda.io/docs/components/modeler/bpmn/multi-instance/) minh họa một instance cho mỗi phần tử của tập đầu vào, cùng cách thu kết quả.

Ví dụ giả lập: tập lô gồm ba phiếu khác nhau, mỗi phiếu có mã và nội dung riêng. Activity/subprocess **“Kiểm tra một phiếu trong lô”** có thể được xem xét như multi-instance. Nó không có nghĩa một phiếu cần ba lần duyệt hoặc ba người có quyền duyệt.

| Lựa chọn | Hệ quả cần làm rõ trong ví dụ lô |
|---|---|
| Tuần tự | Phiếu sau bắt đầu khi instance trước đã hoàn tất theo phạm vi định nghĩa; một phiếu chờ bổ sung có thể giữ cả lô nếu phạm vi instance bao cả chờ |
| Song song | Một phiếu có thể đang chờ trong khi phiếu khác hoàn tất kiểm tra; cần quản lý kết quả và tài nguyên riêng |

Song song không bảo đảm mọi công việc được người thực hiện bắt đầu đúng cùng lúc hoặc lô luôn nhanh hơn. Số người, năng lực xử lý, dữ liệu dùng chung và các phụ thuộc vẫn ảnh hưởng kết quả.

### 4.2. Tập đầu vào và phạm vi một instance

Mô tả ít nhất:

- Tập phần tử lấy từ đâu, được xác định tại thời điểm nào và có được thay đổi giữa chừng không.
- Mỗi phần tử có nhận diện nào; một mã xuất hiện hai lần là chủ ý hay trùng dữ liệu.
- Một instance làm tới kết quả nào: xong kiểm tra một lần gửi hay cả vòng bổ sung đến đủ điều kiện.
- Tập rỗng có được phép không và kết quả của nó có nghĩa gì.
- Kết quả mỗi instance được gắn lại đúng phần tử và phiên bản nào.

Trong ví dụ lô, nếu một instance chỉ thực hiện **một lượt kiểm tra**, kết quả cần bổ sung là một kết quả kiểm tra hoàn tất nhưng phiếu chưa đủ điều kiện định tuyến. “Instance xong” khác “phiếu đã được duyệt”.

Nếu instance bao cả việc chờ bổ sung, lô có thể chưa hoàn tất cho tới khi mọi phần tử đạt điều kiện thoát đã quy định. Đây là lựa chọn phạm vi cần quyết định trước khi so sánh thời gian lô hoặc vẽ điểm đồng bộ.

### 4.3. Điều kiện hoàn tất cả nhóm không được tùy tiện rút gọn

Theo BPMN, `completionCondition` của multi-instance được xét khi một instance hoàn tất; nếu thỏa, các instance còn lại bị hủy và nhóm đi tiếp. Xem [OMG BPMN 2.0.2, mục 13.3.7](https://www.omg.org/spec/BPMN/2.0.2/PDF#page=462).

Vì vậy, điều kiện “chỉ cần một phiếu trong lô xong” có thể bỏ dở việc của các phiếu khác. Chỉ dùng hoàn tất sớm nếu nghiệp vụ đã xác nhận mục tiêu, tác động và cách xử lý phần còn lại. Không dùng tỷ lệ xong 50% hoặc đa số để thay các quy tắc duyệt của từng phiếu.

Trong ví dụ bài học, nếu mục tiêu là thu kết quả kiểm tra cho mọi phiếu trong lô thì cần đủ một kết quả cuối của lượt kiểm tra cho từng phần tử, bao gồm kết quả cần sửa/bổ sung. Không tự đặt điều kiện hoàn tất sớm.

### 4.4. Dữ liệu từng phần tử phải được tách

Không cho các instance cùng ghi một biến “kết quả cuối” rồi lấy giá trị ghi sau cùng làm kết quả cả lô. Cần kết quả gắn mã phiếu/phần tử, nội dung đã kiểm tra và kết luận tương ứng.

Nếu các instance cùng tác động một số dư, một hàng chờ hoặc một đối tượng chung, khả năng chạy song song cần được đánh giá riêng. Marker nhiều thể hiện không tự bảo vệ việc không vượt hạn mức hoặc không tạo trùng. Một instance lỗi cũng cần phạm vi xử lý rõ thay vì mặc nhiên dừng mọi phiếu.

## 5. Xử lý ngoại lệ: nhánh quyết định hay sự kiện?

### 5.1. Kết quả kiểm tra dự kiến thường là nhánh nghiệp vụ

Trong bài toán phiếu, tiền không hợp lệ và chứng từ thiếu là các điều kiện đã có quy tắc xử lý. Có thể mô hình hóa kết quả bằng exclusive gateway và các sequence flow rõ điều kiện. Không bắt buộc dùng BPMN Error chỉ vì người dùng thấy một thông báo lỗi nhập liệu.

Hỏi: “Hoạt động đã tạo ra một kết quả để quyết định đường đi, hay có một sự kiện cần bắt trong khi hoạt động đang thực hiện?” Câu trả lời giúp chọn cách biểu diễn. Tần suất hiếm không tự biến một kết quả thành boundary event; gọi một điều là ngoại lệ trong giao tiếp cũng chưa xác định loại sự kiện BPMN.

### 5.2. Boundary event gắn với hoạt động được theo dõi

Boundary event được đặt trên biên activity. Với các loại hỗ trợ hai cách xử lý, đường viền liền biểu thị ngắt, viền đứt biểu thị không ngắt. Phải biết activity còn đang hoạt động và sự kiện nào nằm trong phạm vi được theo dõi.

| Cách xử lý | Điều cần đọc ở mô hình | Ví dụ minh họa |
|---|---|---|
| Interrupting | Dừng activity đang được gắn sự kiện và chuyển theo đường boundary tương ứng | Hết thời hạn theo chính sách, dừng chờ tự động để chuyển sang người kiểm tra |
| Non-interrupting | Mở thêm đường xử lý; activity đang chờ vẫn tiếp tục | Gửi nhắc khi chờ lâu nhưng vẫn chờ bản gửi bổ sung |

Timer boundary có thể dùng để ngắt khi timeout hoặc nhắc việc mà không ngắt, tùy cấu hình và mục đích. Xem [Camunda: Timer boundary events](https://docs.camunda.io/docs/components/modeler/bpmn/timer-events/#timer-boundary-events).

Ví dụ “nhắc sau 30 phút liên tục” ở bài là chính sách giả lập, không do đề cung cấp. Khi triển khai thật, cần xác nhận mốc bắt đầu, lịch tính thời gian, nhắc một lần hay nhiều lần, đích nhận và việc gì xảy ra nếu ca hoàn tất gần thời điểm timer.

### 5.3. Chọn đúng phạm vi ngắt

Một boundary gắn với activity bên trong subprocess có phạm vi khác boundary gắn trên subprocess bao cả nhóm việc. Đặc biệt, sự kiện ngắt trên thân multi-instance có thể chấm dứt các instance đang hoạt động của nhóm. Không gắn ở cấp ngoài chỉ vì hình dễ vẽ hơn.

Ví dụ yêu cầu “một phiếu thiếu thông tin cần được xử lý riêng, các phiếu khác tiếp tục” không phù hợp với cách ngắt toàn bộ lô mà không có giải thích. Có thể xử lý bên trong instance theo kết quả riêng; nếu muốn dừng cả lô khi một lỗi nghiêm trọng xảy ra thì phải là quyết định nghiệp vụ rõ cùng cách xử lý các phần đã hoàn tất.

Tài liệu [Camunda: Multi-instance — Boundary events](https://docs.camunda.io/docs/components/modeler/bpmn/multi-instance/#boundary-events) mô tả khác biệt ngắt/không ngắt ở cấp multi-instance. Cách giữ hoặc chuyển dữ liệu từng phần cần kiểm chứng theo engine và phạm vi được chọn, không suy rằng mọi kết quả đã có sẽ tự được xuất đủ.

### 5.4. Error event và lỗi kỹ thuật không phải cùng một cơ chế

BPMN Error cần được định nghĩa và phát/bắt theo phạm vi phù hợp. Error boundary là kiểu ngắt; không có lựa chọn “bắt Error nhưng để activity đó tiếp tục như chưa xảy ra”. Tài liệu [Camunda: Error events](https://docs.camunda.io/docs/components/modeler/bpmn/error-events/) cũng phân biệt đường Error được mô hình hóa với cơ chế xử lý vấn đề kỹ thuật của engine.

Ví dụ bổ sung: subprocess phát mã lỗi đã thống nhất `RULE_CONFIGURATION_UNAVAILABLE` khi không thể xác định bộ quy tắc có hiệu lực. Error boundary thích hợp có thể dẫn sang kiểm tra cấu hình; chưa được tạo hàng chờ theo một cấp tự đoán. Đây là chính sách xử lý lỗi giả lập cần xác nhận, không phải dữ kiện về phiếu trong đề.

Một task gặp timeout mạng không tự động phát BPMN Error chỉ vì có biểu tượng tia sét ở biên. Cần chốt cơ chế báo lỗi, retry, kết quả không rõ và quyền can thiệp. Nếu kết quả nghiệp vụ có thể đã xảy ra trước khi mất phản hồi, retry phải bảo vệ việc không tạo tác động lần nữa.

### 5.5. Dừng luồng không tự đảo tác động đã xảy ra

Ngắt một activity hoặc hủy instance còn lại không tự thu hồi email đã gửi, xóa hàng chờ đã tạo hoặc lấy lại tiền đã hoàn. Cần ghi tác động đã phát sinh, kết quả chưa rõ và bước đối soát/khắc phục theo chính sách.

Nếu nghiệp vụ cần bù trừ, BPMN có các cơ chế liên quan compensation, nhưng phải xác định việc bù cụ thể và quyền thực hiện. Không gắn một marker rồi coi mọi thay đổi dữ liệu đã được rollback. Bài này chưa đặt chính sách đảo giao dịch hoặc hủy phiếu.

### 5.6. Event subprocess khi sự kiện thuộc một phạm vi rộng hơn

Nếu một sự kiện cần được xử lý trong suốt một phạm vi process/subprocess, có thể xem xét event subprocess nằm trong phạm vi đó, được kích hoạt bằng sự kiện thay vì đường sequence flow thông thường đi vào. Nó khác subprocess thường được gọi trên đường chính. Xem [Camunda: Event subprocess](https://docs.camunda.io/docs/components/modeler/bpmn/event-subprocesses/).

Ví dụ chức năng theo dõi một yêu cầu kiểm tra bổ sung có thể cần phản ứng khi một sự kiện tới ở nhiều điểm khác nhau. BA phải xác nhận loại sự kiện, phạm vi hiệu lực, ngắt hay không ngắt và số lần có thể kích hoạt. Không thêm event subprocess để né việc làm rõ điểm chờ thực sự của quy trình.

## 6. Ví dụ chính: sửa rồi gửi lại một phiếu

### 6.1. Quy tắc bắt buộc

| Mã | Quy tắc của dữ liệu thực hành |
|---|---|
| R1 | Trước tiên kiểm tra số tiền là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ, đủ chứng từ: dưới 20 triệu đồng chọn trưởng bộ phận; từ 20 triệu đồng chọn giám đốc |
| R4 | Đo thời gian chờ và tỷ lệ sai cấp |

R1–R3 không yêu cầu nhiều người cùng duyệt một phiếu. Không dùng multi-instance trên hai cấp để gửi cùng phiếu tới cả trưởng bộ phận và giám đốc. Chọn cấp là một quyết định theo điều kiện, không phải danh sách người cần xử lý mọi phần tử.

### 6.2. Giả định thêm để mô tả vòng bổ sung

Các giả định sau chỉ phục vụ bài học và cần xác nhận trước khi áp dụng:

| Mã | Giả định |
|---|---|
| A1 | Một process instance giữ cùng mã phiếu qua các vòng sửa trước khi vào hàng; mỗi bản gửi nghiệp vụ mới có mã lần gửi riêng và giữ nội dung đã kiểm tra |
| A2 | Sau khi trả lại, process chờ bản gửi mới có tương quan đúng phiếu; mỗi bản mới được kiểm tra lại từ R1 |
| A3 | Tình trạng chứng từ dùng quyết định đã xác định đủ/thiếu; tải tệp lên chưa tự là đủ và chưa tự kích hoạt gửi lại |
| A4 | Khi đủ điều kiện, tạo đúng một lượt chờ theo cấp đã chọn; phạm vi ví dụ dừng ở kết quả đã vào hàng, chưa quyết định kết quả duyệt cuối cùng |

Một bản truyền lại cùng mã lần gửi do mất phản hồi khác với bản sửa nghiệp vụ mới. Cần quy tắc nhận diện/so nội dung để không tạo thêm vòng hoặc lượt chờ ngoài ý muốn; hợp đồng chi tiết đó chưa có trong dữ kiện phiếu nên phải khai thác riêng.

### 6.3. Cấu trúc vòng quay để dựng bằng BPMN

Dùng pool **Bên đề nghị** và pool **Bên xử lý phiếu** theo lựa chọn minh họa. Bên xử lý có message start event, các activity kiểm tra, exclusive gateway, send task trả kết quả và receive task chờ bản mới.

```text
S: Nhận bản gửi đầu tiên → G0: Điểm gộp → T1: Kiểm tra tiền → G1
G1 [không là số nguyên dương] → T2: Gửi yêu cầu sửa tiền → W1: Chờ bản sửa
W1 [nhận bản mới đúng phiếu] → G0

G1 [số nguyên dương] → T3: Kiểm tra chứng từ → G2
G2 [thiếu] → T4: Gửi yêu cầu bổ sung → W2: Chờ bản bổ sung
W2 [nhận bản mới đúng phiếu] → G0

G2 [đủ] → T5: Chọn cấp theo tiền → G3
G3 [dưới 20 triệu] → T6: Tạo lượt chờ trưởng bộ phận → E1
G3 [từ 20 triệu] → T7: Tạo lượt chờ giám đốc → E2
```

Đây là đặc tả cấu trúc bằng chữ, không phải hình BPMN hoàn chỉnh. Các đường nội bộ là sequence flow; thông điệp từ pool đề nghị tới S/W1/W2 và từ T2/T4 về pool đề nghị là message flow phù hợp. G0 là điểm gộp loại exclusive để các đường thay thế quay về, không là điểm chờ đồng bộ mọi vòng.

Điều kiện trong ngoặc ở W1/W2 diễn tả nhận đúng bản mới; trong sơ đồ thật phải cấu hình điểm nhận, tên message và tương quan phù hợp. Không dựng một sequence flow xuyên hai pool hoặc dùng gateway như nơi trực tiếp nhận message.

Vòng quay phải trở lại T1, vì bản sửa có thể đổi số tiền. Chỉ quay lại T5 sau khi tải chứng từ sẽ bỏ kiểm tra lại nội dung. Với A3, việc nhận “tệp đã tải” chưa thay sự kiện nhận bản gửi bổ sung đủ điều kiện để đánh giá.

E1/E2 chỉ kết thúc process trong phạm vi tiếp nhận đã chọn; phiếu vẫn có vòng đời duyệt phía sau. Nếu cần chờ kết quả duyệt, phải bổ sung yêu cầu và mô hình tương ứng, không tự dùng end event để khẳng định đã duyệt.

### 6.4. Theo một phiếu qua ba vòng

Dữ liệu giả lập bổ sung cho cùng `PH-L01`:

| Lần gửi | Nội dung | Kết quả và việc tiếp theo |
|---|---|---|
| LG-01 | 0 đồng, thiếu chứng từ | Trả sửa tiền; chờ W1; chưa chọn cấp |
| LG-02 | 19.999.999 đồng, thiếu chứng từ | Qua R1, trả bổ sung; chờ W2; chưa chọn cấp |
| LG-03 | 20.000.000 đồng, đủ chứng từ | Kiểm tra lại từ R1; chọn giám đốc; tạo một lượt chờ |

Có ba lượt kiểm tra bản gửi nhưng chỉ một lượt chờ duyệt. Không tạo hàng trưởng bộ phận ở LG-02 vì chứng từ thiếu. Không dùng số tiền 19.999.999 đồng cũ cho LG-03. Tại đúng 20 triệu, cấp đúng là giám đốc.

Nếu người gửi chưa gửi bản tiếp theo, công việc ở W1/W2 chờ theo giả định, không tự lặp lại việc gửi thông báo hoặc chuyển sang cấp duyệt. Số lần tối đa, hủy, thu hồi hay đóng vì không bổ sung là các câu hỏi chưa có chính sách trong đề.

## 7. Ví dụ multi-instance: kiểm tra ba bản gửi độc lập

Để tránh trộn với vòng PH-L01, dùng một **lô độc lập** có ba bản gửi khác nhau:

| Phần tử | Số tiền, đồng | Chứng từ | Kết quả cần có của một lượt kiểm tra |
|---|---:|---|---|
| B-01 | 19.999.999 | Đủ | Đủ điều kiện, chọn trưởng bộ phận |
| B-02 | 20.000.000 | Đủ | Đủ điều kiện, chọn giám đốc |
| B-03 | 30.000.000 | Thiếu | Trả lại bổ sung, chưa chọn cấp |

Giả định bổ sung: tập lô được chốt trước khi kích hoạt multi-instance, các bản có nhận diện riêng, nội dung giữ theo bản gửi. Mỗi instance thực hiện **một lượt kiểm tra và tạo kết quả trả lại hoặc ghi nhận vào đúng hàng**; nó chưa bao vòng chờ người gửi bổ sung của cả phiếu.

Có thể đặt multi-instance cho subprocess **“Xử lý một bản gửi trong lô”**, với biến dữ liệu từng phần tử được tách. Khi mọi phần tử hoàn tất lượt theo phạm vi này, đầu ra của lô gồm ba kết quả: hai phiếu vào hàng đúng cấp và một yêu cầu bổ sung. Lô kiểm tra hoàn tất không có nghĩa cả ba phiếu đã được duyệt, hay B-03 đã đủ chứng từ.

Chọn tuần tự hoặc song song cần xác nhận về tài nguyên và phụ thuộc. Nếu song song, thứ tự hoàn tất B-01/B-02/B-03 không được dùng thay mã phần tử để ghép kết quả. Nếu tuần tự, định nghĩa khi một instance kết thúc để không vô tình giữ B-02 chờ đến lúc B-01 có quyết định cuối ngoài phạm vi.

Nếu B-02 gặp một lỗi đã mô hình hóa, phải biết giữ kết quả B-01 thế nào, B-03 còn tiếp tục không và báo lô ở trạng thái nào. Không ghi lỗi thành “đã duyệt” để đủ ba kết quả; cũng không ngắt toàn bộ lô nếu yêu cầu chỉ xử lý riêng phần tử đó.

## 8. Thêm nhắc việc mà không bỏ điều kiện đầu vào

### 8.1. Phương án timer không ngắt, dùng riêng để minh họa

Giả định đề xuất: khi W2 chờ bản bổ sung liên tục 30 phút, gửi một lời nhắc cho bên đề nghị và vẫn chờ bản mới. Timer là một lần cho mỗi lần W2 được kích hoạt; không mặc nhiên nhắc mỗi 30 phút mãi mãi.

Cấu trúc để dựng bằng BPMN:

```text
W2: Chờ bản bổ sung
  đường bình thường khi nhận bản mới → G0 → kiểm tra lại từ T1
  boundary timer không ngắt, sau 30 phút → N: Gửi nhắc bổ sung → end riêng
```

Boundary timer có viền đứt, gắn W2. Đường nhắc không đi thẳng vào T5/T6/T7; hết thời gian chưa làm chứng từ đủ. Đường nhắc cũng không tự quay vào W2 để tạo thêm một receive task song song cho cùng việc.

Nếu bản bổ sung được nhận trước hạn, W2 kết thúc theo đường nhận và timer gắn với lần chờ đó không còn theo dõi như một hoạt động đang mở. Nếu timer đã kích hoạt, đường nhắc có thể đã chạy; cần chính sách kiểm tra trạng thái trước gửi để hạn chế nhắc không còn phù hợp. Khi sự kiện tới gần cùng thời điểm timer, phải kiểm chứng hành vi thực tế và quy tắc cạnh tranh sự kiện, không giả định hình vẽ tự chọn đúng theo ý người dùng.

Không dùng parallel join đòi token từ cả đường bình thường và đường nhắc: khi bản bổ sung tới sớm, đường nhắc không được tạo nên join đó có thể chờ vô hạn. Nhánh nhắc có thể kết thúc riêng theo phạm vi minh họa; dùng end thông thường cho nhánh, không dùng terminate end làm dừng toàn bộ việc đang chờ ngoài ý muốn.

### 8.2. Phương án ngắt là chính sách khác

Nếu nghiệp vụ thực sự muốn “hết hạn thì dừng cách chờ này và chuyển sang người xử lý hồ sơ quá hạn”, có thể xem xét interrupting timer boundary. Nhưng phải chốt:

- Thời hạn và mốc bắt đầu tính.
- Dừng hoạt động nào, bản bổ sung đến sau được nhận ở đâu.
- Người xử lý tiếp làm gì và có quyền quyết định gì.
- Kết quả hiện tại, lịch sử và các nhắc việc đang chạy được đối soát thế nào.

Không tự đặt timeout thành tự duyệt hoặc tự từ chối. Dữ kiện bắt buộc của bài chưa cung cấp chính sách đó. Đừng đổi viền timer từ đứt thành liền chỉ để giảm số nhắc mà không xem hoạt động đang chờ có bị dừng hay không.

## 9. Thực hiện lại không được tạo thêm tác động nghiệp vụ

### 9.1. Hoàn tiền: hai khoản khác nhau và một bản gửi trùng

Dữ kiện được cung cấp: đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai được gửi trùng. Phải tách:

| Lớp thông tin | Điều cần nhận diện |
|---|---|
| Đơn | Khoản mua và hạn mức liên quan |
| Yêu cầu hoàn | Hai yêu cầu nghiệp vụ khác nhau, theo mã/phạm vi đã xác nhận |
| Lần gửi/tiếp nhận | Có thể có nhiều lần truyền cho cùng yêu cầu |
| Giao dịch tiền | Tác động đã xác nhận, gắn đúng yêu cầu |

Không dùng một loop “hoàn tiền cho tới khi thiết bị nhận được phản hồi” nếu mỗi vòng lại ghi tiền. Mất phản hồi không chứng minh khoản trước chưa được hoàn. Trước khi thử lại, phải có quy tắc tra kết quả, nhận diện cùng yêu cầu và ngăn tác động lần hai.

Nếu hai khoản hợp lệ đã hoàn thành và bản gửi trùng của yêu cầu thứ hai không có tác động mới, tổng đã hoàn là `300.000 + 200.000 = 500.000 đồng`, số còn lại sau hoàn là `900.000 − 500.000 = 400.000 đồng`. Ba lần nhận không thành ba khoản hoàn; số còn lại sau hoàn không phải lợi nhuận.

Nếu một giao dịch chưa có bằng chứng hoàn thành, chưa đủ căn cứ đưa vào số đã hoàn. Nếu đã có tiền ra hai lần, cần ghi nhận sự cố và xử lý theo chính sách; không chỉ sửa biến tổng hoặc hủy process instance rồi khẳng định tiền trùng đã được thu hồi.

### 9.2. API giao hàng: lặp tiếp nhận khác nhiều sự kiện

Tình huống yêu cầu đối soát theo mã vận đơn và mã sự kiện khi dữ liệu đến sai thứ tự, trùng hoặc thất lạc. Một activity nhận message bị kích hoạt nhiều lần không tự xác định đó là các sự kiện mới.

Ví dụ giả lập: nhận `(VD-01, E-02)`, rồi `(VD-01, E-01)`, rồi bản cùng nội dung của `(VD-01, E-02)`. Có ba lần nhận, hai cặp mã phân biệt. Chưa được suy thứ tự nghiệp vụ từ tên mã hoặc thứ tự tiếp nhận; cần căn cứ từ nguồn và quy tắc vòng đời đã xác nhận.

Bản trùng không được tự phát thông báo giao hàng lần hai. Cùng cặp mã khác nội dung cần xử lý xung đột, không âm thầm ghi đè. Nếu nhiều nguồn dùng mã giống nhau, phải làm rõ phạm vi nhận diện.

Một timer hết hạn có thể kích hoạt đối soát theo chính sách giả lập, nhưng chưa chứng minh sự kiện đã mất. Muốn kết luận thiếu, cần biết nguồn nào phải cung cấp sự kiện nào và điều kiện chờ/đối soát. Không suy E-03 thất lạc chỉ từ việc có E-01 và E-02.

### 9.3. Bộ câu hỏi cho một đường retry

1. Đang làm lại thao tác kỹ thuật, một lượt kiểm tra hay tạo yêu cầu nghiệp vụ mới?
2. Kết quả lần trước là đã hoàn tất, thất bại có bằng chứng hay chưa rõ?
3. Mã nào được giữ, mã nào được sinh mới và nội dung có thay đổi không?
4. Điều gì bảo vệ tiền, thông báo, hàng chờ hoặc bản ghi khỏi phát sinh trùng?
5. Khi không thể xác nhận kết quả, ai/cơ chế nào đối soát trước khi cho tiếp tục?
6. Bằng chứng nào cho thấy các lần nhận liên kết cùng kết quả, không chỉ cùng nhãn hiển thị?

Đây là phần cần thiết của tiêu chí xử lý lại. Marker loop, multi-instance, boundary event hoặc engine retry đều không tự trả lời thay hợp đồng nghiệp vụ.

## 10. Dữ liệu và tiêu chí kiểm chứng mô hình

### 10.1. Giữ nhận diện theo các tầng

| Tầng | Dữ liệu gợi ý cần giữ | Câu hỏi được trả lời |
|---|---|---|
| Ca nghiệp vụ | Mã phiếu/yêu cầu/vận đơn | Đây là đối tượng nào? |
| Bản gửi/lần tiếp nhận | Nhận diện, nội dung và mốc nhận | Bản sửa mới hay bản truyền lại? |
| Lượt kiểm tra | Đầu vào, kết quả, quy tắc, thời điểm | Vì sao lặp hoặc rời vòng? |
| Multi-instance | Mã lô, mã phần tử/instance, kết quả riêng | Có bỏ sót hoặc ghép nhầm phần tử không? |
| Ngoại lệ | Loại sự kiện, activity/phạm vi gắn, mốc và đường đã đi | Dừng một phần hay cả nhóm, việc nào còn mở? |
| Tác động | Mã giao dịch, lượt chờ, thông báo và căn cứ | Thực hiện lại có tạo thêm tác động không? |

Không chỉ giữ một biến đếm vòng rồi xóa toàn bộ nội dung trước. Hai vòng có thể có đầu vào khác; cần giải thích vì sao lần mới chọn cấp khác lần cũ. Một instance bị hủy cũng không nên được ghi như đã hoàn thành thành công chỉ để báo đủ số lượng.

### 10.2. Thời gian chờ và tỷ lệ sai cấp

R4 yêu cầu đo; hai định nghĩa sau là **đề xuất cần nghiệp vụ xác nhận**:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Các vòng W1/W2 là chờ sửa/bổ sung, chưa phải lượt chờ duyệt. Một timer nhắc ở W2 không đặt lại hoặc tạo mốc vào hàng. Nếu LG-03 tạo hàng giám đốc lúc 09:45 và người đúng cấp bắt đầu lúc 10:15 cùng ngày thì chờ 30 phút theo thời gian liên tục, không tính từ LG-01.

Cần chốt lịch làm việc hay thời gian liên tục, múi giờ, cách tạo lượt, lượt còn mở và mốc thiếu. Lượt chưa bắt đầu không có thời gian chờ hoàn tất bằng 0; có thể báo tuổi chờ tại thời điểm chốt theo quy ước. Mốc quyết định cuối cùng không thay mốc bắt đầu.

Chỉ số sai cấp dùng cấp thực tế lần đầu, không dùng cấp sau sửa hoặc cấp tính lại đúng. Phiếu số tiền không hợp lệ/thiếu chứng từ mà vẫn vào hàng là vi phạm điều kiện tiếp nhận báo riêng theo định nghĩa này. Mẫu số bằng 0 nghĩa là chưa có tập phiếu để đánh giá, không tự ghi 0%.

### 10.3. Nhóm ca nghiệm thu có giá trị

| Nhóm | Ca phải làm rõ | Kết quả cần kiểm tra |
|---|---|---|
| Vòng kiểm tra | Lần đầu đúng; nhiều lần sửa; bản mới đổi số tiền | Thứ tự R1–R3 được giữ ở mọi vòng, không dùng đầu vào cũ |
| Điểm chờ | Chưa có bản bổ sung; bản tới trước/sau nhắc | Không chạy vòng rỗng, không tạo thêm hàng chỉ vì timer |
| Multi-instance | Một phần tử; nhiều phần tử; tập rỗng/trùng theo hợp đồng | Số instance và kết quả gắn đúng phần tử, không mặc nhiên đủ chứng từ |
| Hoàn tất nhóm | Tất cả xong; một lỗi; đề xuất hoàn tất sớm | Không bỏ dở phần tử ngoài chính sách, không ghi lỗi thành thành công |
| Sự kiện | Không xảy ra; xảy ra khi activity còn mở; tới gần lúc hoàn tất | Đúng phạm vi ngắt/tiếp tục, không chờ token chưa từng được tạo |
| Retry | Mất phản hồi sau tác động; nhận lại cùng mã; cùng mã khác nội dung | Kết quả cũ được đối soát, không tạo tác động trùng hoặc ghi đè xung đột |

Với tập rỗng, engine có thể không tạo instance, nhưng ý nghĩa nghiệp vụ phải được xác nhận: “không có phần tử cần kiểm tra” chưa đồng nghĩa “bộ chứng từ đã đủ”. Mô hình cần giữ kiểm tra điều kiện đầu vào phù hợp với mục tiêu.

Bằng chứng có thể gồm đường đi từng ca, đầu vào và kết quả, số instance hoạt động/hoàn tất/bị hủy, lịch sử sự kiện và các tác động bên ngoài. Sơ đồ đúng hình hoặc mô phỏng một lần thuận lợi chưa đủ chứng minh mọi ca đã được bảo vệ.

## 11. Bài tập thực hành

Làm phần này trước khi xem tự đối chiếu. Không thao tác với giao dịch thật và chưa yêu cầu tạo mô hình chạy được trên engine.

### Bài 1. Chọn mẫu

Đề xuất mẫu cho từng nhu cầu và ghi điều còn cần xác nhận:

1. Một phiếu được sửa rồi kiểm tra lại, chưa biết trước số lần.
2. Một lô có ba bản gửi độc lập, cần một kết quả kiểm tra cho từng bản.
3. Sau 30 phút chờ bổ sung, nhắc một lần nhưng vẫn chờ.
4. Đến hạn theo chính sách, phải ngừng cách chờ hiện tại và chuyển người kiểm tra.
5. Thiết bị truyền lại cùng yêu cầu hoàn vì mất phản hồi.

Vì sao trường hợp 5 không nên được hiểu đơn giản là tạo thêm một instance hoàn tiền?

### Bài 2. Đi theo PH-L01

Dùng LG-01, LG-02, LG-03 ở mục 6. Ghi số lượt kiểm tra, số lượt chờ duyệt và cấp cuối được chọn trong phạm vi. Nếu chỉ quay lại bước chọn cấp sau khi nhận bổ sung thì điều gì có thể sai khi số tiền đã đổi?

Bổ sung một ca độc lập: số tiền 20.000.000,5 đồng, chứng từ đủ. Nó được đi vào bước chọn giám đốc không? Không làm tròn số.

### Bài 3. Phân biệt phạm vi của multi-instance

Với B-01/B-02/B-03 ở mục 7, nếu mỗi instance chỉ bao một lượt kiểm tra/ghi nhận kết quả, nhóm có mấy kết quả, mấy hàng chờ và mấy yêu cầu bổ sung? Nhóm xong có nghĩa B-03 đã đủ chứng từ không?

Nếu đổi phạm vi mỗi instance thành cả vòng chờ sửa tới đủ điều kiện, điều gì thay đổi với lô tuần tự và thời điểm hoàn tất nhóm? Có được đặt điều kiện “một instance xong là xong lô” để làm lô nhanh hơn không?

### Bài 4. Đọc timer và token

W2 bắt đầu chờ lúc 09:00. Timer nhắc một lần sau 30 phút liên tục theo phương án không ngắt.

- Nếu bản bổ sung tới 09:20, kết quả mong đợi là gì?
- Nếu bản tới 09:40, lời nhắc có làm phiếu tự vào hàng duyệt không?
- Vì sao không đưa cả đường nhắc và đường nhận bản mới vào parallel join yêu cầu cả hai?
- Nếu chuyển timer sang ngắt, việc gì cần được xác nhận trước khi dùng?

### Bài 5. Lỗi một phần tử và tác động đã có

Một subprocess multi-instance song song có ba phần tử. Một phần tử đã tạo kết quả, hai phần tử còn hoạt động. Boundary Error ở cấp ngoài của cả multi-instance bắt được lỗi rồi ngắt nhóm. Có thể mô tả đây là “chỉ sửa phần tử lỗi, các phần tử khác tiếp tục” không?

Nếu một thông báo hoặc khoản tiền đã phát sinh trước khi ngắt, việc ngắt có tự đảo tác động không? Nêu dữ liệu/bước cần bổ sung để kiểm chứng kết quả.

### Bài 6. Gửi lại hoàn tiền và API

Với đơn 900.000 đồng, hai khoản 300.000 và 200.000 đồng đã hoàn thành, yêu cầu thứ hai gửi trùng nhưng không có tác động mới: tính tổng đã hoàn và số còn lại. Nêu bằng chứng cần có để kiểm tra không hoàn trùng; mất phản hồi có đủ để kết luận lần trước chưa hoàn không?

Với ba lần nhận VD-01 ở mục 9, đếm sự kiện phân biệt. Có thể lấy lần nhận cuối làm thứ tự nghiệp vụ hoặc dùng timer để khẳng định E-03 mất không?

### Bài 7. Phép đo qua nhiều vòng

LG-01, LG-02 bị trả lại; LG-03 vào hàng 09:45, người đúng cấp bắt đầu 10:15. Tính thời gian chờ lượt duyệt liên tục. Trong tập độc lập có 4 phiếu đủ điều kiện định tuyến lần đầu, 1 phiếu sai cấp rồi sửa, có thêm 1 phiếu thiếu chứng từ vẫn vào hàng. Tính tỷ lệ theo mục 10 và cách báo phiếu thiếu chứng từ.

## 12. Tự đối chiếu

### Bài 1

Trường hợp 1 dùng vòng quay tường minh hoặc standard loop cho đúng phạm vi hoạt động, có điều kiện và điểm chờ. Trường hợp 2 xem xét multi-instance với tập phần tử và kết quả riêng. Trường hợp 3 dùng timer boundary không ngắt theo chính sách nhắc giả lập. Trường hợp 4 có thể dùng timer ngắt, nhưng phải xác nhận phạm vi dừng và xử lý bản tới sau.

Trường hợp 5 là bản truyền lại cần đối soát cùng yêu cầu và kết quả đã có. Tạo thêm instance gây tác động tiền mới có thể hoàn hai lần cho cùng nhu cầu. Cần hợp đồng nhận diện, so nội dung và kiểm tra trạng thái trước khi quyết định tiếp tục.

### Bài 2

PH-L01 có ba lượt kiểm tra và một lượt chờ duyệt, cấp được chọn là giám đốc ở LG-03. LG-01 không qua tiền; LG-02 chưa đủ chứng từ nên chưa chọn trưởng bộ phận. Bản mới phải kiểm tra lại số tiền và chứng từ, không dùng dữ liệu cũ hoặc nhảy tới chọn cấp.

Ca 20.000.000,5 đồng không là số nguyên nên dừng ở R1; chứng từ đủ không làm nó hợp lệ. Không làm tròn để cho đi vào nhánh từ 20 triệu.

### Bài 3

Nhóm một lượt kiểm tra có ba kết quả: hai hàng chờ đúng cấp cho B-01/B-02 và một yêu cầu bổ sung cho B-03. Nhóm kiểm tra xong không có nghĩa B-03 đã đủ chứng từ hoặc các phiếu đã được phê duyệt.

Nếu mỗi instance bao cả chờ sửa, một phần tử chưa gửi bổ sung có thể giữ instance và nhóm chưa xong; với tuần tự còn có thể chưa tới phần tử sau. Điều kiện hoàn tất sớm sẽ hủy các instance còn lại theo ngữ nghĩa tương ứng, nên không dùng chỉ để làm số liệu nhanh hơn. Cần chính sách về mục tiêu và việc còn dở.

### Bài 4

Bản tới 09:20 hoàn tất W2 trước hạn theo đường nhận, trở lại kiểm tra từ T1; timer của lần chờ đó không còn như một lịch nhắc cho hoạt động còn mở. Nếu tới 09:40, nhánh nhắc có thể chạy từ sau 09:30 nhưng W2 vẫn chờ; khi bản tới, kiểm tra lại toàn bộ. Nhắc không chứng minh chứng từ đủ, chưa chọn cấp chỉ vì hết giờ.

Parallel join đòi cả hai đường có thể kẹt khi bản tới sớm và nhánh nhắc chưa từng được tạo. Nhánh nhắc phải có phạm vi kết thúc phù hợp. Nếu chuyển sang timer ngắt, cần chính sách dừng chờ, người xử lý tiếp, nhận bản muộn, lịch thời gian và tác động liên quan. Không tự duyệt hoặc tự từ chối.

### Bài 5

Không đúng: boundary ngắt cấp ngoài tác động cả thân multi-instance, nên không thể đồng thời mô tả hai phần tử còn hoạt động vẫn tiếp tục như trước. Nếu yêu cầu xử lý riêng lỗi từng phần tử, cần đặt đường xử lý ở đúng phạm vi và xác định kết quả riêng/điều kiện nhóm.

Ngắt không tự thu hồi tác động đã phát sinh. Cần nhận diện phần tử, sự kiện lỗi, trạng thái trước/sau, kết quả từng phần, lịch sử thông báo/giao dịch và chính sách đối soát/khắc phục. Chưa được ghi “rollback thành công” chỉ vì process không còn hoạt động.

### Bài 6

Tổng đã hoàn là 500.000 đồng, còn lại 400.000 đồng. Cần mã yêu cầu, nội dung, liên kết giao dịch, bằng chứng xác nhận và số lần tiền ra cho yêu cầu thứ hai; chỉ nhìn tổng cuối hoặc cùng nhãn phản hồi chưa đủ. Mất phản hồi không chứng minh giao dịch chưa xảy ra.

Ba lần nhận VD-01 có hai cặp mã sự kiện phân biệt. Thứ tự nhận và tên E-01/E-02 chưa tự là thứ tự nghiệp vụ. Timer chỉ có thể kích hoạt đường kiểm tra theo chính sách; muốn kết luận mất phải có kỳ vọng sự kiện từ nguồn và điều kiện đối soát đã xác nhận.

### Bài 7

Lượt duyệt chờ 30 phút, không tính từ LG-01 vì các vòng trước là sửa/bổ sung chưa vào hàng duyệt. Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%`, dù đã sửa. Phiếu thiếu chứng từ vào hàng được báo riêng là vi phạm điều kiện tiếp nhận, không thêm vào mẫu số đủ điều kiện. Nếu mẫu số bằng 0 thì chưa có tập dữ liệu để đánh giá tỷ lệ.

## 13. Bàn giao mô hình để người khác kiểm tra lại được

Kèm sơ đồ hoặc đặc tả cấu trúc với phạm vi một lượt, tập phần tử, điều kiện lặp/thoát, dữ liệu từng instance, sự kiện ngoại lệ và phạm vi ngắt. Phần thời hạn, giới hạn vòng, quyền xử lý và kết quả chưa được cung cấp phải giữ rõ là đề xuất hoặc câu hỏi mở.

Khi trao đổi, theo một phiếu qua nhiều bản gửi, theo một lô tới đủ kết quả và theo một sự kiện tới lúc xử lý ngoại lệ. Hỏi ở mỗi điểm: việc gì đang hoạt động, dữ liệu thuộc ai, điều gì được tạo thêm và điều gì vẫn còn mở. Cách đọc đó giúp phát hiện vòng lặp thiếu điểm chờ, hoàn tất nhóm quá sớm và retry gây tác động trùng trước khi dùng mô hình cho thiết kế hoặc nghiệm thu.