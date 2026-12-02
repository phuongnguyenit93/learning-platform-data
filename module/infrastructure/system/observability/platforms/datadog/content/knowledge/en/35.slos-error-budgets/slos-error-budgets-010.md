# Dùng SLO để ưu tiên cải thiện và đánh giá thay đổi

SLO có ích khi giúp đội chọn việc cần làm và kiểm chứng thay đổi có bảo vệ trải nghiệm người dùng hay không. Một con số xanh trên dashboard chưa tự chứng minh release tốt; một lần vượt budget cũng chưa tự chỉ ra hạng mục kỹ thuật nào cần làm trước.

Bài học thuộc chương **SLO và error budget**, hướng dẫn dùng dữ liệu Datadog để ưu tiên cải thiện reliability và đánh giá tác động của thay đổi. Các service, phiên bản, số liệu và chính sách minh họa đều tự dựng cho lab. Bài viết không tự deploy, đổi traffic, sửa SLO, áp release policy hoặc gửi thông báo thật.

## 1. Chuyển từ chỉ số sang câu hỏi quyết định

Một SLO nên gắn với trải nghiệm hoặc kết quả mà đội cần bảo vệ: request thành công, độ trễ chấp nhận được, dữ liệu đủ mới hoặc job hoàn thành đúng yêu cầu. Target và cửa sổ cho biết mức reliability đã thống nhất, không tự chỉ ra root cause.

Trước khi dùng SLO để quyết định, cần biết:

| Thành phần | Câu hỏi phải trả lời |
|---|---|
| SLI | Đang đo event, thời gian hay mô hình nào? |
| Population | Service, environment, route/group và event hợp lệ là gì? |
| Target/window | Mức yêu cầu áp dụng trên khoảng nào? |
| Owner | Ai chịu trách nhiệm về mục tiêu và dữ liệu? |
| Budget/burn | Đã tiêu thụ bao nhiêu và lỗi gần đây có đang tăng nhanh không? |
| Quyết định | Đang chọn hạng mục cải thiện, đánh giá release hay xử lý incident? |

