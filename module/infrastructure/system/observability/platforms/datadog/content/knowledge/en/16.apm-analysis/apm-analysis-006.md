# So sánh Live Search với dữ liệu đã được index

Bạn vừa tạo một request lỗi trong môi trường lab và tìm thấy span bằng Live Search. Một thời gian sau, cùng query không còn trả lại span đó trong tìm kiếm lịch sử. Điều này chưa đủ để kết luận Agent làm mất trace: dữ liệu dùng cho quan sát gần hiện tại và dữ liệu được giữ để tìm lâu hơn có thể thuộc hai phạm vi khác nhau.

Trong Datadog APM, cần phân biệt **những spans đã được ingest để quan sát trong cửa sổ live** với **những spans được chọn để index và giữ theo chính sách tìm kiếm lịch sử**. Trước ingestion còn có instrumentation cùng các quyết định sampling hoặc thu thập khác.

Bài học giải thích cách chọn chế độ tìm, đối chiếu kết quả và kiểm chứng chính sách. Độ dài cửa sổ live, thời gian lưu cùng khả năng theo sản phẩm phải được xác nhận trong organization hiện tại; không dùng một con số nhớ từ gói khác để lập kế hoạch giữ bằng chứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt request thật, span được tạo, span được ingest và span được index.
- Chọn Live Search cho điều tra gần hiện tại và tìm kiếm dữ liệu index cho nhu cầu lịch sử.
- Giải thích vì sao một span có trong live nhưng không có trong tập index.
- Nhận diện retention filters khác sampling trước ingestion.
- Kiểm tra cùng một span bằng thời gian, query và định danh phù hợp.
- Tránh suy tổng request hoặc error rate từ tập spans được giữ có chọn lọc.
- Đặt chính sách lưu theo câu hỏi điều tra cùng mức sử dụng cần quản lý.

Bạn nên hiểu trace gồm nhiều span, còn mỗi span có service, resource, thời gian và thuộc tính theo instrumentation.

## 2. Vẽ đường dữ liệu trước khi so hai chế độ

```mermaid
flowchart LR
    A[Request hoặc công việc thực tế] --> B[Instrumentation tạo spans]
    B --> C[Thu thập / sampling / chuyển tiếp theo cấu hình]
    C --> D[APM ingestion]
    D --> E[Live Search trong cửa sổ gần hiện tại]
    D --> F[Chính sách chọn spans để index]
    F --> G[Tìm kiếm dữ liệu index trong thời gian lưu tương ứng]
```

Sơ đồ là mô hình để phân biệt trách nhiệm, không biểu diễn mọi chi tiết nội bộ hoặc mọi loại dữ liệu APM.

### Hai câu hỏi riêng

```text
Dữ liệu có tới APM ingestion không?

Trong dữ liệu đã tới, phần nào được giữ để tìm lịch sử?
```

Một retention filter ở bước sau không tạo lại span chưa được instrument hoặc đã không đi tới ingestion. Một Agent gửi dữ liệu thành công cũng chưa chứng minh mọi span sẽ được index.

## 3. Live Search phục vụ dữ liệu gần hiện tại

Live Search hỗ trợ khám phá spans đã được ingest trong một cửa sổ ngắn gần hiện tại, theo khả năng cùng giới hạn tìm kiếm của sản phẩm. Nó có ích khi bạn muốn nhìn dữ liệu mới mà chưa cần index toàn bộ tập đó để giữ lâu.

Các nhu cầu điển hình:

- Kiểm tra một dịch vụ mới có gửi spans không.
- Xem resource, version và thuộc tính đang thực sự được phát.
- Tìm request lab vừa tạo.
- Kiểm tra lỗi hoặc độ trễ đang diễn ra.
- Đánh giá filter dự kiến dựa trên dữ liệu mới.

### “Live” không có nghĩa mọi request thật

Live Search chỉ có thể dùng dữ liệu đã tới phạm vi ingestion liên quan. Những phần chưa được instrument, bị chọn lọc trước đó hoặc lỗi đường gửi không tự xuất hiện ở đây.

Một số danh sách hoặc biểu đồ có giới hạn hiển thị và cách tổng hợp. Số dòng đang thấy không nên được mặc định là toàn bộ spans khớp query.

### Cửa sổ di chuyển theo thời gian

