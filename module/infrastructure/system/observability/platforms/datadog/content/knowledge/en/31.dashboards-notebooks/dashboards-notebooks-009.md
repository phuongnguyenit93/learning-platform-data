# Dùng Notebook để ghi giả thuyết, bằng chứng và kết quả

Khi một dịch vụ chậm, nhóm vận hành thường mở nhiều biểu đồ, tìm log, xem trace và trao đổi liên tục. Sau vài giờ, mọi người có thể nhớ cách khôi phục hệ thống nhưng quên vì sao đã loại một giả thuyết, truy vấn nào tạo ra biểu đồ hay kết luận nào vẫn còn thiếu dữ liệu. Notebook giúp giữ lại mạch điều tra đó.

Datadog Notebook cho phép kết hợp văn bản với biểu đồ để ghi lại cuộc điều tra, tài liệu vận hành hoặc phân tích sau sự cố. Bài này hướng dẫn dùng Notebook như một hồ sơ có thể kiểm chứng: người đọc hiểu câu hỏi ban đầu, lần theo bằng chứng và biết kết quả được rút ra trong điều kiện nào. Các ví dụ về số liệu và dịch vụ dưới đây đều là tình huống giả định, không phải dữ liệu đo từ một hệ thống thật. [Tài liệu Notebook của Datadog](https://docs.datadoghq.com/notebooks/)

## 1. Mục tiêu của một Notebook điều tra

Một Notebook hữu ích cần trả lời được năm câu hỏi:

1. Chúng ta đang tìm lời giải cho vấn đề nào?
2. Những khả năng giải thích hiện tượng là gì?
3. Mỗi nhận định dựa trên dữ liệu nào và dữ liệu đó bao phủ đến đâu?
4. Phép kiểm tra nào đã được thực hiện, kết quả ra sao?
5. Điều gì đã đủ cơ sở kết luận, điều gì còn mở và ai tiếp tục xử lý?

Một biểu đồ đẹp không tự trả lời đủ các câu hỏi này. Chẳng hạn, đường p95 tăng sau một lần triển khai chỉ cho thấy sự trùng hợp về thời gian. Để liên hệ thay đổi với nguyên nhân, còn cần kiểm tra nhóm phiên bản chịu ảnh hưởng, sự khác biệt về tải, thay đổi ở hệ thống phụ thuộc và kết quả của phép kiểm tra phù hợp.

Trong bài này, các mã `H01`, `E01`, `T01` và `A01` là quy ước do nhóm tự đặt để tham chiếu giả thuyết, bằng chứng, phép kiểm tra và hành động. Đây không phải các kiểu đối tượng hay trường bắt buộc do Datadog cung cấp.

| Thành phần | Nội dung cần ghi | Ví dụ |
|---|---|---|
| Câu hỏi | Hiện tượng và phạm vi cần giải thích | Vì sao p95 của checkout tăng trong production? |
| Giả thuyết | Một lời giải thích có thể kiểm tra | Request phải chờ lấy kết nối cơ sở dữ liệu |
| Bằng chứng | Quan sát có nguồn, thời gian và phạm vi | Một nhóm trace có span chờ kết nối kéo dài |
| Phép kiểm tra | Cách phân biệt các giả thuyết | So sánh thời gian chờ và thời gian truy vấn |
| Kết quả | Điều quan sát được sau phép kiểm tra | Chờ kết nối tăng; thời gian chạy truy vấn không tăng tương ứng |
| Kết luận | Diễn giải có giới hạn | Dữ liệu hiện có ủng hộ nghẽn ở bước lấy kết nối |
| Hành động | Việc cần làm, người phụ trách, điều kiện hoàn thành | Kiểm tra việc trả kết nối về pool trong phiên bản mới |

Không viết “database lỗi” vào phần bằng chứng nếu điều thực sự nhìn thấy chỉ là request checkout chậm. Đó là một diễn giải còn cần được kiểm tra.

## 2. Đặt câu hỏi và đóng phạm vi trước khi thêm biểu đồ

Tiêu đề nên mô tả vấn đề thay vì ghi một kết luận chưa được chứng minh. Ví dụ: `Điều tra checkout chậm trong production ngày 17-11` rõ hơn `Database làm sập checkout`.

Đầu Notebook cần có một khối ngữ cảnh ngắn:

```text
Câu hỏi: Vì sao độ trễ checkout tăng trong khoảng 14:10–14:35?
Trạng thái: Đang điều tra
Múi giờ trình bày: Asia/Ho_Chi_Minh, UTC+07:00
Dịch vụ: checkout-api
Môi trường: prod
Phạm vi ban đầu: region ap-southeast-1, route POST /checkout
Người phụ trách điều tra: Nhóm Checkout
Lần cập nhật kết luận gần nhất: 17-11-2026 16:20 UTC+07:00
Nguồn dữ liệu dự kiến: request metrics, APM traces, application logs
```

Tên region, route và dịch vụ trong ví dụ là quy ước của hệ thống giả định. Hệ thống thật có thể dùng tên tag hoặc thuộc tính khác; hãy ghi đúng những gì nguồn dữ liệu đang có.

Phân biệt ba loại thời gian:

- **Thời gian sự kiện:** request, log hoặc hoạt động triển khai xảy ra lúc nào.
- **Khoảng dữ liệu được truy vấn:** từ đâu đến đâu, theo múi giờ nào.
- **Thời gian ghi nhận:** người điều tra mở truy vấn hoặc thêm nhận xét lúc nào.

Một nhận xét được viết lúc 16:20 có thể phân tích dữ liệu lúc 14:10. Trộn hai mốc này sẽ làm sai diễn tiến điều tra. Nếu đồng hồ ứng dụng, thời gian ingest và thời gian hiển thị khác nhau, ghi rõ cơ sở đang dùng trước khi ghép các nguồn.

Phạm vi có thể thay đổi trong quá trình điều tra. Khi phát hiện ảnh hưởng chỉ nằm ở một phiên bản, ghi thêm mốc thu hẹp phạm vi và lý do. Không sửa âm thầm câu hỏi ban đầu để làm cho kết luận cuối trông hiển nhiên.

## 3. Dựng cấu trúc trước, bổ sung dữ liệu sau

Có thể tạo Notebook từ khu vực Notebook của Datadog, dùng mẫu có sẵn hoặc bắt đầu từ tài liệu trống. Trong Notebook, đặt các phần văn bản cạnh các biểu đồ liên quan để người đọc thấy ngay câu hỏi mà biểu đồ đang trả lời. Không cần thêm tất cả biểu đồ đang mở vào cùng một tài liệu.

Một cấu trúc gọn cho cuộc điều tra gồm:

```text
1. Tóm tắt hiện tại và trạng thái
2. Câu hỏi, phạm vi và mốc thời gian
3. Sổ giả thuyết
4. Bằng chứng theo từng câu hỏi
5. Phép kiểm tra và kết quả
6. Diễn tiến quan sát và hành động
7. Kết luận, giới hạn và việc còn mở
```

Tóm tắt đầu tài liệu là phần người đọc có thể xem trước; chi tiết bên dưới là nơi họ kiểm chứng. Trong lúc điều tra, ghi rõ tóm tắt chỉ phản ánh hiểu biết hiện tại. Khi kết thúc, cập nhật tóm tắt với kết quả cuối và giữ lại lịch sử lập luận ở các phần còn lại.

Có thể sao chép bộ khung sau vào một ô văn bản rồi điền dần. Đây là mẫu biên tập, không phải cấu hình API hoặc định dạng import Notebook:

```markdown
## Tóm tắt hiện tại
- Trạng thái:
- Ảnh hưởng quan sát được:
- Nhận định hiện tại:
- Điều chưa biết:

## Câu hỏi và phạm vi
- Dịch vụ / môi trường / khu vực:
- Khoảng sự cố và múi giờ:
- Khoảng so sánh:
- Nguồn dữ liệu và giới hạn đã biết:

## Giả thuyết H01
- Phát biểu:
- Nếu đúng, dự kiến thấy:
- Dữ liệu có thể làm yếu giả thuyết:
- Phép kiểm tra:
- Trạng thái và lần cập nhật:

## Bằng chứng E01
- Quan sát:
- Nguồn và liên kết:
- Truy vấn / bộ lọc:
- Khoảng thời gian / múi giờ:
- Đơn vị / phép tổng hợp / cách nhóm:
- Độ bao phủ và giới hạn:
- Liên quan đến giả thuyết nào:

## Phép kiểm tra T01
- Câu hỏi:
- Cách làm và điều kiện:
- Kết quả:
- Ảnh hưởng đến giả thuyết:

## Kết luận và việc tiếp theo
- Kết luận được hỗ trợ:
- Phạm vi áp dụng:
- Giả thuyết bị làm yếu hoặc còn mở:
- Hành động / người phụ trách / tiêu chí hoàn thành:
```

Một Notebook còn đang điều tra có thể có nhiều mục chưa đủ dữ liệu. Ghi `chưa có dữ liệu` hoặc `chưa kiểm tra` giúp người đọc nhận biết khoảng trống; để trống một cách mơ hồ dễ bị hiểu là bước đó đã được hoàn thành.

## 4. Viết giả thuyết sao cho có thể bác bỏ

Giả thuyết tốt không chỉ mô tả nơi cần mở màn hình. “Xem APM” là một hoạt động, chưa phải giả thuyết. “Checkout chậm vì chờ lấy kết nối tới cơ sở dữ liệu” là một lời giải thích có thể đưa ra dự đoán.

Ví dụ sổ giả thuyết ban đầu:

| Mã | Giả thuyết | Dự kiến thấy nếu đúng | Quan sát làm yếu giả thuyết |
|---|---|---|---|
| H01 | Truy vấn cơ sở dữ liệu chạy chậm hơn | Thời gian chạy truy vấn tăng trong nhóm request bị ảnh hưởng | Truy vấn ổn định nhưng phần chờ trước truy vấn tăng |
| H02 | Request chờ lấy kết nối từ pool | Thời gian acquire tăng, dấu hiệu chờ hoặc cạn kết nối xuất hiện | Không có chờ acquire trong nhóm chịu ảnh hưởng, nếu instrumentation đủ |
| H03 | Biểu đồ đang trộn phạm vi hoặc đổi cách tính | Chênh lệch biến mất khi đối chiếu cùng dịch vụ, route, phiên bản và phép tổng hợp | Nhiều nguồn độc lập vẫn cho thấy cùng hiện tượng trong cùng phạm vi |

Không yêu cầu mọi giả thuyết có xác suất bằng nhau. Có thể ưu tiên theo mức ảnh hưởng, khả năng kiểm tra và bằng chứng sẵn có. Tuy vậy, ghi một khả năng thay thế quan trọng giúp tránh chỉ tìm dữ liệu xác nhận suy nghĩ đầu tiên.

Với mỗi giả thuyết, chọn một trạng thái dễ hiểu như `chưa kiểm tra`, `đang kiểm tra`, `được dữ liệu ủng hộ`, `bị dữ liệu làm yếu` hoặc `chưa phân biệt được`. Đừng biến trạng thái thành điểm số chắc chắn giả tạo. “Được ủng hộ” vẫn cần đi kèm phạm vi và giới hạn quan sát.

Bản ghi cập nhật nên nêu lý do:

```text
H02 — Được dữ liệu hiện có ủng hộ.
Cập nhật lúc 15:05 UTC+07:00, dựa trên E02 và T02.
Giới hạn: chỉ có trace được lưu của một phần request; chưa xác minh
được toàn bộ instance và chưa biết vì sao kết nối không sẵn sàng.
```

Ghi rõ bằng chứng chưa đủ để phân biệt H01 và H02 cũng là một kết quả có ích. Nó chỉ ra dữ liệu cần bổ sung, chẳng hạn cần đo thời gian lấy kết nối thay vì tiếp tục nhìn một span bao trùm cả chờ và chạy truy vấn.
## 5. Biến một hình ảnh thành bằng chứng có thể lần theo

Mỗi bằng chứng cần một câu mô tả điều thực sự quan sát được, cùng đủ ngữ cảnh để người khác mở lại nguồn. Chỉ dán ảnh và ghi “rất chậm” khiến người đọc không biết dịch vụ nào chậm, thang đo nào được dùng hoặc đường biểu diễn là trung bình hay phân vị.

Ví dụ một thẻ bằng chứng:

```text
E01 — Độ trễ request checkout tăng trong phạm vi đang xét

Quan sát: p95 tăng từ khoảng 220 ms lên khoảng 2,4 s; lượng request
trong cùng nguồn đo không tăng tương ứng trong cửa sổ sự cố.

Nguồn: widget request metrics đã thêm vào Notebook.
Phạm vi: env=prod; service=checkout-api; region=ap-southeast-1;
route POST /checkout theo tên trường thực tế trong nguồn.
Cửa sổ sự cố: 17-11-2026 14:10–14:35 UTC+07:00.
Cửa sổ nền: 17-11-2026 13:40–14:05 UTC+07:00.
Đơn vị: độ trễ hiển thị bằng ms; bảng kết quả quy đổi rõ sang s.
Phép tính: ghi lại cấu hình p95 và nguồn metric đang sử dụng.
Cách nhóm: không tách phiên bản trong biểu đồ tổng ban đầu.
Liên kết: liên kết thực tế tới widget hoặc màn hình truy vấn.
Giới hạn: chưa đủ dữ liệu để xác định nguyên nhân hoặc instance cụ thể.
Liên quan: xác nhận hiện tượng; chưa phân biệt H01 với H02.
```

Đây là dữ liệu minh họa. Trong tài liệu thật, thay câu “ghi lại cấu hình” bằng cấu hình cụ thể; thay chỗ liên kết bằng đường dẫn có thể mở. Không tạo một URL giả có vẻ trỏ tới sự cố thật.

Thông tin cần giữ tùy theo loại dữ liệu:

| Nguồn | Ngữ cảnh quan trọng | Điều không tự suy ra được |
|---|---|---|
| Metrics | Tên metric, loại nguồn, tag, đơn vị, phép tổng hợp, rollup và nhóm | Một điểm p95 không chỉ ra request nào gây chậm |
| Logs | Truy vấn, nguồn/index hoặc phạm vi lưu trữ, trường dùng để nhóm, cách đếm | Số dòng log không mặc nhiên bằng số request |
| Traces | Trace ID, service, operation/resource, version, khoảng thời gian và span liên quan | Một trace không đại diện cho mọi request |
| Thay đổi cấu hình | Giá trị trước/sau, phạm vi áp dụng, thời điểm có hiệu lực | Thay đổi diễn ra gần sự cố chưa chứng minh quan hệ nhân quả |
| Ảnh chụp | Thời điểm chụp, chú thích nguồn, trục và bộ lọc | Ảnh thường không chứa đủ cấu hình truy vấn để tái lập |

Hãy ghi rõ nguồn đo của tỷ lệ lỗi. Chẳng hạn, tỷ lệ số log có mức error trên tổng số log có thể phản ánh cách ứng dụng ghi log nhiều hơn là tỷ lệ request thất bại. Nếu muốn tính lỗi theo request, cần một nguồn và định nghĩa mà tử số, mẫu số cùng nói về tập request tương ứng.

Tương tự, đừng lấy trung bình các p95 từ nhiều nhóm rồi gọi đó là p95 của toàn dịch vụ. Nếu cần phân vị toàn cục, xác định nguồn dữ liệu và cách tổng hợp có hỗ trợ phép tính đó. Notebook phải giữ lại phép tính thật đang dùng, kể cả khi kết quả ban đầu khiến giả thuyết kém thuyết phục hơn.

## 6. Cố định thời gian và kiểm tra lại phạm vi sau khi thêm dữ liệu

Trong cuộc điều tra một sự cố đã xảy ra, dùng khoảng thời gian tuyệt đối cho các bằng chứng chính. `Past 1 hour` phù hợp để theo dõi hiện tại, nhưng sẽ nhìn sang một tập dữ liệu khác khi người đọc mở lại ngày hôm sau.

Datadog có thời gian chung của Notebook và thời gian riêng cho biểu đồ. Việc zoom biểu đồ có thể đổi thời gian xem nhưng chưa lưu thành thời gian mặc định; dùng thao tác đặt thời gian mặc định khi cần giữ cửa sổ mở lại. [Thời gian trong Notebook](https://docs.datadoghq.com/notebooks/#time-controls)

Sau khi thêm hoặc sao chép một widget, thực hiện ba bước:

1. Mở cấu hình truy vấn và đối chiếu dịch vụ, môi trường, khu vực, phiên bản cùng các điều kiện loại trừ.
2. Kiểm tra biểu đồ đang theo thời gian chung hay dùng thời gian riêng; ghi rõ nếu chủ đích so sánh cửa sổ khác nhau.
3. Đọc lại nhãn đơn vị, phép tính và nhóm dữ liệu trước khi viết nhận xét.

Có thể lưu một widget từ menu chia sẻ vào Notebook bằng thao tác `Save to notebook` khi loại widget và màn hình nguồn hỗ trợ. Sau khi lưu, vẫn phải kiểm tra cấu hình được mang sang và bổ sung câu giải thích bên cạnh. [Cấu hình và chia sẻ widget](https://docs.datadoghq.com/dashboards/widgets/configuration/)

Đừng mặc định tất cả ô phân tích đã cùng thời gian. Theo tài liệu hiện tại, Data Source cell được tạo từ Notebook mặc định theo thời gian chung; ô được đưa từ Log Explorer mặc định dùng thời gian riêng cố định tại lúc xuất. Có thể đổi cách chọn thời gian ở từng ô. [Cấu hình Data Source cell](https://docs.datadoghq.com/notebooks/advanced_analysis/#change-the-time-frame-for-the-data)

Đặt một bảng cửa sổ phân tích ngay trước nhóm biểu đồ giúp tránh nhầm:

| Nhãn | Khoảng thời gian UTC+07:00 | Mục đích |
|---|---|---|
| B0 | 13:40–14:05 ngày 17-11-2026 | Nền trước hiện tượng |
| I0 | 14:10–14:35 ngày 17-11-2026 | Cửa sổ sự cố |
| R0 | 14:45–15:10 ngày 17-11-2026 | Quan sát sau biện pháp giảm ảnh hưởng |

Cùng độ dài cửa sổ chưa bảo đảm hai nhóm có thể so sánh trực tiếp. Cần xem lưu lượng, loại request, phiên bản đang nhận tải và các điều kiện vận hành. Nếu R0 có tải thấp hơn nhiều, việc p95 giảm là quan sát có thật nhưng chưa đủ để quy toàn bộ cải thiện cho hành động đã làm.

Nếu một biểu đồ cố tình dùng B0 còn biểu đồ khác dùng I0, ghi nhãn ngay trong phần mô tả. Không chỉ dựa vào vị trí trái/phải hoặc màu đường vì bố cục và màu có thể thay đổi khi người khác chỉnh sửa.

## 7. Điều tra minh họa: checkout chậm ở đâu?

Giả sử nhóm đã xác nhận E01 và muốn phân biệt H01 với H02. Notebook không cần chứa mọi trace tìm thấy. Nó cần giải thích cách chọn trace, các mẫu đã xem và điểm nào còn thiếu.

### 7.1. Thu hẹp tập quan sát

Bắt đầu trong cửa sổ I0, chọn đúng môi trường, dịch vụ và route. Sau đó tách phiên bản để xem hiện tượng có tập trung vào nhóm vừa triển khai hay không. Kiểm tra cả lượng request của từng nhóm; một nhóm chỉ có vài request không cung cấp nền so sánh giống nhóm có hàng nghìn request.

Bản ghi có thể là:

```text
T01 — So sánh theo phiên bản trong cùng cửa sổ I0

Câu hỏi: Hiện tượng có tập trung ở phiên bản mới không?
Cách làm: Dùng cùng nguồn request metrics và cùng bộ lọc như E01,
chỉ bổ sung cách nhóm theo version có trong nguồn.
Kết quả giả định: Nhóm 2026.11.17-b có độ trễ cao hơn nhóm còn lại.
Diễn giải: Giúp khoanh phạm vi kiểm tra; chưa chứng minh nguyên nhân.
Cần kiểm tra thêm: Khác biệt lượng tải, cấu hình, instance và request mix.
```

Nếu `version` không có trong nguồn đang xem, ghi thiếu tag và tìm cách phân biệt khác có căn cứ. Không gắn một nhãn phiên bản theo trí nhớ rồi coi như dữ liệu đã xác nhận.

### 7.2. Đọc cấu trúc thời gian trong trace

Giả sử ứng dụng đã được instrument để tách bước lấy kết nối `pool.acquire` và bước chạy truy vấn. Đây là tên span minh họa do ứng dụng giả định tạo ra; không bảo đảm mọi thư viện hoặc integration đều có hai span như vậy.

```text
E02 — Quan sát trong tập trace được lưu của I0

Một số request chậm có pool.acquire khoảng 1,8 s;
span chạy truy vấn tương ứng khoảng 25 ms.
Nguồn: các trace cụ thể đã liên kết trong Notebook.
Cách chọn: lọc cùng service, env, route và version với nhóm bị ảnh hưởng;
xem cả trace chậm lẫn một số trace thông thường trong cùng cửa sổ.
Giới hạn: tập trace được giữ lại không được coi là mẫu ngẫu nhiên của
mọi request; không dùng tỷ lệ trong tập này làm tỷ lệ toàn hệ thống.
```

E02 làm H02 đáng kiểm tra hơn vì nó chỉ ra thời gian nằm ở bước trước khi chạy truy vấn. Tuy nhiên, nó chưa chỉ ra nguyên nhân làm cạn hoặc giữ kết nối: cấu hình pool, rò rỉ kết nối, transaction kéo dài, giới hạn ở phía cơ sở dữ liệu hoặc thay đổi tải vẫn có thể cần điều tra riêng.

Nếu chỉ có một span bao trùm cả acquire và query, hãy ghi rằng dữ liệu hiện tại chưa tách được hai phần. Không gán toàn bộ thời gian span đó cho việc chạy SQL.

### 7.3. Đối chiếu nguồn độc lập

Tìm tín hiệu liên quan trong đúng thời gian và nhóm chịu ảnh hưởng: số kết nối đang sử dụng, hàng đợi chờ, lỗi timeout hoặc log ứng dụng có trace ID. Mỗi nguồn chỉ đóng góp điều mà nó thực sự đo.

Ví dụ, một log có nội dung timeout khi lấy kết nối có thể củng cố việc xảy ra chờ kết nối. Nó không tự cho biết tổng số người dùng bị ảnh hưởng. Một biểu đồ cho thấy CPU database ổn định cũng chưa loại bỏ mọi dạng chậm database, vì nghẽn có thể nằm ở khóa, I/O hoặc tài nguyên khác chưa được quan sát.

Khi không có log phù hợp, ghi `không tìm thấy trong truy vấn và cửa sổ đã nêu`, rồi nêu giới hạn: log có được thu không, có bị lọc trước ingest không, đã nằm ngoài retention chưa, người xem có đủ quyền không. Chưa kiểm tra độ bao phủ thì không kết luận “không có lỗi”.

### 7.4. Ghi phép kiểm tra và kết quả riêng biệt

```text
T02 — Đối chiếu thời gian chờ và chạy truy vấn

Mục đích: Phân biệt H01 với H02 trong nhóm version 2026.11.17-b.
Cách làm: Đọc nhiều trace của nhóm trong I0, giữ liên kết cụ thể;
đối chiếu với metric pool đã có và log timeout trong cùng phạm vi.

Kết quả giả định:
- Có trace cho thấy chờ acquire dài, query ngắn.
- Metric liên quan cho thấy pool thường ở mức sử dụng cao trong I0.
- Có log timeout lấy kết nối với cùng service và version.

Diễn giải:
H02 được dữ liệu hiện có ủng hộ; H01 bị làm yếu trong tập đã xem.
Chưa xác định nguyên nhân khiến kết nối không sẵn sàng và chưa thể
khẳng định mọi request chậm đều đi qua cùng cơ chế.
```

Trong bản thật, viết rõ số trace đã kiểm tra nếu đếm được và mô tả cách chọn. “Nhiều trace” không thay thế được mô tả tập quan sát. Nếu chỉ xem trace chậm nhất, nói thẳng đó là các trường hợp cực đoan dùng để tìm cơ chế có thể xảy ra.
## 8. Khi cần phân tích dữ liệu ngay trong Notebook

Nếu một câu hỏi cần gom nhóm, tạo trường tính toán hoặc kết hợp nhiều tập dữ liệu, Notebook có Data Source cell và các khả năng phân tích bằng phép biến đổi hoặc SQL. Chọn nguồn có sẵn trong tài khoản và cấu hình ô theo dữ liệu thực tế; không giả định mọi loại dữ liệu đều được hỗ trợ trên mọi site. [Khả năng phân tích trong Notebook](https://docs.datadoghq.com/notebooks/advanced_analysis/)

Ví dụ câu hỏi có ích là: “Trong tập log timeout đã thu được, lỗi tập trung ở phiên bản nào?” Trước khi dựng phép tính, ghi rõ:

- Một hàng đầu vào đại diện cho dòng log, request hay một nhóm đã tổng hợp?
- Trường phiên bản có đủ ở mọi hàng không; hàng thiếu được xử lý thế nào?
- Một request có thể tạo nhiều dòng timeout không?
- Đang đếm log, đếm request phân biệt hay tính tỷ lệ trên một tập request khác?
- Nếu kết hợp dữ liệu, khóa nối có duy nhất không và có làm nhân số hàng không?

Chẳng hạn, nối bảng một request với ba log của request đó sẽ tạo ba hàng nếu cách nối cho phép. Đếm hàng sau phép nối rồi gọi là số request làm kết quả tăng sai. Bản ghi nên cho người đọc biết đơn vị đếm trước và sau mỗi bước.

Đặt phần diễn giải dưới ô phân tích:

```text
T03 — Phân bố log timeout theo phiên bản
Đầu vào: các log thỏa truy vấn đã lưu trong Data Source cell, cửa sổ I0.
Đơn vị đếm: dòng log, không phải request phân biệt.
Nhóm: version; giữ một nhóm riêng cho bản ghi thiếu version.
Mục đích: tìm nhóm cần điều tra sâu hơn.
Không dùng kết quả để: tính tỷ lệ request lỗi của toàn dịch vụ.
```

Theo tài liệu hiện tại, phần xem trước dataset trong ô phân tích hiển thị tối đa 100 hàng. Vì vậy, không lấy số hàng nhìn thấy trong preview làm tổng số bản ghi phù hợp. Dùng phép đếm trên tập dữ liệu tương ứng và kiểm tra giới hạn truy vấn trước khi đưa con số vào kết luận. [Xem và xuất dữ liệu phân tích](https://docs.datadoghq.com/notebooks/advanced_analysis/#viewing-and-exporting-data)

Không cần thêm SQL chỉ để làm Notebook trông phức tạp. Nếu hai biểu đồ với cùng bộ lọc và một bảng giải thích đã trả lời được câu hỏi, giữ cách trình bày đó. Phép biến đổi bổ sung chỉ hữu ích khi làm rõ một quan hệ mà cách xem trực tiếp chưa thể hiện được.

## 9. Ghi diễn tiến quan sát và hành động thành hai loại sự kiện

Một timeline điều tra nên phân biệt lúc phát hiện hiện tượng, lúc thực hiện thay đổi và lúc quan sát được tác dụng. Không ghi “14:40 khôi phục” nếu 14:40 mới là thời điểm bắt đầu triển khai biện pháp.

| Thời gian UTC+07:00 | Loại bản ghi | Nội dung giả định | Tham chiếu |
|---|---|---|---|
| 14:10 | Quan sát | Độ trễ request bắt đầu tăng trong nguồn đang xét | E01 |
| 14:22 | Quan sát | Nhóm phiên bản mới có dấu hiệu chịu ảnh hưởng rõ hơn | T01 |
| 14:32 | Kết quả kiểm tra | Tập trace đã xem cho thấy chờ acquire dài | E02, T02 |
| 14:40 | Hành động | Nhóm vận hành bắt đầu biện pháp giảm ảnh hưởng đã thống nhất | A01 |
| 14:45 | Quan sát | Bắt đầu cửa sổ R0 để theo dõi sau hành động | E03 |
| 15:10 | Kết quả kiểm tra | Kết thúc so sánh R0 với I0 và kiểm tra điều kiện tải | T04 |

Bảng trên là một kịch bản học tập, không khuyến nghị áp dụng một thay đổi pool cụ thể. Trên hệ thống thật, hành động phải theo quy trình vận hành và có thông tin đủ để đánh giá tác dụng, phạm vi cũng như cách quay lại cấu hình trước đó.

Trong Notebook, ghi chính xác hành động đã thực hiện: phiên bản, đối tượng áp dụng, người thực hiện hoặc nguồn xác nhận, thời điểm bắt đầu/kết thúc và liên kết thay đổi. Nếu chỉ nhận được thông tin “đang rollback”, ghi đó là thông tin được báo lại và còn chờ xác nhận hoàn tất.

Khi đã có dữ liệu R0, tách kết quả khỏi diễn giải:

```text
T04 — Quan sát sau A01

Kết quả giả định:
Trong R0, p95 quay về khoảng 260 ms; tín hiệu chờ kết nối giảm.
Request rate gần với I0 theo cùng nguồn metrics; chưa so sánh đầy đủ
phân bố loại request và các thay đổi đồng thời ở hệ thống phụ thuộc.

Diễn giải:
Ảnh hưởng giảm trong cửa sổ đã theo dõi. Kết quả tương thích với
việc giảm nghẽn ở bước lấy kết nối, nhưng chưa chứng minh nguyên nhân
gốc và chưa bảo đảm hiện tượng không tái diễn khi tải khác.
```

Một cuộc điều tra có thể đạt mục tiêu giảm ảnh hưởng trước khi xác định nguyên nhân gốc. Ghi hai trạng thái riêng, ví dụ `ảnh hưởng đã giảm trong R0` và `nguyên nhân gốc còn mở`, giúp nhóm không đóng nhầm phần việc còn thiếu.

## 10. Kết luận phải dẫn ngược được về bằng chứng

Tránh câu kết luận quá rộng như “đã xác nhận database là nguyên nhân”. Trong ví dụ này, thời gian chờ lấy kết nối nằm ở phía ứng dụng và còn nhiều cơ chế có thể làm nó tăng. Việc ghi một nguyên nhân cụ thể hơn mức dữ liệu cho phép sẽ hướng hành động tiếp theo sai chỗ.

Một bản kết luận có thể là:

```text
Kết luận cập nhật lúc 16:20 UTC+07:00

Trong phạm vi checkout-api/prod, route POST /checkout và cửa sổ I0,
dữ liệu hiện có ủng hộ nhận định rằng một phần request chậm bị kéo dài
ở bước lấy kết nối. Căn cứ: E02, T02 và nguồn metric pool đã đối chiếu.
H01 bị làm yếu trong tập trace đã xem vì thời gian chạy truy vấn không
tăng tương ứng; chưa loại trừ vấn đề truy vấn ở những request khác.

Sau A01, ảnh hưởng giảm trong R0 theo T04. Chưa đủ bằng chứng xác định
vì sao kết nối không sẵn sàng. Cần kiểm tra đường trả kết nối, transaction
và cấu hình của nhóm phiên bản bị ảnh hưởng trước khi kết luận nguyên
nhân gốc.

Giới hạn: trace được lưu chỉ bao phủ một phần request; chưa kiểm tra
đầy đủ mọi instance; so sánh sau hành động chưa kiểm soát mọi khác biệt
tải và mọi thay đổi đồng thời.
```

Với mỗi giả thuyết, cập nhật kết quả cuối thay vì xóa những ý đã sai:

| Giả thuyết | Trạng thái cuối của cuộc điều tra hiện tại | Việc còn thiếu |
|---|---|---|
| H01 — truy vấn chậm | Bị làm yếu trong tập đã xem | Chưa khảo sát toàn bộ loại truy vấn |
| H02 — chờ kết nối | Được bằng chứng hiện có ủng hộ | Chưa xác định cơ chế gây thiếu kết nối |
| H03 — sai phạm vi biểu đồ | Bị làm yếu sau đối chiếu | Tiếp tục chuẩn hóa tag cho dữ liệu còn thiếu |

Phần việc tiếp theo nên có điều kiện hoàn thành đo được:

| Mã | Hành động | Phụ trách trong ví dụ | Điều kiện hoàn thành |
|---|---|---|---|
| A02 | Kiểm tra đường lấy và trả kết nối của phiên bản liên quan | Nhóm Checkout | Có kết quả tái hiện hoặc bằng chứng loại trừ từng đường nghi vấn |
| A03 | Bổ sung đo thời gian chờ nếu hiện chỉ có span gộp | Nhóm ứng dụng | Nhìn tách được acquire và query trong môi trường kiểm thử |
| A04 | Kiểm tra tag phiên bản bị thiếu | Nhóm nền tảng | Xác định nguồn thiếu và cách kiểm tra sau sửa |
| A05 | Theo dõi dưới tải đại diện sau khi sửa | Nhóm Checkout | Có cửa sổ quan sát, tải và tiêu chí độ trễ được ghi trước |

Trong Notebook thật, thay tên nhóm minh họa bằng người hoặc nhóm đã nhận việc và bổ sung hạn xử lý phù hợp. Việc ghi một tên vào bảng không thay thế việc thống nhất phân công trong quy trình của tổ chức.

## 11. Giữ bằng chứng hữu ích khi dữ liệu thay đổi hoặc hết retention

Cần phân biệt truy vấn có thể chạy lại, ảnh của một biểu đồ và dữ liệu cụ thể được lưu trong tài liệu. Chúng phục vụ các mục đích khác nhau:

| Hình thức | Giá trị chính | Giới hạn cần ghi |
|---|---|---|
| Biểu đồ với truy vấn gốc | Mở lại cấu hình và phân tích tiếp khi dữ liệu còn sẵn | Kết quả phụ thuộc retention, quyền và truy vấn hiện tại |
| Ảnh chụp biểu đồ | Giữ hình ảnh quan sát tại một thời điểm | Không thay thế dữ liệu thô hoặc mọi chi tiết truy vấn |
| Liên kết tới log/trace | Đi sâu vào bản ghi cụ thể | Có thể không truy cập được về sau |
| Trích đoạn cần thiết | Giữ nội dung trực tiếp hỗ trợ lập luận | Phải giữ ngữ cảnh và loại bỏ thông tin không cần chia sẻ |
| Kết quả tổng hợp đã ghi | Người đọc hiểu nhận định ngay trong tài liệu | Cần nguồn, phép tính và phạm vi để kiểm chứng |

Datadog tự tạo snapshot cho biểu đồ dùng khoảng thời gian cố định. Snapshot là ảnh tĩnh; hãy giữ cả cấu hình và chú thích cần thiết để người đọc hiểu ảnh đang chứng minh điều gì. [Graph snapshots](https://docs.datadoghq.com/notebooks/#graph-snapshots)

Notebook cũng có dạng nội dung lưu log. Tài liệu Notebooks Flavored Markdown mô tả saved log như một snapshot vẫn xem được khi log nguồn đã ra ngoài retention. Điều này khác với việc chỉ dán liên kết đến log. [Nội dung saved logs trong Notebook](https://docs.datadoghq.com/notebooks/notebooks_flavored_markdown/)

Không suy ra rằng mọi log, trace hoặc tập dữ liệu được liên kết trong Notebook đều được lưu vô thời hạn. Ghi rõ loại bằng chứng đã giữ, thời điểm lưu và phần nào vẫn phải truy vấn từ nguồn. Nếu cần giữ một trích đoạn, chọn đúng phần hỗ trợ lập luận, chẳng hạn thời gian, loại lỗi và ID cần thiết để đối chiếu.

Chú ý nội dung sao chép có thể gồm token, chuỗi kết nối, thông tin cá nhân hoặc payload khách hàng. Một báo cáo kỹ thuật thường chỉ cần trường liên quan tới lỗi, không cần toàn bộ bản ghi. Nếu đã lược bỏ hay ẩn giá trị, ghi rõ điều đó để người đọc hiểu vì sao không thể tái lập mọi chi tiết từ trích đoạn.

## 12. Cộng tác mà vẫn giữ được mạch lập luận

Để nhiều người bổ sung bằng chứng, thống nhất một quy ước nhẹ: mỗi người thêm quan sát có thời gian và nguồn, dùng mã tham chiếu chung, còn kết luận tổng hợp có người chịu trách nhiệm cập nhật. Không cần biến từng dòng ghi chú thành một quy trình phê duyệt.

Ví dụ hai nhận xét cùng có thể được giữ:

```text
15:00 — Người điều tra A: H01 có vẻ phù hợp từ biểu đồ tổng E01;
chưa xem cấu trúc trace.

15:15 — Người điều tra B: Sau T02, dữ liệu hiện tại nghiêng về H02.
Nhận định trước dựa trên E01 chưa đủ để tách chờ kết nối và chạy query.
```

Cách ghi này giúp thấy tri thức đã thay đổi thế nào. Người đọc không cần đoán vì sao một giả thuyết từng được ưu tiên hoặc thử lại cùng một hướng đã có kết quả.

Version History của Notebook cho phép xem, khôi phục hoặc tạo bản sao từ phiên bản trước. Xem trước một phiên bản không thay đổi tài liệu chung; khôi phục sẽ cập nhật Notebook cho mọi người và thêm một mục lịch sử. Vì vậy, khi chỉ muốn thử một cách trình bày khác từ bản cũ, cân nhắc tạo bản sao thay vì khôi phục tài liệu đang được nhóm sử dụng. [Version History cho Notebook](https://docs.datadoghq.com/notebooks/guide/version_history/)

Trước khi bàn giao, kiểm tra người nhận có thể đọc Notebook và mở được nguồn cần thiết. Quyền đọc tài liệu và khả năng truy cập dữ liệu nền cần được kiểm tra riêng. Đừng dùng một tài khoản quản trị để kết luận rằng người đọc thông thường cũng mở được mọi liên kết.

Đối với người chỉ đọc kết quả, phần tóm tắt cần tự đủ nghĩa: ảnh hưởng, phạm vi, kết luận hiện tại, giới hạn và việc còn mở. Họ không nên phải chạy lại một chuỗi truy vấn mới biết nhóm đã xác nhận điều gì.

## 13. Bài thực hành: tạo một hồ sơ điều tra nhỏ

Dùng dữ liệu sẵn có mà bạn được phép xem hoặc một tập dữ liệu mô phỏng đã chuẩn bị. Bài tập không yêu cầu gây lỗi, đổi cấu hình production hay tạo thêm tải lên dịch vụ.

1. Chọn một hiện tượng hẹp, chẳng hạn độ trễ tăng ở một route trong một cửa sổ đã biết. Ghi câu hỏi, dịch vụ, môi trường, khoảng thời gian và múi giờ.
2. Tạo Notebook và thêm cấu trúc ở phần 3. Ghi trạng thái ban đầu là `đang điều tra` hoặc `thực hành với dữ liệu mô phỏng`.
3. Viết ít nhất hai giả thuyết có dự đoán khác nhau. Với mỗi giả thuyết, nêu một quan sát có thể làm nó yếu đi.
4. Thêm một biểu đồ làm bằng chứng cho hiện tượng. Ghi tên nguồn, đơn vị, bộ lọc, phép tổng hợp, cửa sổ và giới hạn.
5. Thêm một nguồn bổ sung phù hợp, chẳng hạn một nhóm trace hoặc log. Nếu không có, ghi chính xác dữ liệu còn thiếu và phép kiểm tra chưa thực hiện được.
6. Thực hiện một phép đối chiếu chỉ đọc: theo phiên bản, theo cửa sổ thời gian hoặc theo thành phần của request. Lưu cả cách chọn và kết quả.
7. Viết kết luận có dẫn mã bằng chứng. Tách kết quả quan sát khỏi diễn giải, nêu một giới hạn còn tồn tại.
8. Bổ sung một việc tiếp theo có người phụ trách giả định hoặc thật, cùng điều kiện hoàn thành. Đánh dấu rõ nếu chưa có ai nhận việc.
9. Mở lại Notebook để kiểm tra cửa sổ mặc định, thời gian riêng của các ô và liên kết nguồn. Nhờ một người có quyền phù hợp đọc thử nếu hoạt động cộng tác đã được thống nhất.

Sản phẩm đạt mục tiêu học tập khi một người đọc khác có thể giải thích lại: vấn đề gì đã xảy ra, vì sao từng giả thuyết được giữ hoặc bị làm yếu, dữ liệu nào hỗ trợ kết luận và điều gì vẫn chưa biết. Không đánh giá bài tập bằng số biểu đồ hoặc độ dài tài liệu.

Notebook hoàn chỉnh của cuộc điều tra là một mạch lập luận có nguồn: từ câu hỏi đến giả thuyết, từ phép kiểm tra đến bằng chứng, rồi đến kết quả và việc cần tiếp tục. Giữ rõ các mắt xích đó giúp nhóm sử dụng lại dữ liệu khi sự cố lặp lại hoặc khi cần xem xét một kết luận cũ.