Datadog hiển thị SLI và remaining error budget theo target/timeframe của SLO; xem [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#configuration). Khi lấy dữ liệu cho cuộc thảo luận, giữ cả scope và thời điểm snapshot để các bên nói về cùng phép đo.

SLO không tự là lệnh cho pipeline, cũng không tự là SLA của khách hàng. Đội cần thống nhất dữ kiện nào dẫn tới quyết định nào và ai thực hiện trong phạm vi được phân công.

## 2. Ưu tiên reliability từ tác động cần giảm

SLO giúp kết nối công việc kỹ thuật với trải nghiệm thay vì chỉ tranh luận “thành phần này trông chưa tối ưu”. Google SRE trình bày việc dùng SLO/error budget để phân bổ nguồn lực giữa reliability và các mục tiêu khác; xem [Implementing SLOs](https://sre.google/workbook/implementing-slos/).

Một trình tự phân tích có thể là:

1. Xác nhận phép đo còn đại diện cho trải nghiệm cần bảo vệ.
2. Xác định các giai đoạn hoặc group đóng góp nhiều bad behavior.
3. Đối chiếu incident, deployment và dữ liệu điều tra để tìm nguyên nhân có bằng chứng.
4. Chọn hạng mục có khả năng giảm tác động, độ lặp lại hoặc thời gian phục hồi.
5. Ghi giả thuyết, owner và cách kiểm chứng sau khi thay đổi.

Không xếp ưu tiên chỉ bằng số alert. Một lỗi âm thầm không gửi notification nhưng làm nhiều request hỏng có thể đáng ưu tiên hơn một monitor nhiều lần nhắc lại cho một incident đã biết.

Cũng không chỉ chọn nhóm có tổng request lớn nhất. Hành trình ít traffic nhưng quan trọng có thể cần mục tiêu hoặc kiểm tra riêng. SLO tổng có trọng số volume không tự thay mọi yêu cầu business của các nhóm nhỏ.

Nếu dữ liệu thiếu đáng kể, một hạng mục cải thiện khả năng quan sát có thể cần làm trước để quyết định đáng tin hơn. Tuy nhiên, chưa quan sát được không phải bằng chứng hệ thống khỏe; các incident đã xác nhận vẫn cần được thể hiện dù telemetry của chúng không đầy đủ.

## 3. Phân rã budget theo bằng chứng, không cộng tùy tiện

Với metric-based SLO có các group không chồng lặp, cùng contract và cùng snapshot W, có thể xem đóng góp của bad events thuộc group i:

```text
Budget toàn W: E = (1 - target) × total_W.
Đóng góp group i vào budget này: bad_i / E.
```

Ví dụ tự dựng: target 99,9%, total_W = 1.000.000, budget E = 1.000. Nếu một lớp timeout đã xác nhận có 300 bad events thuộc cùng population, nó đóng góp 30% budget ở snapshot đó.

Điều này chưa chứng minh sửa một ticket về timeout sẽ loại bỏ đúng 300 lỗi trong tương lai. Cần biết nhóm lỗi có cùng nguyên nhân không, có lặp lại không và thay đổi có tác động tới nguyên nhân ấy hay không.

Một bảng điều tra có thể gồm:

| Lớp vấn đề | Bad/ảnh hưởng đã xác nhận | Điều cần tìm tiếp |
|---|---|---|
| Timeout tới dependency | Tập event đã gắn nhãn theo bằng chứng | Dependency chậm, timeout không phù hợp hay retry gây tải? |
| Release regression | Khoảng/version có lỗi tăng | Có đối chứng theo traffic và thay đổi đồng thời không? |
| Dữ liệu không mới | Tập job vi phạm freshness | Tắc queue, nguồn chậm hay cách đo không đủ? |
| Khoảng mất telemetry | Độ phủ chưa đủ | Phục hồi quan sát và xác minh trải nghiệm bằng nguồn phù hợp |

Không cộng phần trăm budget của hai SLO khác nhau thành một “budget toàn công ty” khi chưa có mô hình chung. Chúng có thể khác target, mẫu số, đơn vị và cùng đếm một incident. Cũng không cộng các group hoặc khoảng thời gian chồng lặp rồi gọi là tổng tác động.

Với SLO theo thời gian, cách tổng hợp group có semantics riêng; không thay trực tiếp bằng công thức cộng bad requests ở trên. Luôn bắt đầu từ định nghĩa SLI thực.

## 4. Chọn hạng mục cải thiện bằng một giả thuyết có thể kiểm tra

Sau khi tìm nhóm tác động, viết công việc theo dạng kết quả mong muốn. Ví dụ:

```text
Vấn đề: timeout dependency lặp lại ở checkout lab.
Bằng chứng: nhóm incident và event thuộc cùng scope đã xác nhận.
Giả thuyết: thay đổi cơ chế xử lý dependency có thể giảm bad requests
của nhóm này mà không tăng latency hoặc làm sai kết quả nghiệp vụ.
Cách đánh giá: so cùng contract, tách version/cohort và kiểm tra guardrails.
```

Không cần biến mọi lựa chọn thành một điểm số chính xác giả tạo. Có thể so các yếu tố song song:

| Yếu tố | Câu hỏi hữu ích |
|---|---|
| Tác động | Bao nhiêu trải nghiệm xấu thuộc mục tiêu và mức quan trọng ra sao? |
| Lặp lại | Đây là incident đơn lẻ hay một lớp lỗi tái diễn? |
| Bằng chứng | Đã xác định nguyên nhân hay mới có tương quan thời gian? |
| Khả năng cải thiện | Thay đổi dự kiến giảm xác suất lỗi, phạm vi ảnh hưởng hay thời gian khôi phục? |
| Nỗ lực/phụ thuộc | Cần đội nào, dữ liệu nào và thời gian thực hiện nào? |
| Tác dụng phụ | Có thể đẩy lỗi sang latency, correctness hoặc thành phần khác không? |
| Khả năng kiểm chứng | Có thể nhận biết cải thiện và regression bằng dữ kiện nào? |

Một hạng mục giảm thời gian phát hiện/khôi phục có thể có giá trị dù không giảm xác suất lỗi ban đầu. Một hạng mục làm rõ dữ liệu có thể giảm bất định của các quyết định sau. Ghi rõ loại lợi ích thay vì hứa mọi việc đều làm SLI tăng ngay.

Ước lượng tác động cần có khoảng bất định và giả định. Tổng bad events của một incident cũ là bằng chứng về quá khứ, không phải cam kết lượng lỗi chắc chắn tránh được sau khi sửa.

## 5. Thống nhất error budget policy trước khi cần dùng

Error budget policy mô tả tổ chức phản ứng ra sao khi reliability suy giảm: ai xem dữ liệu, loại công việc được ưu tiên, ngoại lệ và điều kiện quay lại trạng thái làm việc bình thường.

Google có một **ví dụ** policy gắn việc hết budget với giới hạn release và các ngoại lệ cho vấn đề khẩn/security. Đây là minh họa của một tổ chức, không phải luật mặc định của Datadog; xem [Example Error Budget Policy](https://sre.google/workbook/error-budget-policy/).

Một policy lab có thể làm rõ:

- SLO nào và timeframe nào tham gia quyết định.
- Dữ liệu thiếu hoặc tranh chấp nhãn được xử lý bằng chứng nào.
- Ai có trách nhiệm điều tra, quyết định và nhận bàn giao.
- Khi nào ưu tiên reliability work hoặc hạn chế mở rộng thay đổi.
- Ngoại lệ cần thiết và người có thẩm quyền xử lý theo quy trình hiện có.
- Điều kiện xem lại, kết thúc biện pháp tạm thời và ghi nhận kết quả.

Policy có thể hỗ trợ quyết định nhất quán; nó không nhằm trừng phạt đội vừa gặp incident. Nếu không có nguồn lực hoặc quyền xử lý dependency, chỉ hiển thị budget âm rồi yêu cầu đội “cải thiện ngay” chưa thành một kế hoạch khả thi.

Không tự động đổi target để tránh kích hoạt policy. Nếu mục tiêu cũ không phù hợp, cần xem lại trải nghiệm và yêu cầu sản phẩm một cách minh bạch, tách khỏi đánh giá thay đổi đang làm.

Việc thực thi policy bằng người hay pipeline là lựa chọn triển khai riêng. Một màu trạng thái trên dashboard không chứng minh release đã được chặn, ngoại lệ đã được xử lý hoặc các đội đã đồng ý cùng cách diễn giải.

## 6. Giữ contract đo lường ổn định khi đánh giá thay đổi

Để biết thay đổi giúp hay làm hại, cần so hai tập dữ liệu có ý nghĩa tương đương. Ghi baseline trước khi triển khai hoặc trước khi phân tích hồi cứu:

| Thành phần baseline | Cần lưu ý |
|---|---|
| Định nghĩa good/bad | Không thay cách phân loại lỗi giữa hai phía mà không ghi rõ |
| Population/scope | Cùng loại request, service/environment và quy tắc loại trừ |
| Cách đếm | Attempt hay transaction; retry/timeout được xử lý thế nào? |
| Dữ liệu nguồn | Instrumentation, sampling, pipeline và độ phủ |
| Timeframe/group | Cửa sổ và dimension cần so |
| Target/corrections | Không trộn kết quả dùng target hoặc correction khác nhau |
| Version/thay đổi | Định danh thay đổi, thời điểm, phạm vi và những thay đổi đồng thời |

Nếu release đồng thời sửa logic nghiệp vụ và thay instrumentation, tỷ lệ mới có thể khác vì cách đo thay đổi. Cần tìm cách tách hoặc ghi bất định, không mặc định toàn bộ chênh lệch là cải thiện trải nghiệm.

Ví dụ, loại thêm một nhóm timeout khỏi total có thể làm SLI tăng mà không giảm một timeout nào. Đổi response từ lỗi sang `2xx` nhưng business transaction vẫn thất bại cũng không tự là thành công reliability nếu SLI cần phản ánh kết quả nghiệp vụ.

Nếu contract cần sửa vì đo sai, sửa là việc hợp lệ; phải ghi phiên bản contract và giới hạn so sánh lịch sử. Một metric giữ nguyên tên chưa bảo đảm giữ nguyên semantics.

## 7. Viết tiêu chí đánh giá trước khi thay đổi

Trước khi xem kết quả, viết giả thuyết cùng các điều kiện chấp nhận. Nếu chờ tới khi có biểu đồ mới chọn tiêu chí, dễ chỉ giữ phần dữ liệu thuận lợi cho kết luận mình muốn.

Mẫu thiết kế lab:

```text
Thay đổi: cải thiện xử lý dependency của checkout lab.
Giả thuyết chính: giảm bad requests của lớp timeout đã xác định.
So sánh: cùng event contract, tách phiên bản và các nhóm request cần thiết.
Điều cần giữ: correctness, latency và đường lỗi khác không suy giảm ngoài mức đã chốt.
Độ phủ: dữ liệu đủ và đại diện các đường request thuộc mục tiêu.
Quyết định: tiếp tục quan sát, mở rộng theo quy trình, giữ lại để điều tra
hoặc dùng phương án khôi phục đã được thống nhất.
```

Các threshold cụ thể phải theo mục tiêu của bài thử/tổ chức. Không suy ra rằng target SLO 99,9% có nghĩa mọi cửa sổ canary 5 phút đều phải được đánh giá bằng cùng một ngưỡng và không cần biết sample size.

Chọn một tập nhỏ guardrails có ý nghĩa. Nếu chỉ đo success ratio, có thể bỏ lỡ việc request thành công nhưng chậm hơn đáng kể hoặc xử lý sai dữ liệu. Nếu thêm quá nhiều chỉ số không rõ ngưỡng, kết quả lại khó ra quyết định.

Phân biệt điều kiện khẩn cần phản ứng với tiêu chí chứng minh cải thiện dài hạn. Một signal về tác động nghiêm trọng có thể đủ để giữ rollout theo quy trình, trong khi việc công bố giảm lỗi bền vững cần thêm quan sát.

## 8. Chọn một thiết kế so sánh phù hợp

Có thể đánh giá bằng lịch sử trước/sau hoặc bằng nhóm đối chứng/canary khi hạ tầng và quy trình hỗ trợ. Mỗi cách có giới hạn.

| Thiết kế | Có thể giúp | Giới hạn cần kiểm tra |
|---|---|---|
| Trước/sau | Xem hành vi thay đổi theo thời gian | Traffic, lịch làm việc, tải và thay đổi khác có thể cùng đổi |
| Hai version cùng thời gian | Giảm một phần khác biệt theo thời gian | Phân bổ request/hạ tầng có thể không tương đương |
| Canary trong phạm vi đã thiết kế | Quan sát ứng viên trước khi mở rộng | Phải đủ đại diện; có thể chịu chung dependency với control |
| Tập tình huống lab biết trước | Kiểm chứng semantics và các đường lỗi | Không tự đại diện đầy đủ production |

Google SRE nhấn mạnh việc canary cần tín hiệu có tính đại diện và có thể quy về thay đổi; so sánh trước/sau dễ bị nhiễu bởi thời gian. Xem [Canarying Releases](https://sre.google/workbook/canarying-releases/).

Một phiên bản phục vụ chủ yếu health checks không nên được so trực tiếp với phiên bản đang xử lý request checkout nặng. Hai phiên bản cùng service cũng có thể nằm ở region hoặc loại máy khác, hoặc dùng cache ở trạng thái khác.

Nhóm control còn có thể bị thay đổi ảnh hưởng gián tiếp qua dependency dùng chung. Khi cả hai phía cùng xấu đi, cần điều tra toàn hệ thống; khi chỉ một phía xấu, vẫn cần kiểm tra khác biệt population trước khi kết luận.

Thiết kế bài đánh giá phải nằm trong quy trình thay đổi được giao. Việc có dữ liệu SLO không tự cho phép chuyển traffic hay triển khai một canary mới; bài học có thể hoàn thành bằng phân tích và kế hoạch nếu chưa có phạm vi thực thi đó.

## 9. SLO dài hạn có thể pha loãng regression mới

Ví dụ tự dựng cho một cửa sổ metric-based SLO gồm dữ liệu cũ và một phần từ version mới:

| Phần dữ liệu | Total | Bad | Error ratio |
|---|---:|---:|---:|
| Phần cũ | 990.000 | 99 | 0,01% |
| Phần version mới | 10.000 | 500 | 5% |
| Toàn cửa sổ | 1.000.000 | 599 | 0,0599% |

SLI toàn cửa sổ là 99,9401%. Với target 99,9%, budget E = 1.000 bad events; consumed = 59,9%, remaining = 40,1%. Nhìn riêng kết quả tổng có thể thấy vẫn đạt.

Nhưng phần version mới có error ratio 5%, tương đương burn rate 50 so với allowed error ratio 0,1% trong phép tính này. Kết quả gần đây cần được điều tra dù SLO dài hạn chưa vi phạm.

Do đó, dùng hai lớp thông tin:

- SLO/window chính để hiểu reliability tích lũy và budget theo mục tiêu đã thống nhất.
- Dữ liệu phiên bản/cohort và cửa sổ gần đây để xem tác động mới, cùng counts và độ phủ.

Không cần thay SLO gốc chỉ để nhìn regression của release. Có thể phân tích metric/group tương ứng hoặc dùng khả năng so sánh phù hợp; giữ rõ phép đo nào là mục tiêu chính và phép đo nào phục vụ đánh giá thay đổi.

Chiều ngược lại cũng xảy ra: version mới đã giảm lỗi nhưng SLO 30 ngày còn chịu ảnh hưởng incident cũ. Budget chưa hồi phục ngay không tự chứng minh sửa lỗi thất bại. Cần quan sát cả hành vi mới lẫn cách cửa sổ rolling thay đổi.

## 10. Traffic mix có thể làm tổng tốt lên trong khi từng nhóm xấu đi

Ví dụ tự dựng sau có hai nhóm request không chồng lặp. So A và B, cùng event contract nhưng tỷ trọng traffic khác:

| Version/tập | Nhóm | Total | Bad | Error ratio |
|---|---|---:|---:|---:|
| A | Nhẹ | 100.000 | 100 | 0,1% |
| A | Nặng | 900.000 | 9.000 | 1% |
| A tổng | Cả hai | 1.000.000 | 9.100 | 0,91% |
| B | Nhẹ | 900.000 | 1.800 | 0,2% |
| B | Nặng | 100.000 | 2.000 | 2% |
| B tổng | Cả hai | 1.000.000 | 3.800 | 0,38% |

SLI tổng A = 99,09%, B = 99,62%. Nếu chỉ nhìn tổng, B có vẻ cải thiện rõ. Nhưng cả nhóm nhẹ và nhóm nặng của B đều có error ratio gấp đôi A; B chỉ nhận nhiều traffic từ nhóm vốn ít lỗi hơn.

Với target tổng giả định 99,5%, E = 5.000 ở cả hai tập:

```text
Remaining A = (5.000 - 9.100) / 5.000 × 100% = -82%.
Remaining B = (5.000 - 3.800) / 5.000 × 100% = 24%.
```

Budget tổng cũng nhìn tốt lên, nhưng chưa phải bằng chứng tác dụng của code mới. Nguyên nhân của chênh lệch cần được tách khỏi cơ cấu traffic.

Có thể xem riêng từng nhóm và, khi phù hợp, tính một chỉ số phân tích với cùng trọng số. Ví dụ dùng tỷ trọng A là 10% nhẹ, 90% nặng:

```text
Error ratio A theo trọng số này:
0,1 × 0,1% + 0,9 × 1% = 0,91%.

Error ratio B theo cùng trọng số:
0,1 × 0,2% + 0,9 × 2% = 1,82%.
```

Đây là phép phân tích chuẩn hóa trọng số để hiểu dữ liệu, không sửa counts thật hoặc thay thế âm thầm SLI tổng Datadog đang hiển thị. Trọng số phải được giải thích và phù hợp câu hỏi.

Không phải mọi thay đổi traffic mix đều là nhiễu cần loại bỏ: một thay đổi sản phẩm có thể chủ đích chuyển người dùng sang luồng khác. Khi đó cần đánh giá cả trải nghiệm cuối cùng và tác dụng theo từng luồng, ghi rõ quyết định đang đo điều gì.

## 11. Dùng version và Deployment Tracking để tìm bằng chứng

Datadog dùng tag `version` trong Unified Service Tagging để hỗ trợ theo dõi deployment và so hành vi service. Khi dữ liệu phù hợp, Deployment Comparison cho phép xem requests, errors và endpoint latency/error theo phiên bản. Xem [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Trong bài đánh giá, ghi tối thiểu:

| Trường | Cần biết |
|---|---|
| `service` | Đúng service cần bảo vệ |
| `env` | Đúng môi trường, không trộn lab với production |
| `version` | Phiên bản/thay đổi nào thực sự phục vụ event |
| Route/resource | Các loại request được so có tương đương không? |
| Region/cohort nếu cần | Có khác biệt tải hoặc hạ tầng đáng kể không? |
| Timestamp | Khoảng hoạt động và giai đoạn rollout thực |

Không giả định custom metric nào cũng đã có tag version chỉ vì traces có version. Kiểm tra tập tag có thật ở nguồn good/bad/total trước khi filter. Nếu một phần dữ liệu thiếu version bị loại khỏi query, cần thể hiện coverage chưa đủ.

Tag version trên đối tượng SLO không tự làm query chỉ đo version đó. Phạm vi dữ liệu vẫn do query/filter/group của phép đo xác định.

Datadog cũng lưu ý chỉ báo error types mới ở version không tự chứng minh chính version ấy gây ra các lỗi. Chưa quan sát lỗi ở version trước có thể khác với lỗi chắc chắn không tồn tại. Dùng chỉ báo để bắt đầu điều tra, rồi tìm bằng chứng về đường request và nguyên nhân.

Nếu phiên bản mới thay nhiều thành phần cùng lúc, dữ liệu version giúp phân vùng nhưng chưa tách tác dụng từng thay đổi nhỏ. Hồ sơ nên nói đúng mức độ quy kết có thể hỗ trợ.

## 12. Kết nối SLO với timeline thay đổi và dữ liệu điều tra

Change Tracking của Datadog có thể hiển thị thay đổi service/dependency như deployment, config, feature flag và các thay đổi được hỗ trợ khác khi đã có thiết lập tương ứng. Xem [Change Tracking](https://docs.datadoghq.com/change_tracking/).

Một luồng điều tra có thể là:

1. Xác định cửa sổ/group có bad behavior tăng.
2. Đối chiếu timeline thay đổi liên quan trong cùng khoảng.
3. Tách version/cohort và tìm route hoặc dependency góp phần vào tác động.
4. Dùng log/trace hoặc dữ liệu phù hợp để kiểm chứng giả thuyết.
5. Ghi khả năng giải thích khác và những phần còn thiếu bằng chứng.

Một đường deployment marker trùng với lúc error tăng là tương quan thời gian, chưa tự là nguyên nhân. Traffic spike, dependency thay đổi hoặc sự cố hạ tầng có thể xảy ra gần đó. Ngược lại, một lỗi từ release có thể chỉ xuất hiện muộn khi gặp dữ liệu hoặc tải nhất định.

SLO cho biết kết quả cần bảo vệ bị ảnh hưởng ra sao; metrics/logs/traces giúp hiểu cơ chế. Không kỳ vọng một tỷ lệ tổng tự xác định stack trace, query database hoặc thao tác code cần sửa.

Ghi các tham chiếu đủ để người khác kiểm tra theo quyền được cấp: service, version, route/group, khoảng thời gian và tài nguyên điều tra. Tránh chép raw payload nhạy cảm vào báo cáo chỉ để minh họa lỗi.

## 13. So cả số đếm, tỷ lệ và mức thay đổi

Một báo cáo chỉ ghi “lỗi giảm 50%” thiếu mẫu số và cách so. Ví dụ tự dựng:

| Tập | Total | Bad | Error ratio |
|---|---:|---:|---:|
| A | 200.000 | 400 | 0,2% |
| B | 500.000 | 500 | 0,1% |

Bad count tăng từ 400 lên 500, tức tăng 25%, trong khi error ratio giảm một nửa. Hai nhận định đúng về hai đại lượng khác nhau. Muốn đánh giá reliability theo request, cần đọc tỷ lệ cùng volume; muốn hiểu tổng tác động người dùng còn cần số event và mức quan trọng.

Chênh lệch tuyệt đối của error ratio là 0,1 **điểm phần trăm**; chênh lệch tương đối là giảm 50%. SLI từ 99,8% lên 99,9% cũng tăng 0,1 điểm phần trăm, không phải tăng 50% về SLI.

Nếu counts ít, một vài event có thể làm tỷ lệ đổi mạnh. Không có bad event trong một mẫu nhỏ chỉ chứng minh mẫu đã quan sát không có bad; chưa chứng minh một mục tiêu rất cao sẽ được đáp ứng ổn định trong mọi traffic tương lai.

Khi cần suy luận thống kê, chọn phương pháp phù hợp thiết kế so sánh và assumptions với người có trách nhiệm về phân tích. Không gọi khác biệt “chắc chắn có ý nghĩa” chỉ vì hai phần trăm khác nhau hoặc đồ thị không trùng.

Nếu dùng remaining budget để so, giữ cùng target và phép đo. Remaining 20% của SLO target 99,99% không tự bằng cùng số request hay cùng mức rủi ro như remaining 20% của SLO target 99%.

Một kết luận nên nêu: đã quan sát được gì, so theo tập nào, yếu tố nào còn nhiễu và mức quy kết cho thay đổi đến đâu. “Kết quả mới tốt hơn trong tập đã quan sát, nhưng traffic mix khác nên chưa tách được tác dụng release” là thông tin có giá trị cho bước tiếp theo.

## 14. Chọn bước tiếp theo theo tiêu chí đã chốt

Kết quả đánh giá cần dẫn tới một hành động cụ thể trong quy trình thay đổi, không chỉ ảnh chụp dashboard. Có thể dùng các trạng thái công việc tự quy ước sau; chúng không phải SLO status native của Datadog.

| Kết quả đánh giá | Bước tiếp theo có thể phù hợp |
|---|---|
| Dữ liệu hỗ trợ giả thuyết, guardrails đạt, phạm vi đã đủ | Tiếp tục hoặc mở rộng theo quy trình được giao |
| Chưa đủ traffic/đường request đại diện | Tiếp tục quan sát với giới hạn và mốc xem lại rõ |
| Có regression hoặc tác động quan trọng được xác nhận | Giữ mở rộng, tiếp nhận xử lý và dùng phương án giảm tác động phù hợp |
| Số liệu không đủ tin do coverage/contract | Sửa khả năng đo hoặc thu thập bằng chứng trước khi tuyên bố đạt |
| Kết quả trái chiều giữa các group | Phân tích phạm vi ảnh hưởng và điều chỉnh thiết kế thay đổi |
| Không còn cần mục tiêu/thay đổi | Ghi lý do và xử lý vòng đời tài nguyên liên quan |

Rollback, vô hiệu hóa feature hoặc sửa tiến là lựa chọn vận hành có cơ chế và quyền riêng. Không mặc định mọi rollback đều phù hợp với schema/data change hiện tại; kế hoạch đánh giá cần tham chiếu phương án xử lý đã được đội thống nhất.

Nếu các bên bất đồng về phép tính hoặc nhãn incident, giữ bằng chứng và dùng đường giải quyết theo policy hiện có. Không sửa target, lọc event hoặc đổi biểu đồ để kết thúc tranh luận bằng một màu xanh.

SLO là một đầu vào quan trọng nhưng không bao phủ mọi loại rủi ro. Một thay đổi làm sai correctness hoặc ảnh hưởng dữ liệu có thể cần phản ứng dù availability SLO vẫn đạt. Các guardrails và yêu cầu sản phẩm liên quan vẫn cần được giữ trong quyết định.

## 15. Theo dõi sau thay đổi và đưa kết quả về backlog

Một lần so trong lab hoặc một giai đoạn ít tải chưa chứng minh cải thiện bền vững. Chọn thời điểm xem lại theo đặc điểm hệ thống: traffic chu kỳ, batch, cache warm-up, đường request hiếm hoặc dependency có thể chỉ bộc lộ sau đó.

Theo dõi ít nhất ba lớp:

| Lớp | Cần xác minh |
|---|---|
| Kết quả người dùng | Bad behavior thuộc mục tiêu có giảm trong phạm vi cần bảo vệ không? |
| Tác dụng phụ | Latency, correctness, tải hoặc một SLO khác có suy giảm không? |
| Tính bền vững của phép đo | Query, tags, coverage và routing có còn phản ánh đúng contract không? |

Budget rolling có thể phục hồi chậm hoặc tăng khi incident cũ rời cửa sổ. Kết quả sau thay đổi cần tách “nguồn lỗi không còn xuất hiện trong dữ liệu mới” khỏi “SLI toàn cửa sổ đã quay lại target”.

Khi một cải thiện đạt mục tiêu, ghi bằng chứng và điều kiện còn giới hạn để đội không phải điều tra lại từ đầu. Khi không đạt, giữ những gì đã học: giả thuyết sai ở đâu, dữ liệu nào thiếu và việc nào nên làm tiếp.

Đưa action items về đúng owner và nguồn quản lý công việc. Hạng mục “giảm timeout checkout” nên có tiêu chí kiểm chứng và phạm vi rõ; hạng mục “làm reliability tốt hơn” khó được hoàn tất nhất quán.

Không cần thu thập mọi dimension để chứng minh kết quả. Chọn tags/nhóm và nguồn telemetry cần cho giả thuyết, theo dõi độ phủ và cách quản lý usage của môi trường. Một kế hoạch đo vừa đủ, ổn định và giải thích được thường dễ duy trì hơn nhiều dashboard không còn người hiểu.

## 16. Cải thiện phép đo một cách minh bạch

SLO cần được xem lại khi sản phẩm, kiến trúc hoặc kỳ vọng thay đổi. Điều đó khác với thay phép đo để làm một release đang xấu trông tốt hơn.

Các thay đổi hợp lệ có thể gồm:

- Sửa instrumentation đã đếm trùng hoặc bỏ sót một lớp event.
- Chuyển ranh giới đo để phản ánh trải nghiệm người dùng phù hợp hơn.
- Tách một hành trình quan trọng khỏi SLO tổng quá rộng.
- Cập nhật target khi đã có đánh giá yêu cầu và khả năng đáp ứng.
- Sửa scope đang đưa nhầm traffic ngoài mục tiêu vào phép đo.

Với mỗi thay đổi, ghi lý do, owner, thời điểm hiệu lực và cách diễn giải lịch sử. Không coi hai bên cửa sổ là cùng một phép đo nếu contract đã đổi.

Datadog có status corrections để loại các khoảng theo cơ chế cấu hình SLO; xem [SLO status corrections](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections). Khi dùng, phải biết kết quả so sánh có áp cùng correction không. Một correction làm số budget thay đổi không tự là bằng chứng trải nghiệm đã được sửa.

Đội cũng cần chấp nhận kết luận một SLO chưa đại diện đủ mục tiêu. Trong trường hợp đó, ưu tiên cải thiện SLI và giữ bằng chứng tác động đã biết, thay vì cố tối ưu một con số đang đo sai.

SLO hữu ích nhờ được thống nhất và duy trì, không nhờ luôn đạt. Việc dùng dữ liệu để chọn reliability work cần tiếp tục phản ánh người dùng thực, kể cả khi kết luận không thuận lợi cho release vừa thực hiện.

## 17. Bài thực hành: lập quyết định ưu tiên và kế hoạch đánh giá

Bài tập dùng dữ liệu tự dựng hoặc lịch sử được phép đọc. Không cần triển khai, đổi traffic hay tạo lỗi thật để hoàn thành hồ sơ.

### Bước 1: mô tả SLO và dữ kiện

Giả sử checkout lab dùng metric-based SLO target 99,9%. Trong snapshot W có một triệu event hợp lệ, budget là 1.000 bad events. Nhóm đã xác nhận các dữ kiện sau:

| Dữ kiện | Ý nghĩa ban đầu |
|---|---|
| 300 bad events thuộc lớp timeout lặp lại | Một ứng viên cải thiện tác động đã có bằng chứng |
| 200 bad events trong một incident có giai đoạn tiếp nhận kéo dài | Có thể cần giảm thời gian phát hiện/khôi phục, không chỉ sửa code |
| Một số khoảng chưa xác nhận coverage | Kết luận về toàn population còn giới hạn |
| Một thay đổi chuẩn bị được đánh giá | Cần tiêu chí trước khi xem kết quả mới |

Không cộng mọi dòng nếu event có thể chồng lặp; trước hết xác minh quan hệ giữa lớp timeout và incident. Khoảng chưa có coverage không được tự ghi là 0 bad.

### Bước 2: chọn ưu tiên và giải thích

Nếu đang có ảnh hưởng tiếp diễn, đội xử lý theo quy trình incident trước; snapshot budget không thay thế việc tiếp nhận tác động thực.

Với backlog, chọn một việc có phạm vi rõ. Ví dụ ưu tiên điều tra lớp timeout nếu nó lặp lại, tác động quan trọng và đã có đường kiểm chứng nguyên nhân. Nếu dữ kiện cho thấy việc rút ngắn tiếp nhận có thể tránh phần tác động đáng kể với cách làm đã rõ, đó cũng có thể là lựa chọn tốt hơn một thay đổi code lớn còn nhiều giả định.

Hồ sơ cần nói vì sao chọn việc này, những gì chưa biết và bằng chứng nào có thể làm đổi thứ tự. Không bắt buộc phải xếp chính xác A hơn B chỉ từ hai số 300 và 200.

### Bước 3: thiết kế cách đánh giá

Dùng giả thuyết “thay đổi xử lý dependency giảm timeout” và viết:

```text
Population/contract được giữ:
Nhóm bad events cần giảm:
Version hoặc cohort cần tách:
Baseline và nguồn kiểm chứng:
Khoảng tải/đường request cần đại diện:
Guardrails về latency/correctness và tác động khác:
Tiêu chí đủ dữ liệu, điều kiện dừng/giữ mở rộng:
Người xem kết quả và phương án xử lý regression:
```

Chọn thiết kế so sánh được môi trường hỗ trợ. Nếu chỉ có trước/sau, ghi các yếu tố traffic/timeframe cần kiểm soát và giới hạn quy kết; không gọi nó là thử nghiệm có đối chứng khi chưa có control phù hợp.

### Bước 4: phân tích một kết quả giả định

Dùng bảng traffic mix A/B ở phần 10. Tính lại SLI tổng và từng group, rồi trả lời:

- Vì sao B tổng tốt hơn nhưng từng group xấu hơn?
- Budget remaining tổng đã che điều gì trong cách đánh giá release?
- Muốn tách tác dụng version khỏi traffic mix, cần dữ kiện hoặc thiết kế nào?
- Kết luận nào đủ bằng chứng: tiếp tục, quan sát thêm hay giữ để điều tra theo quy trình?

Tiếp theo dùng ví dụ rolling ở phần 9 để giải thích vì sao chờ SLO 30 ngày vi phạm mới phản ứng có thể làm đánh giá thay đổi quá chậm.

### Bước 5: ghi kết luận đúng mức

Một kết luận lab có thể là:

```text
Đã quan sát: SLI tổng tăng trong tập B.
Giới hạn: traffic mix thay đổi; cả hai group riêng có error ratio cao hơn.
Chưa kết luận: thay đổi code cải thiện reliability.
Bước tiếp theo: giữ cách mở rộng theo quy trình đánh giá, kiểm tra cohort/
version tương đương và điều tra các group bị regression.
```

Đây là ví dụ viết kết luận từ dữ kiện giả định, không phải báo cáo một deployment thật. Đầu ra bài tập là quyết định có bằng chứng và kế hoạch kiểm chứng tiếp, không phải một thông báo “SLO xanh nên release đạt”.

## 18. Các kết luận dễ làm lệch ưu tiên

| Kết luận dễ sai | Cách kiểm tra lại |
|---|---|
| “Monitor này nhiều alert nên phải sửa đầu tiên” | Tách volume notification khỏi tác động người dùng và bad behavior |
| “SLO tổng đạt nên version mới tốt” | Xem dữ liệu version/cohort và các cửa sổ gần đây |
| “Budget tăng chứng minh fix thành công” | Kiểm tra event rời cửa sổ, traffic, scope và corrections |
| “Cùng service nên hai version có traffic tương đương” | So route, region, loại request, hạ tầng và sample size |
| “Sau deploy lỗi tăng nên deploy chắc chắn gây lỗi” | Tìm bằng chứng cơ chế và các thay đổi/điều kiện đồng thời |
| “Bad count tăng nên reliability xấu hơn” | Đọc total, error ratio và tổng tác động cùng nhau |
| “Tổng đẹp hơn nên mọi nhóm đều đẹp hơn” | Kiểm tra traffic mix và tỷ lệ riêng từng nhóm |
| “Hạ target là một cải thiện reliability” | Tách thay mục tiêu khỏi thay trải nghiệm đo được |
| “Không có lỗi trong ít request là đã đủ” | Kiểm tra tính đại diện, độ phủ và mức bất định |
| “Hết budget thì Datadog tự chặn mọi release” | Xác minh policy và cơ chế thực thi đã được thiết lập |
| “Mọi SLO budget có thể cộng thành một số chung” | Kiểm tra đơn vị, target, population và chồng lặp |
| “SLO không đo lỗi correctness nên lỗi đó không quan trọng” | Xem guardrails và mục tiêu sản phẩm ngoài phép đo hiện tại |

Nếu dữ kiện mới làm thay đổi giả thuyết hoặc ưu tiên, cập nhật hồ sơ và lý do. Điều cần giữ là tính nhất quán của cách đánh giá và mục tiêu người dùng, không phải bảo vệ kết luận ban đầu bằng mọi cách.

## 19. Mẫu hồ sơ ưu tiên và đánh giá thay đổi

Có thể dùng mẫu ngắn sau:

```text
SLO ID / owner / service / environment:
Trải nghiệm và population cần bảo vệ:
SLI contract / target / timeframe / corrections:
Snapshot SLI, budget và burn; counts/coverage đi kèm:
Vấn đề cần ưu tiên và bằng chứng tác động:
Giả thuyết nguyên nhân; giả thuyết cải thiện:
Lợi ích mong đợi, bất định, nỗ lực và phụ thuộc:
Thay đổi/version/cohort và phạm vi đánh giá:
Thiết kế so sánh; baseline; traffic mix; thời gian/múi giờ:
Guardrails, điều kiện đủ dữ liệu và tiêu chí quyết định:
Kết quả tổng và theo nhóm; số đếm và tỷ lệ:
Các yếu tố nhiễu và mức quy kết có thể hỗ trợ:
Quyết định/bước tiếp theo, người chịu trách nhiệm:
Phương án xử lý regression theo quy trình:
Mốc theo dõi sau thay đổi và phần chưa xác minh:
Link điều tra/tài nguyên được cấp quyền:
```

Giữ bằng chứng cần thiết, không đưa token hoặc dữ liệu nhạy cảm vào hồ sơ. Người tiếp quản cần hiểu điều gì đã thay đổi, mục đích, kết quả kiểm chứng và giới hạn còn lại.

SLO giúp ưu tiên khi nó nối trải nghiệm người dùng với công việc có tác dụng và cách kiểm tra rõ ràng. Dùng budget để hiểu bối cảnh, xem dữ liệu thay đổi theo population phù hợp và đối chiếu metrics, logs, traces giúp Datadog hỗ trợ quyết định dựa trên dữ liệu qua cả cải thiện và phát hành.