Khi thời gian trôi, span cũ ra khỏi phạm vi live. Việc mở lại một link với khoảng tương đối không đóng băng tập dữ liệu tại lúc bạn chia sẻ.

Ghi thời gian tuyệt đối cùng định danh nếu record đó cần được dùng làm bằng chứng tiếp theo. Chỉ đánh dấu bookmark không tự thay chính sách lưu.

## 4. Dữ liệu index phục vụ tìm kiếm lịch sử

Spans được index là phần được giữ theo những chính sách retention và khả năng sản phẩm tương ứng. Tập này hỗ trợ điều tra sau khi cửa sổ live đã qua.

Có thể dùng để:

- Xem lại một lỗi được phát hiện muộn.
- So các mẫu request giữa những lần triển khai.
- Tìm span theo một thuộc tính của sự kiện cũ.
- Bàn giao một cuộc điều tra trong phạm vi thời gian dữ liệu còn được giữ.

Việc index có thể chịu các chính sách do hệ thống và organization áp dụng. Cần biết những filter hoặc cơ chế giữ nào đang có hiệu lực; không mặc định mỗi organization chỉ có một quy tắc giữ mọi lỗi.

### Index không đồng nghĩa giữ vô hạn

Dữ liệu chỉ tìm được trong phạm vi lưu cùng quyền tương ứng. Một link trace cũ có thể không còn mở đủ dữ liệu sau khi điều kiện lưu thay đổi hoặc thời gian đã qua.

Không suy từ tên “indexed” rằng mọi raw payload của request được giữ ở mọi đích hoặc có một bản archive APM riêng đã được cấu hình.

## 5. Bảng so sánh hai góc tìm

| Khía cạnh | Live Search | Tìm dữ liệu đã index |
| --- | --- | --- |
| Thời gian sử dụng | Khoảng gần hiện tại trong cửa sổ live | Khoảng còn trong thời gian lưu của tập index |
| Điểm mạnh | Khám phá dữ liệu mới ingest và kiểm tra nguồn | Điều tra lịch sử trên phần đã được giữ |
| Phụ thuộc ingestion | Có | Có |
| Phụ thuộc chính sách index | Không yêu cầu mọi span trong cửa sổ live phải được index để quan sát theo cơ chế live | Có, đối với tập spans được tìm trong chế độ này |
| Có toàn bộ request thực tế không? | Không tự bảo đảm | Không tự bảo đảm |
| Có cùng tập kết quả không? | Có thể rộng hơn phần được giữ ở thời điểm tương ứng | Có thể là tập con được chọn theo chính sách |
| Có dùng như snapshot không? | Không tự đóng băng dữ liệu | Dữ liệu còn chịu retention và quyền |

Hai chế độ không phải hai tên của cùng một query trên cùng tập dữ liệu. Khi so, phải ghi rõ chế độ, thời gian và những filter đang dùng.

## 6. Retention filter khác sampling trước ingestion

Cần tách các quyết định:

```text
Instrumentation:
Có tạo span cho thao tác không?

Thu thập và chuyển tiếp:
Span nào được đưa tới APM ingestion theo cấu hình?

Index retention:
Trong phần đã ingest, span nào được chọn để tìm lâu hơn?
```

Tùy pipeline, các quyết định sampling hoặc giới hạn có thể nằm ở tracer, Agent hay chặng tương ứng. Không áp một cơ chế chung cho mọi nguồn.

### Giữ mọi lỗi đã ingest chưa phải giữ mọi lỗi thật

Giả sử một chính sách chọn giữ đầy đủ những span lỗi khớp điều kiện trong tập đã ingest. Một request lỗi không có instrumentation hoặc không tới ingestion vẫn không được quy tắc đó tạo lại.

Ngoài ra, “error” còn phải theo đúng span và field mà filter đánh giá. Một lỗi ở span con có thể không đồng nghĩa request cha được đánh dấu lỗi.

### Đổi filter không tạo backfill tự động

Mở rộng retention filter cho dữ liệu mới không tự làm những spans trước đây không được giữ xuất hiện trở lại như đã index từ đầu.

Nếu sản phẩm có cơ chế đặc thù cho một tình huống lịch sử, phải xác nhận nguồn cùng khả năng đó. Không mặc định có phương án phục hồi từ một kho chưa được cấu hình.

## 7. Span được index và toàn bộ trace là hai mức cần phân biệt

