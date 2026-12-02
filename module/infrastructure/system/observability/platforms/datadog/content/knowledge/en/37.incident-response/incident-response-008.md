# Tạo postmortem và phân biệt nguyên nhân với tương quan

Một hệ thống vừa phục hồi không có nghĩa nhóm đã hiểu vì sao nó hỏng. Đường lỗi giảm sau rollback, CPU tăng cùng độ trễ hoặc một deployment xuất hiện ngay trước incident đều là manh mối. Nếu biến các manh mối đó thành kết luận quá sớm, postmortem có thể dẫn tới hành động không ngăn được lần tái diễn tiếp theo.

Bài học thuộc chương **Ứng phó sự cố**, hướng dẫn xây dựng postmortem trong bối cảnh Datadog bằng metrics, logs, APM traces, timeline và bằng chứng thay đổi. Trọng tâm là lập luận có thể kiểm tra: điều gì đã xảy ra, cơ chế nào giải thích được, còn điều gì chưa biết và việc nào sẽ cải thiện hệ thống. Tất cả dữ liệu, service và thời điểm minh họa đều tự dựng cho lab; bài không tạo tài liệu trên tài khoản thật hoặc gửi nội dung cho người khác.

## 1. Postmortem ghi lại sự cố để cải thiện hệ thống

Postmortem là tài liệu tổng hợp tác động, diễn biến, phân tích và hành động sau sự cố. Nó cần giúp người không tham gia incident hiểu được bối cảnh và lý do của các quyết định.

Một tài liệu hữu ích trả lời được:

- Người dùng hoặc nghiệp vụ chịu tác động gì, trong phạm vi nào?
- Điều gì quan sát được và từ nguồn nào?
- Những cơ chế hoặc điều kiện nào góp phần tạo ra tác động?
- Vì sao phát hiện, phối hợp hoặc phục hồi diễn ra như đã thấy?
- Việc cụ thể nào giúp giảm khả năng tái diễn hoặc giảm hậu quả?