Một retention rule có thể nói về span khớp thuộc tính. Một trace có nhiều service và nhiều span, không phải mọi span đều có cùng field hoặc kết quả.

Ví dụ:

```text
Trace checkout
└─ HTTP server checkout: thành công nhờ fallback
   ├─ HTTP client payment: một lần thử lỗi
   └─ thao tác fallback: thành công
```

Một filter theo error có thể quan tâm span client lỗi. Query chỉ tìm error trên server span có thể không chọn cùng tập.

Khi mở một span, giao diện có thể hiển thị thêm context của trace theo khả năng dữ liệu. Không suy từ việc thấy một cây trace rằng mọi span trong cây đều có cùng trạng thái index và có thể được tìm độc lập bằng mọi thuộc tính sau này.

### Xác định đối tượng điều tra

Bạn muốn:

- Tìm một span lỗi cụ thể?
- Xem request đầu vào có lỗi không?
- Xem mọi thao tác trong một trace mẫu?
- Đếm số lần một phụ thuộc lỗi?

Những câu hỏi này có tập span khác nhau. Chọn đúng trước khi so Live Search với indexed search.

## 8. Một ví dụ định lượng để thấy tập dữ liệu thu hẹp

Giả định để tính tay:

- Có 1.000 HTTP request đầu vào.
- Mỗi request tạo đúng một server span thuộc phạm vi bài toán.
- Chỉ xét server spans đó, không cộng child spans.
- 600 server spans tới ingestion theo đường thu thập giả định.
- Trong 600 spans, 120 được chọn index theo chính sách ví dụ.

```text
1.000 request thật
→ 1.000 server spans được tạo
→ 600 server spans ingest
→ 120 server spans index.
```

Live Search trong cửa sổ phù hợp có thể giúp khám phá tập ingest theo cơ chế của nó. Sau cửa sổ live, tìm lịch sử sẽ phụ thuộc phần được giữ, không tự bao gồm 480 server spans còn lại của ví dụ.

Các số này chỉ minh họa. Chúng không phải tỷ lệ mặc định hoặc cơ chế giá của Datadog.

### Không suy tỷ lệ lỗi toàn hệ thống từ 120 spans

Nếu retention ưu tiên lỗi hoặc chậm, tập index không phải mẫu ngẫu nhiên đều của 1.000 request. Tỷ lệ error trên tập đó có thể cao hơn tỷ lệ thật.

Cũng không tự lấy kết quả nhân với một hệ số để khôi phục mọi thống kê nếu chưa có mô hình chọn mẫu cùng cơ chế trọng số phù hợp.

## 9. Thống kê service và kết quả search có thể có nguồn khác

Trang service có thể hiển thị metrics hoặc thống kê APM trong khi Trace Explorer đang liệt kê những spans được tìm. Phạm vi cùng cách tạo dữ liệu có thể khác.

Không dùng:

```text
Số dòng trace thấy trên màn hình
= tổng request của service.
```

Cần kiểm tra:

- Operation nào được thống kê?
- Một dòng là span hay một trace theo chế độ hiển thị?
- Có giới hạn kết quả hoặc cách nhóm không?
- Dữ liệu dựa trên tập ingest hay tập index?
- Bộ lọc, khoảng thời gian và chính sách chọn dữ liệu là gì?

Không khẳng định mọi số liệu service đều không bị ảnh hưởng bởi mọi dạng sampling. Xác nhận nguồn chỉ số cụ thể trước khi đối chiếu.

### Tập search hữu ích cho mẫu điều tra

Một span chậm được tìm giúp xem thời gian và thuộc tính của thao tác đó. Nó hỗ trợ kiểm tra cơ chế, không tự đại diện tỷ lệ mọi request chậm.

Kết hợp dữ liệu tổng hợp phù hợp để đánh giá phạm vi tác động.

## 10. Chọn Live Search trong một vòng điều tra mới

Ví dụ dịch vụ lab vừa được instrument:

1. Chọn đúng site, organization và môi trường.
2. Tạo một ít request có thời điểm rõ.
3. Mở cửa sổ live phù hợp.
4. Lọc theo service cùng env thực tế.
5. Đọc resource, duration, lỗi và những field dự kiến.
6. Mở span hoặc trace mẫu để xác nhận nội dung.
7. Ghi lại những câu hỏi cần giữ dữ liệu để xem sau.

Một query nền minh họa:

```text
service:checkout-api env:lab
```

Có thể thêm status hoặc những thuộc tính đã được xác nhận theo cú pháp tìm kiếm được hỗ trợ. Đừng dùng một query quá hẹp khi chính field đó đang được kiểm tra.

### Khi không thấy dữ liệu live

Kiểm tra instrumentation, đích Agent, chuyển tiếp, ingestion, site, organization và thời gian. Cũng xem bộ lọc có khớp dữ liệu sau xử lý không.

Chưa thấy trong live không tự là do retention filter: đó có thể là vấn đề trước bước index.

## 11. Chọn indexed search cho điều tra lịch sử

Khi sự kiện đã nằm ngoài cửa sổ live:

1. Chọn khoảng tuyệt đối bao phủ thời điểm sự kiện.
2. Xác nhận dữ liệu còn trong thời gian lưu của tập liên quan.
3. Lọc cùng service, env và operation theo ý định.
4. Dùng trace/span ID hoặc một thuộc tính lab nếu có và còn được giữ.
5. Xem chính sách retention nào có thể đã chọn record.
6. Đọc giới hạn của tập kết quả trước khi suy rộng.

Một query không có kết quả có thể nghĩa span đó không được index, đã ra ngoài retention, không thuộc quyền hoặc filter đang sai. Cần bằng chứng để phân biệt.

### Thời gian tương đối dễ gây nhầm

Một saved query vẫn dùng “gần đây” sẽ trả một khoảng khác khi mở lại. Link không tự giữ dữ liệu hay bảo đảm mở đúng record cũ.

Ghi timestamp, timezone, service cùng những ID được phép thay vì chỉ giữ một ảnh chụp không có phạm vi.

## 12. Kiểm chứng cùng một span qua hai góc nhìn

Dùng một workload lab nhỏ và điều kiện thu thập đã được hiểu. Giả sử `W` là cửa sổ live mà giao diện hiện tại cung cấp.

| Mốc | Việc cần làm | Bằng chứng |
| --- | --- | --- |
| T0 | Tạo request lab | Nguồn cùng thời điểm đã xác nhận |
| Trong W | Tìm ở Live Search | Span ID, trace ID, service và thuộc tính |
| Khi đủ thời gian xử lý | Tìm phần index theo chế độ phù hợp | Cùng span có được giữ không? |
| Sau W nhưng còn trong retention cần kiểm tra | Tìm lịch sử bằng khoảng tuyệt đối | Record còn tìm được theo chính sách? |

Đừng so hai query có khác env, resource hoặc loại span rồi coi khác kết quả là do chế độ.

### Không cần chờ hết mọi thời hạn để biết cấu hình

Thông tin chính sách cùng khả năng kiểm tra trạng thái có thể giúp xác định một phần kết quả sớm hơn. Phép thử thời gian là bằng chứng bổ sung, không thay việc đọc cấu hình có hiệu lực.

Trong bài học, bạn chỉ thiết kế phép thử. Không cần giữ một tiến trình hoặc tạo tải liên tục suốt cửa sổ live.

## 13. Khi live có nhưng index không có

Đi theo chuỗi:

```text
Đã xác nhận cùng một span trong live?
        ↓
Thời gian search lịch sử và timezone đúng?
        ↓
Query dùng đúng field và giá trị sau xử lý?
        ↓
Chính sách index có chọn span đó trong phạm vi ingest không?
        ↓
Dữ liệu đã đủ thời gian xử lý và còn trong retention không?
        ↓
Người xem có đúng quyền cùng ngữ cảnh không?
```

Cần biết chính sách đã có hiệu lực vào thời điểm span được xử lý. Cấu hình hiện tại có thể đã thay sau đó.

### Lỗi phạm vi thường gặp

- Filter giữ request server lỗi nhưng span cần tìm là client thành công hoặc ngược lại.
- Resource có URL động không khớp tên template dự kiến.
- Version mới chưa có trong điều kiện giữ.
- Error field không có ngữ nghĩa như người viết filter nghĩ.
- Query lịch sử tìm giờ địa phương trong phạm vi đang hiểu UTC.

Không đổi API key chỉ vì record đã từng có ở live nhưng không được giữ lịch sử theo chính sách.

## 14. Khi cả live và index đều không có

Bắt đầu ở những chặng trước khi quyết định index:

- Request hoặc công việc đã xảy ra chưa?
- Instrumentation có bao phủ thao tác không?
- Tracer đã nạp vào đúng tiến trình chưa?
- Active context và việc kết thúc span có đúng không?
- Exporter có gửi tới đúng Agent hoặc bộ thu nhận không?
- Có sampling, giới hạn hoặc lỗi trước ingestion không?
- Site, organization và những tag tìm kiếm có đúng không?

Agent nhận traces từ một dịch vụ khác chưa chứng minh nguồn đang kiểm tra đã đi qua. CPU metrics hoạt động cũng không xác nhận pipeline APM.

Nếu chỉ thấy một phần trace, kiểm tra propagation và phạm vi dữ liệu từng service. Không mặc định mọi span con thiếu đều do index retention.

## 15. Đọc thuộc tính và khả năng tìm kiếm

Live Search có giá trị để xem thuộc tính mới trước khi quyết định giữ hoặc phân tích lâu hơn. Cần xác nhận field thực tế trên span, không suy từ biến trong mã.

Những điều cần kiểm tra:

```text
Tên field và vị trí.
Kiểu số, chuỗi hoặc cấu trúc.
Đơn vị duration nếu là custom attribute.
Dạng trace/span ID.
Tập giá trị và dữ liệu nhạy cảm.
Khả năng query hoặc tổng hợp được hỗ trợ.
```

Một số thuộc tính không hiển thị trong cột mặc định vẫn có thể có trong span đầy đủ. Ngược lại, thêm một cột hoặc cấu hình facet không tự tạo giá trị cho những spans chưa có field.

Không biến request ID hoặc user ID thành tag custom metrics chỉ để có cách tìm từng span. Tìm kiếm sự kiện cùng metrics tổng hợp là hai nhu cầu khác nhau.

## 16. Thiết kế retention theo câu hỏi điều tra

Trước khi mở rộng indexing, viết nhu cầu:

- Loại sự cố nào thường được phát hiện sau cửa sổ live?
- Service và môi trường nào thuộc phạm vi?
- Cần giữ những resource, lỗi hoặc nhóm quan sát nào?
- Cần bao lâu để bàn giao và hoàn tất điều tra?
- Có đủ context trace để hiểu record được giữ không?
- Mức sử dụng được theo dõi bởi ai?

Không chọn giữ mọi thứ chỉ vì một lần tìm lịch sử trống. Cũng không chỉ giữ một nhóm lỗi nhỏ nếu cuộc điều tra cần so mẫu thành công cùng thất bại.

### Không đánh đồng filter giữ với ngưỡng phát hiện

Một retention filter quyết định dữ liệu được giữ theo cơ chế đó. Nó không tự là monitor thông báo khi có tác động và không thay định nghĩa mục tiêu dịch vụ.

Một filter ưu tiên chậm có thể giúp lấy mẫu điều tra. Nó không biến tập index đó thành phân bố đại diện của toàn lưu lượng để tính tỷ lệ mọi request vượt ngưỡng.

## 17. Thay đổi chính sách cần được kiểm chứng đầu cuối

Một quy trình:

1. Ghi chính sách hiện tại cùng câu hỏi còn thiếu.
2. Chọn phạm vi sửa và dự kiến mức dữ liệu được chọn.
3. Dùng fixture hoặc span lab đại diện để kiểm tra filter.
4. Áp dụng theo quyền cùng quy trình quản trị organization.
5. Tạo một ít dữ liệu mới.
6. Xác nhận trong live và phần index theo cơ chế hỗ trợ.
7. Đọc lại record cùng field quan trọng.
8. Theo dõi mức sử dụng, độ bao phủ và query cần giữ.
9. Ghi mốc để giải thích lịch sử trước và sau.

Một preview khớp điều kiện chưa chứng minh span thực tế đã ingest hoặc được giữ. Một probe mới thành công cũng chưa chứng minh mọi nguồn cùng rollout đã nhận cấu hình mới.

Nếu cần trả lại chính sách trước, hiểu dữ liệu đã được chọn hoặc không được chọn có vòng đời riêng. Thay filter không phải thao tác hoàn tác mọi quyết định lịch sử.

## 18. Chi phí và dữ liệu nhạy cảm cần đánh giá theo từng chặng