Google SRE khuyến khích postmortem tập trung vào các yếu tố góp phần và điều kiện hệ thống thay vì quy lỗi cá nhân. Cách tiếp cận này giúp thu thập bối cảnh của quyết định tại thời điểm ứng phó. [Google SRE: Postmortem Culture](https://sre.google/sre-book/postmortem-culture/)

Không đổ lỗi không có nghĩa bỏ qua hành động. Cần ghi trung thực ai thực hiện việc gì khi cần truy vết, nhưng giải thích bằng dữ kiện và điều kiện làm việc thay cho phán xét động cơ.

Ví dụ “người trực làm sai” chưa giúp hệ thống tốt hơn. “Runbook thiếu điều kiện kiểm tra region, giao diện chỉ hiện mặc định toàn bộ service, nên bước giảm tải được áp dụng rộng hơn dự kiến” chỉ ra các điểm có thể xác minh và cải thiện.

## 2. Chọn cấu trúc trước khi gom mọi biểu đồ

Một cấu trúc tự dựng cho bài học:

| Phần | Nội dung cần có |
|---|---|
| Tóm tắt | Triệu chứng, tác động, thời gian và tình trạng sau ứng phó |
| Bối cảnh hệ thống | Luồng chức năng, dependency và điều kiện liên quan |
| Impact | Đối tượng, đơn vị đo, mẫu số, phạm vi và độ chắc chắn |
| Timeline | Sự kiện, quan sát, quyết định và bằng chứng theo thời gian |
| Phân tích | Giả thuyết, cơ chế, bằng chứng ủng hộ/phản bác |
| Các yếu tố góp phần | Điều kiện làm lỗi xảy ra, lan rộng hoặc khó xử lý |
| Phản hồi ứng phó | Điều hiệu quả, điều gây chậm, điều còn thiếu |
| Hành động | Người phụ trách, ưu tiên, mốc xem lại và điều kiện xác minh |
| Giới hạn | Dữ liệu thiếu, giả định và câu hỏi chưa giải quyết |

Bảng là đề xuất viết tài liệu, không phải danh sách field bắt buộc của Datadog.

Tóm tắt nên đứng vững ngay cả khi người đọc không mở các link. Ví dụ “checkout timeout trong một nhóm request tại region lab-a, đã giảm thiểu và còn việc đối chiếu giao dịch” có ý nghĩa hơn “xem dashboard đính kèm”.

Không chép toàn bộ chat vào phần phân tích. Giữ timeline đủ để tái dựng diễn biến và liên kết tới nguồn khi cần, sau đó giải thích các kết luận quan trọng bằng ngôn ngữ rõ ràng.

## 3. Lập hồ sơ bằng chứng có thể đọc lại

Một ảnh biểu đồ đẹp chưa đủ để tái lập câu hỏi đã hỏi. Mỗi bằng chứng cần được gắn với phạm vi và cách đo.

Mẫu hồ sơ lab:

```text
Mã bằng chứng: E-01
Nguồn: metric request checkout trong môi trường lab
Cửa sổ: 2026-11-29 09:00–09:20 +07:00
Bộ lọc: service=checkout-lab, env=prod, region=lab-a
Phép tổng hợp và đơn vị: số request timeout / tổng request cùng tập
Kết quả quan sát: 90 / 600 request trong cửa sổ được chỉ định
Giới hạn: chưa quy đổi thành người dùng duy nhất hoặc đơn hàng duy nhất
Liên kết: truy vấn/biểu đồ tương ứng trên môi trường được phép xem
```

Tên bộ lọc trong mẫu là mô tả phạm vi, không phải câu query cho một loại dữ liệu cụ thể. Cú pháp thực tế khác nhau giữa metrics, logs và traces.

Các nhóm nguồn thường hữu ích:

| Nguồn | Câu hỏi có thể hỗ trợ | Giới hạn cần ghi |
|---|---|---|
| Metrics | Mức độ, thời gian và phạm vi suy giảm | Aggregation, đơn vị, khoảng trống và thay đổi mẫu số |
| Logs | Điều gì xảy ra ở một thành phần | Không phải mọi request đều có log đầy đủ |
| Traces | Đường đi và thời gian trong request được quan sát | Coverage, sampling, thiếu span hoặc instrumentation |
| Dữ liệu thay đổi | Version, cấu hình, rollout, thời điểm áp dụng | Thời điểm bắt đầu rollout khác lúc mọi instance có hiệu lực |
| Nguồn nghiệp vụ | Kết quả đơn hàng/giao dịch trong phạm vi được phép | Độ trễ cập nhật, cách đối chiếu và tính duy nhất |
| Timeline ứng phó | Nhóm đã biết và đã làm gì | Thời điểm ghi chú có thể sau thời điểm sự kiện |

Không coi “không tìm thấy log” là “không có lỗi” khi chưa biết nguồn có ghi nhận được trường hợp đó không.

Giữ phần chứng minh tối thiểu cần thiết cho các quyết định; không bật thu thập toàn bộ tín hiệu vô thời hạn để thay cho việc xác định câu hỏi. Khoảng dữ liệu, quyền xem và chi phí thu thập là các điều kiện vận hành cần tính tới khi thiết kế bằng chứng.

## 4. Timeline phải phân biệt sự kiện và lúc biết sự kiện

Trong Datadog, timeline chứa diễn biến incident và có thể thêm responder note với timestamp phù hợp. [Tài liệu Incident Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

Một timeline phân tích nên cho biết cả điều xảy ra và bằng chứng giúp nhóm biết điều đó. Ví dụ tự dựng:

| Thời điểm +07:00 | Sự kiện/quan sát | Khi ghi nhận hoặc xác minh | Nguồn |
|---|---|---|---|
| 09:00 | Rollout version B bắt đầu | Có log thay đổi lúc 09:00 | E-02 |
| 09:03 | Bắt đầu thấy queue wait tăng trong tập lab | Xác minh sau qua dữ liệu đã lưu | E-03 |
| 09:07 | Monitor báo checkout timeout | Nhóm biết lúc 09:07 | E-01 |
| 09:10 | Nhóm nghi ngờ liên quan rollout | Ghi giả thuyết lúc 09:10 | Ghi chú H-01 |
| 09:15 | Bắt đầu giảm thiểu | Ghi hành động cùng thời điểm | E-04 |
| 09:20 | Chỉ số trở về mức chấp nhận trong tập kiểm tra | Xác minh qua các nguồn được chỉ định | E-05 |

“Nhóm nghi ngờ rollout lúc 09:10” là một sự kiện trong quá trình ứng phó, không tự là kết luận rollout gây lỗi.

Ghi đủ ngày và timezone. Nếu đồng hồ, ingestion hoặc bucket thời gian chỉ cho phép độ chính xác theo phút, không suy ra thứ tự từng giây từ một biểu đồ đã tổng hợp.

Khi sửa lại mốc sau điều tra, giữ căn cứ. Đừng làm timeline trông như người trực đã biết thông tin mà lúc đó chưa thể biết.

## 5. Tương quan và nguyên nhân trả lời hai câu hỏi khác nhau

**Tương quan** nói rằng các đại lượng hoặc sự kiện biến đổi cùng nhau theo một mẫu quan sát. **Quan hệ nhân quả** nói về việc thay đổi một yếu tố sẽ tạo khác biệt ở yếu tố khác trong những điều kiện được nêu.

Trong vận hành:

- “CPU và latency cùng tăng” mô tả một quan sát.
- “CPU cao làm request chậm qua cơ chế thiếu thời gian xử lý” là một giả thuyết cơ chế.
- “Giới hạn CPU là yếu tố gây tăng latency trong tình huống này” là kết luận cần bằng chứng tương ứng.

Google SRE lưu ý các tín hiệu cùng biến động có thể có nguyên nhân chung hoặc chỉ trùng hợp. Quy trình troubleshooting cần đặt giả thuyết và tìm bằng chứng kiểm tra, thay vì dừng ở hai đường biểu đồ giống nhau. [Google SRE: Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/)

Ví dụ giả thuyết tự dựng:

```mermaid
flowchart LR
    T["Traffic tăng"] --> C["CPU tăng"]
    T --> Q["Hàng đợi dài hơn"]
    Q --> L["Latency tăng"]
```

Trong mô hình này, traffic có thể giải thích cả CPU và latency. Chỉ nhìn CPU–latency chưa phân biệt được việc CPU là nguyên nhân trực tiếp, một phần cơ chế hoặc chỉ cùng phản ánh tải tăng.

Sơ đồ là cách ghi giả thuyết, không phải bằng chứng các mũi tên đã đúng. Mỗi mũi tên quan trọng cần cơ chế và dữ liệu hỗ trợ.

Nghiên cứu gốc của Judea Pearl phân biệt câu hỏi quan sát với câu hỏi về can thiệp và nhấn mạnh vai trò của giả định khi suy luận nhân quả. Trong postmortem, điều thực dụng cần giữ là: biểu đồ không tự cung cấp mọi giả định cần để kết luận nguyên nhân. [Pearl: Causal inference in statistics—An overview](https://escholarship.org/uc/item/1sv6k47m)

## 6. Phân loại quan sát, giả thuyết và kết luận

Một cách ghi nhận tự dựng:

| Loại phát biểu | Ví dụ | Cần bổ sung gì? |
|---|---|---|
| Quan sát | Timeout tăng sau lúc rollout B bắt đầu | Nguồn, phạm vi, cửa sổ và độ chính xác thời gian |
| Giả thuyết | B có thể làm pool kết nối nhỏ hơn | Cấu hình thực tế, cơ chế chờ và điều kiện thay thế |
| Bằng chứng ủng hộ | Instance B có pool nhỏ hơn và queue wait cao | Kiểm tra mức tương đồng của tải và môi trường |
| Bằng chứng phản bác | Một nhóm B có cấu hình cũ không tăng wait | Xác minh nhóm đó có thực sự so sánh được không |
| Kết luận có giới hạn | Cấu hình pool là yếu tố góp phần trong điều kiện tải đã tái hiện | Nêu giới hạn tái hiện, yếu tố còn chưa rõ |
| Chưa xác định | Chưa chứng minh nguồn CPU tăng | Ghi câu hỏi và cách kiểm tra tiếp |

Không cần gán phần trăm độ tin cậy nếu không có phương pháp hiệu chỉnh phù hợp. Các nhãn “đã xác nhận trong phạm vi”, “được hỗ trợ nhưng còn giới hạn”, “chưa xác định” thường rõ hơn một con số tự chọn như 97%.

Một kết luận tốt chỉ mạnh tới mức bằng chứng cho phép. Có thể chắc rằng người dùng bị timeout trong một cửa sổ nhưng chưa chắc cơ chế nào tạo ra nó; hai mức chắc chắn này phải được giữ riêng.

Khi bằng chứng mới trái với giả thuyết ban đầu, cập nhật phân tích và nêu điều đã thay đổi. Giữ lại giả thuyết bị bác bỏ nếu nó giải thích một quyết định ứng phó hoặc giúp nhóm sau tránh điều tra lặp lại.
## 7. So sánh cùng loại request trước khi quy cho version

Một version có tỷ lệ lỗi tổng cao hơn chưa chắc là version đó gây lỗi. Nhóm request có thể khác về route, tenant, region hoặc tải.

Dữ liệu tự dựng:

| Version | Nhóm route | Request | Lỗi | Tỷ lệ lỗi |
|---|---|---:|---:|---:|
| A | Route nhẹ | 900 | 9 | 1% |
| A | Route nặng | 100 | 20 | 20% |
| B | Route nhẹ | 100 | 1 | 1% |
| B | Route nặng | 900 | 180 | 20% |

Tổng của A là 29/1.000 = 2,9%; tổng của B là 181/1.000 = 18,1%. Nhưng trong từng nhóm route, tỷ lệ của A và B giống nhau. Chênh lệch tổng có thể được giải thích bằng cơ cấu request trong dữ liệu lab, chưa chứng minh lỗi do version B.

Khi so sánh cohort, ghi điều kiện tương đồng cần thiết: cùng chức năng, environment, region, cửa sổ, loại dữ liệu và cách đếm. Cũng phải hỏi vì sao request được đưa vào từng cohort; việc định tuyến có thể phụ thuộc vào điều đang gây lỗi.

Không phải cứ chia theo nhiều tag là có một so sánh nhân quả đúng. Có thể còn khác biệt chưa đo, thiếu dữ liệu hoặc điều kiện bị tác động bởi chính sự cố. Cách chia nhóm phải gắn với câu hỏi và hiểu biết hệ thống.

Phát biểu phù hợp:

```text
Trong số request đã ghi nhận, version B có tỷ lệ lỗi tổng cao hơn A.
Sau khi chia theo loại route trong ví dụ lab, chưa thấy chênh lệch tỷ lệ.
Cần kiểm tra phân phối tải và cơ chế định tuyến trước khi quy chênh lệch cho version.
```

Bảng này là bài toán minh họa, không phải kết quả đo từ Datadog hoặc bằng chứng version mới luôn vô hại.

## 8. Tìm cơ chế, không chỉ tìm thời điểm gần nhau

Một giả thuyết nguyên nhân cần giải thích được đường đi từ thay đổi tới tác động.

Giả thuyết lab:

```mermaid
flowchart LR
    V["Cấu hình đi cùng version B"] --> P["Giới hạn pool nhỏ hơn"]
    P --> W["Request phải chờ connection"]
    W --> T["Checkout vượt deadline"]
    T --> R["Retry tăng trong cửa sổ sau"]
    R --> C["Tải xử lý / CPU tăng thêm"]
```

Sơ đồ đưa ra các câu hỏi kiểm tra:

1. Giá trị pool thực sự được áp dụng là gì, trên instance nào và từ lúc nào?
2. Trong cùng điều kiện tải, pool có chạm giới hạn và queue wait tăng không?
3. Timeout xuất hiện ở đoạn chờ phù hợp với cơ chế đó không?
4. Request không đi qua pool này có cùng triệu chứng không?
5. Retry có bắt đầu sau timeout và có đủ bằng chứng góp thêm tải không?

CPU tăng có thể là một phần hậu quả sau retry, không nhất thiết là sự kiện khởi đầu. Một biểu đồ tổng hợp thô có thể làm cả hai trông như xảy ra đồng thời.

Mỗi nguồn có vai trò riêng: metrics hỗ trợ mức và diễn biến; logs có thể ghi cấu hình áp dụng; traces hỗ trợ đường đi request được quan sát; dữ liệu thay đổi cho biết phiên bản/cấu hình nào hiện diện. Không có nguồn nào tự trả lời mọi câu hỏi.

Nếu một span gọi dependency dài, cần xem span đó bao gồm thời gian gì. Đừng tự kết luận database thực thi chậm khi phần lớn thời gian có thể là chờ kết nối hoặc chờ ở phía ứng dụng.

Trong postmortem, liên kết từng bước cơ chế với bằng chứng. Bước nào chưa đo được thì giữ như khoảng hở hoặc giả thuyết, thay vì vẽ liền mũi tên rồi gọi toàn bộ là đã chứng minh.

## 9. Rollback thành công giúp giảm thiểu nhưng chưa tách mọi nguyên nhân

Giả sử lúc 09:15 nhóm cùng làm ba việc:

```text
- Rollback version B.
- Tăng số worker.
- Chuyển bớt traffic khỏi region lab-a.
```

Sau đó timeout giảm lúc 09:20. Có thể ghi “tác động giảm sau nhóm biện pháp này”. Chưa đủ để ghi “rollback chứng minh B là nguyên nhân duy nhất”.

Những thay đổi diễn ra cùng nhau khó tách hiệu quả của từng thay đổi. Tải tự giảm, cache ấm dần hoặc một dependency phục hồi cũng có thể góp phần vào kết quả.

Can thiệp có kiểm soát là một dạng bằng chứng hữu ích, nhưng vẫn cần nêu điều gì được thay đổi, điều gì giữ ổn định và giới hạn quan sát. Suy luận từ quan sát hoặc can thiệp đều phụ thuộc các giả định phù hợp với câu hỏi. [Pearl: giả định trong suy luận nhân quả](https://escholarship.org/uc/item/1sv6k47m)

Sau khi ổn định, một kế hoạch lab được phép có thể so sánh cấu hình pool trong môi trường cô lập với tải mô phỏng đã định nghĩa. Không tái tạo lỗi trên production chỉ để có một kết luận mạnh hơn cho tài liệu.

Một phép tái hiện hỗ trợ cơ chế trong điều kiện đã thử; nó không tự chứng minh mọi instance production hoặc mọi khách hàng trải qua đúng cùng cơ chế. Cần đối chiếu với bằng chứng incident.

Nếu không thể tách được tác động của từng biện pháp, ghi rõ giới hạn đó. Một kết luận còn điều kiện vẫn tốt hơn một câu chắc chắn vượt bằng chứng.

## 10. Giữ nhiều giả thuyết và điều kiện bác bỏ

Một bảng giả thuyết giúp tránh chọn hết dữ liệu có lợi cho câu chuyện đã thích.

Ví dụ tự dựng:

| Giả thuyết | Dự đoán cần kiểm tra | Bằng chứng còn thiếu hoặc phản bác |
|---|---|---|
| H1: cấu hình pool nhỏ gây chờ | Cấu hình hiệu lực thay đổi; queue wait tăng đúng tập chịu tác động | Một nhóm có pool cũ không gặp triệu chứng; cần so tải |
| H2: traffic thay đổi là yếu tố chính | Lưu lượng hoặc cơ cấu request tăng ở tập liên quan | Có hay không lỗi ở cohort cùng tải/cấu hình cũ? |
| H3: database thực thi chậm | Có thay đổi thời gian xử lý phù hợp ở database | Trace dài nhưng thời gian thực thi ổn định sẽ làm giả thuyết yếu đi |
| H4: mất mạng giữa hai thành phần | Có bằng chứng kết nối, retransmit hoặc timeout phù hợp | Dữ liệu mạng chưa đủ bao phủ thì chưa loại trừ được |
| H5: instrumentation thay đổi | Biến động đo có thể không đi kèm tác động nghiệp vụ | Cần đối chiếu nguồn nghiệp vụ độc lập |

Bảng là kế hoạch kiểm tra, không phải công cụ Datadog đã tự tạo hoặc kết luận H1 đúng.

Với mỗi giả thuyết, hỏi: nếu nó sai, dữ kiện nào có thể làm chúng ta nhận ra? Nếu mọi dữ kiện đều được giải thích lại để giữ giả thuyết, lập luận đó khó kiểm tra.

Không xem việc “chưa tìm thấy bằng chứng phản bác” là xác nhận, nhất là khi nguồn cần thiết không được thu thập. Dữ liệu thiếu cần hiện diện trong bảng, không biến mất khỏi tài liệu.

Google SRE mô tả troubleshooting như quá trình đề xuất rồi kiểm tra giả thuyết bằng quan sát hoặc thay đổi có kiểm soát. Bảng trên là cách áp dụng riêng cho tình huống bài học. [Google SRE: phương pháp kiểm tra giả thuyết](https://sre.google/sre-book/effective-troubleshooting/)

## 11. Tách trigger, cơ chế và yếu tố góp phần

Một incident có thể có nhiều yếu tố cần cải thiện. Chỉ ghi “deployment gây lỗi” thường bỏ qua điều kiện khiến lỗi xảy ra hoặc lan rộng.

Phân tích lab có thể tách:

| Thành phần | Ví dụ tự dựng |
|---|---|
| Trigger | Cấu hình mới bắt đầu được áp dụng trong rollout |
| Cơ chế lỗi | Pool không đủ trong điều kiện tải liên quan, request chờ và vượt deadline |
| Điều kiện cho phép | Thiếu validation giá trị cấu hình và thử tải cho đường đi trọng yếu |
| Yếu tố khuếch đại | Retry làm tăng công việc trong cửa sổ sau |
| Yếu tố kéo dài | Dashboard mặc định không tách queue wait và execution time |
| Giảm thiểu | Nhóm thay đổi làm giảm tải hoặc thay cấu hình |
| Phòng ngừa | Kiểm tra cấu hình, giới hạn lan rộng và xác minh dưới tải phù hợp |

Đây là cách phân tích khi dữ liệu hỗ trợ từng hàng, không phải mọi sự cố đều phải có đủ bảy hàng.

Cần tránh chuỗi giải thích dừng ở “người A đổi cấu hình”. Hỏi tiếp vì sao thay đổi đó được hệ thống chấp nhận, bằng chứng trước rollout có đủ không, phạm vi áp dụng được giới hạn thế nào và người trực nhìn thấy điều gì.

Cũng không nhất thiết phải ép toàn bộ incident về một root cause duy nhất. Nếu nhiều điều kiện tương tác, mô tả tương tác và bằng chứng. Nếu nguyên nhân chưa xác định, có thể đề xuất cải thiện phát hiện hoặc giảm hậu quả trong khi tiếp tục điều tra.

## 12. Tạo bản nháp postmortem trong Datadog

Theo tài liệu hiện hành, sau khi incident Resolved, mở **Post-Incident**, chọn template rồi **Generate Postmortem**. Tài liệu được tạo ở destination của template và liên kết với incident. Quyền tạo là Incidents Write; xem Notebook cần Notebooks Read. [Tài liệu Incident Postmortems](https://docs.datadoghq.com/incident_response/incident_management/post_incident/postmortems/)

Trước thao tác trên môi trường được phép, chuẩn bị:

1. Incident đúng và các trường tác động đã được xác minh tới mức đang biết.
2. Timeline có các mốc cần thiết, nêu rõ giả thuyết chưa kết luận.
3. Template và nơi lưu phù hợp với đối tượng đọc.
4. Owner hoàn thiện bản nháp và đầu mối cung cấp bằng chứng.
5. Quyền xem tài liệu đích và các liên kết quan trọng.

Đây là bước chuẩn bị nội dung; không chuyển incident sang Resolved chỉ để xuất hiện nút tạo tài liệu nếu điều kiện kết thúc ứng phó chưa đạt.

Datadog dùng template variables để điền dữ liệu incident vào postmortem. Ví dụ `{{incident.title}}`, `{{incident.severity}}` và `{{incident.commander}}` lấy các thông tin tương ứng; chúng không tự xác minh tính đúng của dữ liệu nguồn. [Tài liệu Postmortem Templates](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/templates/#postmortems)

Khi bản nháp được tạo, đọc lại các phần tự điền và nguồn. Một mô tả Root Cause được ghi vội trong lúc ứng phó có thể vẫn chỉ là giả thuyết; đừng coi nó thành kết luận chỉ vì đã đi vào template.

## 13. Template hỗ trợ cấu trúc, không thay cho lập luận

Một đoạn template minh họa:

```text
Tiêu đề: {{incident.title}}
Mức nghiêm trọng: {{incident.severity}}
Đầu mối điều phối: {{incident.commander}}

Tóm tắt tác động:
Bằng chứng và phạm vi:
Timeline:
Giả thuyết và kết quả kiểm tra:
Cơ chế được hỗ trợ / yếu tố góp phần:
Giới hạn và câu hỏi mở:
Hành động và điều kiện xác minh:
```

Phần sau các variable là cấu trúc tự dựng, chưa phải template đã lưu. Chọn biến thực tế từ tài liệu và giao diện hiện hành thay vì tự đặt tên biến cho thông tin chưa tồn tại.

Trong Datadog Notebooks, `{{incident.card}}` tạo thẻ tự cập nhật; `{{incident.follow-ups}}` hiển thị danh sách follow-up. Hai khả năng này được tài liệu giới hạn cho Notebook. Vì vậy cần phân biệt phần nội dung có thể thay đổi với bản ghi phân tích tại thời điểm review. [Tài liệu template variables cho postmortem](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/templates/#template-variables-for-postmortems)

Nếu dùng các biến AI, nội dung là gợi ý để chấp nhận, sửa hoặc loại bỏ. Một câu tóm tắt trôi chảy chưa chứng minh quan hệ nhân quả; đối chiếu với nguồn và giữ câu hỏi còn mở. [Tài liệu AI variables](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/templates/#template-variables-for-postmortems)

Tài liệu lưu ý biến AI được điền khi tạo từ Post-Incident; đường Generate postmortem qua Workflow action để các biến này rỗng. Không dùng hai đường tạo như thể nội dung đầu ra luôn giống nhau. [Tài liệu tạo postmortem bằng Workflow](https://docs.datadoghq.com/incident_response/incident_management/post_incident/postmortems/#generate-a-postmortem-with-workflow-automation)

Bài thực hành chỉ cần bản nháp có cấu trúc và bằng chứng. Không cần bật AI, nối integration hoặc xây workflow để hiểu cách viết postmortem đúng mức kết luận.
## 14. Chuyển phát hiện thành hành động có thể xác minh

Mỗi action nên chỉ ra khoảng hở cần cải thiện, người phụ trách và cách biết công việc đã có hiệu quả. Một câu như “cẩn thận hơn khi deploy” khó kiểm tra và vẫn để cùng điều kiện hệ thống tồn tại.

Mẫu action lab:

| Loại | Hành động tự dựng | Điều kiện xác minh dự kiến |
|---|---|---|
| Ngăn điều kiện lỗi | Bổ sung validation cấu hình pool theo contract đã thống nhất | Giá trị ngoài phạm vi bị chặn ở đường áp dụng cấu hình liên quan |
| Phát hiện sớm | Quan sát queue wait và mức dùng pool cho service liên quan | Một tình huống lab đã biết được phát hiện đúng và có đủ ngữ cảnh |
| Giới hạn hậu quả | Rà soát giới hạn retry và timeout giữa các tầng | Dưới tình huống lỗi mô phỏng được phép, không khuếch đại tải vượt mục tiêu |
| Hỗ trợ giảm thiểu | Bổ sung runbook kiểm tra phạm vi trước thao tác | Người trực lab thực hiện được với quyền, dữ liệu và giới hạn rõ |
| Cải thiện bằng chứng | Ghi giá trị cấu hình hiệu lực cùng version phù hợp | Có thể đối chiếu instance/version/cấu hình trong tình huống cần điều tra |

Các hành động là đề xuất từ mô hình lab, không phải khuyến nghị áp dụng cùng một giá trị pool, retry hay timeout cho mọi hệ thống. Chọn thiết kế theo cơ chế và điều kiện đã xác minh.

Mỗi action nên có:

```text
Khoảng hở cần giải quyết:
Chủ sở hữu:
Ưu tiên và lý do:
Phạm vi thay đổi:
Mốc xem lại / hạn dự kiến:
Điều kiện chấp nhận:
Bằng chứng xác minh:
Phụ thuộc hoặc rủi ro cần đánh giá:
Liên kết công việc:
```

Hoàn thành một ticket chưa tự chứng minh đạt mục tiêu. Nếu công việc là “thêm metric”, cần biết metric đó giúp trả lời câu hỏi nào và đã xuất hiện đúng ở phạm vi cần theo dõi hay chưa.

Datadog hỗ trợ quản lý incident follow-ups trong Post-Incident và hiển thị chúng trong postmortem Notebook qua biến tương ứng. Có thể dùng khả năng đó để liên kết phân tích với công việc thực tế, theo cấu hình của tổ chức. [Tài liệu Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

Ưu tiên một tập action có giá trị và có người thực hiện. Danh sách dài nhưng không được theo dõi làm tài liệu trông đầy đủ trong khi khoảng hở quan trọng vẫn còn.

## 15. Ví dụ kết luận đầy đủ nhưng có giới hạn

Phần này bổ sung dữ kiện **giả định** cho cùng tình huống checkout; không phải kết quả kiểm thử hoặc điều tra thật.

### 15.1. Bằng chứng được cung cấp trong lab

| Mã | Dữ kiện tự dựng |
|---|---|
| E-01 | Timeout tăng trong tập request checkout đã xác định |
| E-02 | Rollout B bắt đầu trước cửa sổ lỗi |
| E-03 | Giá trị pool hiệu lực ở tập instance liên quan đổi từ cấu hình cũ sang cấu hình nhỏ hơn |
| E-04 | Queue wait tăng ở đường đi dùng pool đó; chưa thấy tăng tương ứng ở thời gian thực thi database trong tập đã đo |
| E-05 | Tác động giảm sau rollback, tăng worker và chuyển traffic cùng thời điểm |
| E-06 | Trong môi trường lab cô lập với tải đã định nghĩa, cấu hình pool nhỏ hơn tái hiện chờ và timeout; cấu hình cũ không tái hiện trong cùng lượt so sánh |
| E-07 | Độ bao phủ dữ liệu không đủ để định lượng chính xác tác động của retry trên toàn bộ production |

Những con số hoặc điều kiện trong nguồn thật cần có liên kết, phương pháp và quyền xem tương ứng. Bảng ở đây chỉ cung cấp dữ kiện cho bài tập lập luận.

### 15.2. Cách viết vượt bằng chứng

```text
Version B gây mọi lỗi checkout.
Rollback đã chứng minh nguyên nhân và giải quyết hoàn toàn.
CPU tăng là do database chậm.
Không còn việc cần làm.
```

Các câu đó bỏ qua nhiều khoảng hở: nhóm biện pháp giảm thiểu không tách riêng, database chưa có bằng chứng chậm trong tập đo, retry chưa định lượng và phạm vi “mọi lỗi” rộng hơn dữ liệu.

### 15.3. Cách viết phù hợp hơn

```text
Trong phạm vi request và instance đã xác minh, có bằng chứng hỗ trợ rằng
cấu hình pool nhỏ hơn đi cùng rollout B là một yếu tố góp phần làm queue wait
tăng và request checkout vượt deadline.

Nhận định dựa trên cấu hình hiệu lực, dữ liệu chờ theo đường request và
tình huống tái hiện trong lab với tải đã định nghĩa. Chưa đủ bằng chứng
để quy mọi biến động CPU hoặc mọi lỗi checkout cho cùng cơ chế.

Tác động giảm sau nhóm biện pháp rollback, tăng worker và chuyển traffic.
Dữ liệu incident không tách được hiệu quả riêng của từng biện pháp.

Retry có thể khuếch đại tải nhưng tác động toàn hệ thống chưa được định lượng.
Cần cải thiện bằng chứng và giới hạn retry theo công việc tiếp theo.
```

Đây là một kết luận có thể dùng để quyết định action, đồng thời giữ giới hạn rõ. Nó không yêu cầu tổ chức chờ tới khi giải thích được từng request mới cải thiện khoảng hở đã thấy.

### 15.4. Hành động gắn với phân tích

Từ kết luận trên, validation cấu hình và khả năng quan sát queue wait có cơ sở hơn việc chỉ tăng CPU. Tuy nhiên, vẫn cần đánh giá thiết kế thay đổi trước khi triển khai.

Nếu E-03 hoặc E-06 không có, kết luận phải yếu hơn. Có thể ghi “cấu hình pool là giả thuyết cần kiểm tra” và tạo công việc thu thập bằng chứng. Đừng giữ nguyên câu kết luận khi bỏ đi bằng chứng quyết định của nó.

## 16. Tổ chức review trước khi coi tài liệu hoàn tất

Review cần có người hiểu hệ thống và người có thể chất vấn đường suy luận. Nhóm tham gia incident giúp bổ sung bối cảnh, nhưng nên có người đọc từ góc nhìn chưa biết câu chuyện để phát hiện bước nhảy lập luận.

Google SRE Workbook nhấn mạnh việc có nhiều người tham gia và quy trình phản hồi trong postmortem để tránh bỏ sót yếu tố góp phần, đồng thời theo dõi hành động cải thiện. [Google SRE Workbook: Postmortem Culture](https://sre.google/workbook/postmortem-culture/)

Các câu hỏi review cho tình huống lab:

- Có tách tác động khách hàng khỏi tín hiệu hạ tầng không?
- Mỗi kết luận mạnh có bằng chứng và phạm vi tương ứng không?
- Có giả thuyết thay thế nào chưa được xem xét?
- Timeline có thể hiện đúng lúc biết thông tin không?
- Có nhầm thành công của nhóm biện pháp với hiệu quả riêng của rollback không?
- Action có giải quyết cơ chế hoặc khoảng hở được phân tích không?
- Phần chưa biết có owner hoặc lý do dừng điều tra phù hợp không?

Đây là hướng dẫn học cách review tài liệu khi dùng quy trình của tổ chức; nó không khẳng định một bài tập đã được hội đồng kỹ thuật thẩm định.

Datadog theo dõi postmortem bằng status Draft, In Review, Completed và owner; owner mặc định là người tạo. Trạng thái này thuộc tài liệu postmortem, không phải trạng thái incident. [Tài liệu Postmortem status and owner](https://docs.datadoghq.com/incident_response/incident_management/post_incident/postmortems/#postmortem-status-and-owner)

Postmortem Completed cũng không tự có nghĩa mọi follow-up đã được triển khai. Cần thể hiện riêng tiến độ tài liệu và tiến độ cải thiện hệ thống.

Nếu có bất đồng về nguyên nhân, lưu dữ kiện chung và phần còn tranh luận. Mục tiêu review là tạo lời giải thích tốt hơn, không phải buộc mọi người đồng ý một câu kết luận chỉ để đóng trạng thái.

## 17. Giữ bằng chứng đọc được và chia sẻ đúng phạm vi

Datadog Notebooks kết hợp văn bản với graph; từng graph có thể dùng khoảng thời gian riêng hoặc theo thời gian chung của Notebook. Khi trình bày incident, chọn cửa sổ tuyệt đối phù hợp và ghi bộ lọc để người đọc không vô tình xem dữ liệu “15 phút gần đây” vào một ngày khác. [Tài liệu graphs trong Notebooks](https://docs.datadoghq.com/notebooks/#graphs-in-notebooks)

Một hồ sơ bằng chứng nên giữ:

- Khoảng thời gian, timezone, query và phép tổng hợp.
- Tên metric, đơn vị hoặc định nghĩa trường khi cần giải thích.
- Phạm vi service/environment/region/version.
- Kết quả quan trọng cùng giới hạn nguồn.
- Liên kết tới dữ liệu được phép xem và cách nhận diện khi dữ liệu đã hết retention.

Không mặc định link hoặc graph động là bản sao bất biến. Nếu cần lưu một hình hoặc trích xuất theo chính sách tổ chức, ghi thời điểm và điều kiện tạo; một ảnh vẫn cần đơn vị, filter và mô tả để tránh hiểu sai.

Tài liệu Datadog cảnh báo: postmortem Notebook của private incident có thể được mọi người có Notebooks Read xem, dù họ không có quyền xem incident riêng tư. Cần kiểm tra quyền tài liệu đích trước khi đưa nội dung nhạy cảm vào đó. [Tài liệu quyền xem postmortem](https://docs.datadoghq.com/incident_response/incident_management/post_incident/postmortems/#permissions)

Không suy ra quyền trên incident, chat và tài liệu bên ngoài luôn giống nhau. Dùng nội dung đủ để giải thích, giữ thông tin bí mật hoặc dữ liệu cá nhân trong nguồn có kiểm soát thay vì sao chép rộng.

Trước chia sẻ theo quy trình, xác minh người đọc phù hợp có thể mở các liên kết chính. Một kết luận quan trọng chỉ có bằng chứng trong tài khoản cá nhân của người viết sẽ khó được kiểm tra hoặc tái sử dụng.

## 18. Bài thực hành: viết postmortem từ dữ liệu chưa đủ

Có thể thực hiện hoàn toàn bằng bản nháp; không cần tạo Notebook hoặc gọi API.

### 18.1. Dữ liệu đầu vào

```text
10:00 — Rollout version B bắt đầu tại region lab-a.
10:03 — Tỷ lệ timeout checkout và CPU cùng tăng trong tập đã đo.
10:05 — Có báo cáo người dùng không nhận được xác nhận đặt hàng.
10:08 — Nhóm giả thuyết B liên quan; chưa có cấu hình hiệu lực từ mọi instance.
10:12 — Đồng thời rollback, giảm traffic và tăng worker.
10:18 — Chỉ số trong tập kiểm tra trở về mức chấp nhận.
10:25 — Hoàn tất đối chiếu giao dịch thuộc tập lab; incident được xử lý theo quy trình.
```

Các dữ kiện chưa nói version B là nguyên nhân, CPU là nguyên nhân hay biện pháp nào quyết định phục hồi.

### 18.2. Nhiệm vụ phân tích

Viết ba phần riêng:

1. **Quan sát đã có:** giữ nguồn, scope và thời gian.
2. **Giả thuyết cần kiểm tra:** ít nhất hai lời giải thích khác nhau.
3. **Kết luận hiện có thể viết:** mạnh tới mức nào, giới hạn gì?

Với giả thuyết “B làm cấu hình pool thay đổi”, nêu điều kiện có thể làm giả thuyết yếu đi. Ví dụ không có thay đổi hiệu lực ở tập lỗi, hoặc khi so sánh đúng điều kiện thì queue wait không phù hợp cơ chế.

Không tự thêm các dữ kiện chưa được cung cấp như “database không có lỗi”, “traffic không đổi” hoặc “mọi người dùng đã phục hồi”. Có thể đề xuất nguồn cần kiểm tra, nhưng phải giữ nó là việc cần làm.

### 18.3. Nhiệm vụ viết tài liệu

Soạn tóm tắt, impact, timeline, bảng giả thuyết, phân tích, giới hạn và hai action có owner cùng điều kiện chấp nhận.

Một action có thể thu thập cấu hình hiệu lực theo version để kiểm tra giả thuyết; một action khác có thể cải thiện khả năng phát hiện queue wait. Chọn action theo câu hỏi còn mở và rủi ro, không ghi sẵn một kết luận để hợp thức hóa công việc đã muốn làm.

### 18.4. Nhiệm vụ tạo bản nháp Datadog

Mô tả các bước sẽ làm trong môi trường đã được phép: chọn incident, kiểm tra template/destination/quyền, tạo từ Post-Incident sau điều kiện phù hợp, rồi đọc lại nội dung và nguồn.

Nêu ít nhất hai nội dung phải xem lại sau khi tự điền: impact hoặc timestamps chưa chính xác; root cause ban đầu vẫn là giả thuyết; link có thể không mở được; nội dung gợi ý có thể không theo đúng bằng chứng.

Kết quả bài tập được đánh giá bằng khả năng giải thích các quyết định, không phải số biểu đồ hoặc số trang postmortem.

## 19. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách viết hoặc kiểm tra phù hợp |
|---|---|
| Xảy ra sau deployment nên chắc do deployment | Xác minh cơ chế, phạm vi rollout và giả thuyết thay thế |
| Hai đường đồ thị giống nhau là bằng chứng nguyên nhân | Xem nguyên nhân chung, chiều tác động và sai lệch đo |
| CPU cao luôn là điểm bắt đầu | Kiểm tra trình tự và khả năng CPU tăng do retry hoặc tải |
| Rollback xong hết lỗi là chứng minh duy nhất | Ghi các thay đổi cùng lúc và giới hạn tách hiệu quả |
| Version có tỷ lệ tổng cao hơn chắc kém hơn | So sánh cơ cấu request và điều kiện cohort |
| Không thấy log lỗi nên loại trừ thành phần | Xác minh coverage và retention của nguồn |
| Trace dài ở dependency là dependency thực thi chậm | Phân biệt chờ ở client, kết nối và thời gian thực thi |
| Root Cause trong incident được tự điền nên đã đúng | Đọc nguồn và trạng thái xác minh của nhận định |
| Nội dung AI viết đầy đủ là đã có bằng chứng | Đối chiếu từng kết luận quan trọng và giữ giới hạn |
| Blameless là bỏ qua hành động con người | Ghi hành động trung thực cùng bối cảnh và điều kiện hệ thống |
| Completed của tài liệu là mọi action đã xong | Theo dõi follow-up và bằng chứng hiệu quả riêng |
| Tài liệu phải luôn có một nguyên nhân duy nhất | Mô tả nhiều yếu tố khi dữ liệu hỗ trợ; nêu chưa biết khi cần |

Một postmortem không cần giả vờ chắc chắn để hữu ích. Nó cần chỉ ra phần đã hiểu đủ để hành động và phần còn phải học tiếp.

## 20. Mẫu bàn giao postmortem có thể tiếp tục sử dụng

Mẫu tự dựng dưới đây là văn bản để điền, không phải schema API:

```text
Incident / postmortem:
Owner tài liệu / người tham gia:
Trạng thái tài liệu / mốc review:

Tóm tắt:
Phạm vi tác động, đơn vị, mẫu số:
Impact start / end, timezone, mức chắc chắn:
Detection / declaration / recovery / resolution:
Bối cảnh luồng hệ thống:

Timeline và mã bằng chứng:
Danh mục query / graph / logs / traces / thay đổi:
Giới hạn coverage, sampling, retention hoặc đồng hồ:

Quan sát:
Giả thuyết chính và giả thuyết thay thế:
Bằng chứng ủng hộ / phản bác:
Cơ chế được hỗ trợ:
Trigger / yếu tố góp phần / yếu tố khuếch đại:
Biện pháp giảm thiểu và giới hạn suy luận hiệu quả:
Kết luận cùng phạm vi:
Điều chưa xác định:

Điều hiệu quả trong ứng phó:
Điều gây chậm hoặc thiếu thông tin:
Action, owner, ưu tiên, mốc xem lại:
Điều kiện chấp nhận và bằng chứng xác minh:
Quyền tài liệu / liên kết / phạm vi chia sẻ:
```

Người học hoàn thành bài khi có thể tạo cấu trúc postmortem phù hợp trong Datadog, giải thích sự khác nhau giữa quan sát và nguyên nhân, đồng thời bảo vệ kết luận bằng cơ chế cùng bằng chứng có phạm vi. Với tình huống checkout, cần nhận ra giới hạn của so sánh tổng và rollback nhiều thay đổi, rồi đề xuất hành động đo được mà không quy lỗi cá nhân.

Giá trị của postmortem nằm ở khả năng giúp nhóm ra quyết định tốt hơn cho hệ thống. Giữ trung thực với dữ kiện, thể hiện điều chưa biết và theo dõi các cải thiện đến lúc có bằng chứng sẽ làm tài liệu hữu ích cho cả lần vận hành tiếp theo.