Ingestion cùng indexing có thể có mức sử dụng riêng theo sản phẩm và điều khoản. Giảm phần index không tự làm dữ liệu chưa từng đi qua ingestion.

Ngược lại, giảm dữ liệu trước ingestion ảnh hưởng cả khả năng dùng Live Search cho phần đó. Đây là đánh đổi về bằng chứng cần được ghi rõ.

Không suy chi phí bằng một công thức chung từ số trace đang thấy. Cần biết:

```text
Loại dữ liệu và nguồn đo mức sử dụng.
Lượng ingest.
Lượng hoặc chính sách index.
Thời gian lưu cùng cấu hình sản phẩm.
Tag và những metrics được tạo nếu có.
```

Dữ liệu không được giữ lịch sử vẫn có thể đã được xử lý trong cửa sổ live theo cơ chế. Nếu một trường không được phép gửi, cần xử lý trước đúng ranh giới, không chỉ loại khỏi index.

Không dùng secret thật để thử khả năng tìm field. Dùng dữ liệu giả cùng chính sách rõ về bản sao được quan sát.

## 19. Mẫu ghi nhận so sánh live và index

```text
Câu hỏi điều tra:
Organization / site:
Service / env / operation / resource:
Tracer, Agent hoặc đường thu thập:

Request lab và thời điểm UTC:
Trace ID / span ID được phép:
Field cùng kết quả mong muốn:
Chế độ tìm và cửa sổ live đã xác nhận:
Query / filter / phạm vi thời gian:

Bằng chứng ingestion:
Kết quả Live Search:
Chính sách index có hiệu lực tại thời điểm đó:
Kết quả tìm dữ liệu index:
Retention và quyền đã kiểm tra:

Điều đã xác nhận:
Chặng cuối còn bằng chứng:
Lý do khác tập kết quả nếu đã biết:
Giới hạn suy rộng số liệu:
Thay đổi đề xuất và mức sử dụng cần đánh giá:
```

Không ghi API key, token hoặc payload người dùng không cần thiết. ID tracing dùng để tham chiếu dữ liệu theo quyền, không thay thông tin xác thực.

## 20. Bài tập thực hành tư duy

Một request lỗi lab xuất hiện trong Live Search. Người vận hành lưu link có khoảng tương đối. Hôm sau họ không tìm thấy và thêm rule giữ mọi lỗi, rồi kết luận record cũ sẽ quay lại. Họ cũng tính error rate bằng số spans lỗi chia cho mọi spans trong tập index ưu tiên lỗi.

Hãy trả lời:

1. Những phạm vi dữ liệu nào đang bị trộn?
2. Link tương đối có giữ đúng thời điểm request cũ không?
3. Rule mới có tự index lại dữ liệu cũ đã không được giữ không?
4. Cần kiểm tra field lỗi trên span nào của trace?
5. Tập index ưu tiên lỗi có đại diện error rate request toàn service không?
6. Nếu live không còn record, bằng chứng nào vẫn có thể kiểm tra về cấu hình cùng phạm vi?
7. Một probe mới cần được đối chiếu qua hai chế độ ra sao?
8. Những phần mức sử dụng và độ bao phủ nào cần đánh giá trước khi mở rộng chính sách?

Bài làm đạt yêu cầu khi tách nguồn thật, ingest, index và query, đồng thời không coi một cấu hình tương lai là phục hồi lịch sử tự động.

## 21. Tự kiểm tra

1. Live Search và indexed search phục vụ hai thời điểm điều tra nào?
2. Vì sao dữ liệu live không tự là toàn bộ request thực tế?
3. Sampling trước ingestion khác retention filter sau ingestion như thế nào?
4. Span được index khác toàn trace ở mức dữ liệu cần xác nhận ra sao?
5. Vì sao số dòng search không thể tự dùng thay tổng request?
6. Khi live có nhưng index không có, cần kiểm tra những điều kiện nào?
7. Khi cả hai đều không có, vì sao nên quay lại instrumentation cùng đường gửi?
8. Thay filter cần ghi mốc và giới hạn lịch sử như thế nào?
9. Giảm index có đánh đổi khác giảm ingestion ra sao?

Hãy trả lời bằng cùng một span, thời điểm quan sát và chính sách có hiệu lực. Hai góc tìm có giá trị khi bạn biết dữ liệu đã tới đâu, được giữ tới mức nào và câu hỏi nào có thể được trả lời từ tập đang xem.
