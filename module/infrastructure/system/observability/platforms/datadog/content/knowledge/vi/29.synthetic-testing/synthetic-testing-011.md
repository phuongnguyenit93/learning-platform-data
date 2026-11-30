# Phân biệt lỗi ứng dụng, lỗi môi trường test và test không ổn định

Synthetic Monitoring giúp phát hiện một hành vi không đạt kỳ vọng, nhưng kết quả màu đỏ chưa nói được phải sửa thành phần nào. Browser có thể chưa khởi động, request có thể bị chặn trước khi tới API, hoặc ứng dụng đã trả dữ liệu đúng nhưng assertion nhắm nhầm phần tử.

Việc phân loại cần dựa trên chuỗi bằng chứng từ run cụ thể đến hệ thống liên quan. Cách làm này giúp chuyển failure tới đúng owner, giữ được tín hiệu sự cố thật và tránh dùng retry hay timeout như cách che mọi vấn đề.

Bài học sử dụng luồng xem báo cáo lab làm ví dụ: người dùng thử đăng nhập, chọn báo cáo mẫu, mở phần preview và nhận trạng thái sẵn sàng. Mọi tên, dữ liệu và tình huống của ví dụ là giả định để học cách điều tra.

## 1. Xác định điều đang bị vi phạm

Trước khi nói “app lỗi” hay “test lỗi”, viết kỳ vọng thành một câu có thể kiểm chứng:

> Tài khoản lab hợp lệ, từ mạng được chỉ định, mở được preview của báo cáo mẫu và thấy dữ liệu tương ứng với phiên làm việc hiện tại.

Kỳ vọng này chứa cả identity, đường truy cập và kết quả. Nếu test bỏ qua một trong các điều kiện đó, phép so sánh pass/fail có thể không còn cùng ý nghĩa.

Có thể tách kết quả điều tra thành ba câu:

```text
Quan sát: Test không đạt điều kiện nào, trong run nào?
Nguyên nhân: Bằng chứng chỉ tới thành phần hoặc cấu hình nào?
Tác động: Điều đó có vi phạm nhu cầu người dùng mà test đại diện không?
```

Ví dụ một corporate proxy chặn ứng dụng public: nếu mục tiêu là trải nghiệm nhân viên đi qua proxy đó, đây là vấn đề thật trong đường cung cấp dịch vụ. Nếu worker vô tình dùng một proxy khác với đường cần đo, đó lại là điều kiện thực thi sai. Không phân loại chỉ theo việc thành phần lỗi có nằm trong source code của app hay không.

### Phân biệt nguyên nhân với tính gián đoạn

| Cách mô tả | Ý nghĩa thực hành |
|---|---|
| Lỗi ứng dụng/dịch vụ | Luồng cần phục vụ không đạt contract do thành phần cung cấp chức năng hoặc dependency liên quan |
| Lỗi môi trường test | Nơi chạy hoặc điều kiện thử làm phép đo không diễn ra theo thiết kế |
| Lỗi định nghĩa test | Target, selector, dữ liệu kỳ vọng hoặc trình tự kiểm thử sai với contract |
| Test có kết quả không ổn định | Những runs được cho là tương đương có cả pass và fail; nguyên nhân còn phải xác định |

Tính gián đoạn có thể xuất hiện ở cả ba nhóm đầu. Một race condition của app, một runner thỉnh thoảng hết bộ nhớ và một fixture bị các runs tranh chấp đều có thể biểu hiện fail rồi pass.

Vì vậy, “retry pass” là một dữ kiện về diễn biến, chưa đủ để kết luận false positive. Chỉ dùng nhãn test không ổn định như kết luận nguyên nhân khi đã có bằng chứng về chính cơ chế kiểm thử hoặc điều kiện thử.

### Cho phép kết luận chưa xác định

Ghi thêm mức độ tin cậy: đã xác nhận, có bằng chứng định hướng hoặc chưa đủ dữ kiện. Một nhận định tốt nêu được vì sao tin vào nó và bằng chứng nào còn thiếu.

Ví dụ: “Failure tập trung ở một runner, có browser crash cùng thời gian và chưa thấy request tương ứng ở API. Ưu tiên điều tra runner; chưa kết luận người dùng ngoài mạng đó có bị ảnh hưởng.” Đây là kết luận có thể tiếp tục kiểm chứng và bàn giao.

## 2. Lập hồ sơ một failure trước khi thay đổi cấu hình

Chọn một result ID làm điểm bắt đầu. Ghi timestamp kèm timezone, test version, application release nếu biết, location, browser/device, run type, account/fixture và attempt gốc hay retry. Không dùng tên test đơn lẻ làm định danh bằng chứng, vì recording có thể đã được sửa sau run đó.

Với browser tests, Datadog cho xem bước thất bại, screenshots nếu được lưu, errors, resources và traces liên quan khi đã tích hợp. Đối chiếu một run pass có điều kiện tương đương để tìm điểm bắt đầu khác biệt. [Browser test results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/).

Hồ sơ gọn có thể ghi như sau:

```text
Test và result ID:
Test version / app release:
Thời gian bắt đầu, kết thúc / timezone:
Location / browser / device / run type:
Account và fixture của lần thử:
Bước đầu không đạt / expected / actual:
Request hoặc state liên quan:
Run pass dùng để đối chiếu:
Giả thuyết hiện tại và mức tin cậy:
Bằng chứng cần bổ sung:
Owner xử lý bước tiếp:
```

Mẫu trên là ghi chú vận hành, không phải schema API của Datadog. Chỉ lưu các giá trị đã loại bỏ thông tin nhạy cảm. Screenshot, response hay file HAR có thể chứa dữ liệu app dù password được cấp qua biến bảo vệ. [Synthetic Monitoring data security](https://docs.datadoghq.com/data_security/synthetics/).

### Ưu tiên bằng chứng của run lỗi

Chạy lại ngay có thể hữu ích sau khi đã lưu bằng chứng, nhưng một lần pass mới không giải thích được run lỗi cũ. Account, cache, server instance hoặc trạng thái báo cáo có thể đã đổi giữa hai lần.

Trước khi re-record, lưu link tới recording/version và trạng thái mong đợi. Sau đó chỉ đổi yếu tố có lý do. Nếu cùng lúc sửa locator, tăng timeout và reset dữ liệu, kết quả xanh không cho biết yếu tố nào đã xử lý nguyên nhân.

### Tóm tắt tự động là gợi ý điều tra

Datadog có thể cung cấp AI failure summary để gợi ý lỗi thực hay cấu hình kiểm thử. Tài liệu yêu cầu xem đây là điểm bắt đầu, rồi xác nhận bằng dữ liệu run; không coi phân loại tự động là root cause đã được chứng minh. [AI failure summaries](https://docs.datadoghq.com/synthetics/browser_tests/test_results/#ai-failure-summaries).

## 3. Đọc failure theo hành trình thực thi

```mermaid
flowchart LR
    A[Nhận lịch và khởi chạy] --> B[Resolve và kết nối target]
    B --> C[TLS, xác thực, HTTP]
    C --> D[Render và tương tác UI]
    D --> E[Kết quả nghiệp vụ]
    E --> F[Assertion và báo cáo kết quả]
```

Tìm đoạn sớm nhất có dữ kiện bất thường. Bước cuối cùng báo fail có thể chỉ là nơi phát hiện triệu chứng. Ví dụ API preview trả lỗi trước, nhưng test chỉ dừng khi assertion không thấy trạng thái `ready`.

| Đoạn thực thi | Dữ liệu cần xem | Điều dễ suy luận sai |
|---|---|---|
| Nhận lịch/khởi chạy | Có result mới, health worker, browser launch và queue | Không có run nghĩa target đã trả lỗi |
| Resolve/kết nối | Hostname, resolved destination nếu có, DNS/TCP và proxy | Laptop mở được nên runner cũng phải mở được |
| TLS/auth/HTTP | Certificate, identity, status, response và lớp sinh lỗi | Một status code luôn thuộc cùng fault domain |
| UI | URL/page hiện tại, DOM, layout, loading và resource liên quan | Element không thấy luôn là locator cũ |
| Nghiệp vụ | Mã báo cáo, trạng thái, nội dung và correlation của lần thử | Nút click được nghĩa báo cáo đã sẵn sàng |
| Đánh giá | Expected/actual, assertion bắt buộc hay tùy chọn | Monitor xanh nghĩa không từng có attempt fail |

Tách luồng worker–Datadog khỏi luồng test–ứng dụng. Chẳng hạn lỗi lấy cấu hình từ Datadog không giống API báo cáo trả 403; trước tiên đọc host và ngữ cảnh của error message.

Nếu dữ liệu bị thiếu do artifacts đã tắt hoặc bước không được thực thi, ghi rõ giới hạn. Không thấy request trong một màn hình kết quả không chứng minh request đó chưa từng xảy ra trong toàn hệ thống.

## 4. Khi bằng chứng nghiêng về ứng dụng hoặc dịch vụ

Dấu hiệu mạnh là request/state trong chính run lỗi vi phạm contract, có dữ liệu từ thành phần liên quan giải thích diễn biến, và nguyên nhân không chỉ là test gửi sai yêu cầu.

Ví dụ giả định:

```text
Preview request gửi đúng report ID của account lab.
API nhận request và trả lỗi khi đọc dữ liệu của báo cáo đó.
Trace tương ứng có span lỗi tại dependency truy vấn.
UI không nhận được preview và assertion trạng thái ready thất bại.
```

Chuỗi này liên kết input, xử lý và kết quả quan sát. Cần thêm kiểm tra phạm vi ảnh hưởng để biết đây là lỗi một fixture, một release hoặc nhiều người dùng, nhưng đã có cơ sở giao điều tra tới nhóm dịch vụ thay vì sửa selector.

### Nối Synthetic result với APM, logs và metrics

APM integration cần endpoint được instrument và distributed tracing phù hợp. Khi có liên kết từ run tới trace, dùng request đó để tìm span chậm/lỗi, sau đó đối chiếu logs và metrics của service/dependency trong cùng thời gian. [Synthetic APM](https://docs.datadoghq.com/synthetics/platform/apm/).

Với browser tests, xác nhận URLs cần thiết được phép nhận APM integration headers trong Synthetic Settings. Thiếu trace link có thể do integration, propagation hoặc phạm vi instrumentation; không dùng việc thiếu link làm bằng chứng backend không nhận request. [Browser APM integration settings](https://docs.datadoghq.com/synthetics/platform/settings/#apm-integration-for-browser-tests).

Khi mở logs, ưu tiên correlation của request hơn việc chỉ tìm một error gần timestamp. Nhiều lỗi không liên quan có thể xảy ra cùng phút; clock lệch hoặc timezone khác cũng làm việc ghép bằng thời gian kém chắc chắn.

Metrics giúp biết phạm vi và xu hướng: release mới có tăng lỗi, dependency có bão hòa, hoặc một nhóm hosts có khác phần còn lại không. Một spike trùng thời gian là đầu mối để kiểm tra, chưa tự là quan hệ nhân quả.

### Lỗi mạng hoặc edge vẫn có thể là sự cố thật

Một certificate public hết hạn làm người dùng không kết nối được là vấn đề của đường cung cấp dịch vụ, dù application code không đổi. Một proxy riêng của runner thêm CA không đúng lại có thể là lỗi môi trường phép đo.

Tương tự, API gateway trả 502 cần được gắn tới gateway/upstream cụ thể. Status 5xx không đủ để khẳng định dòng code nào lỗi; response headers, gateway logs và trace/request evidence giúp định vị.

### Phạm vi RUM bổ sung cho Synthetic

Nếu RUM có errors hoặc hành trình thất bại cùng release/route, đó là bằng chứng về trải nghiệm thật trong nhóm dữ liệu được thu. Nếu RUM không có lỗi, vẫn cần xem traffic, sampling và nhóm người dùng mà Synthetic đại diện.

Một Synthetic account có quyền hoặc dữ liệu đặc biệt có thể gặp lỗi trước người dùng phổ biến. Ngược lại, một browser configuration cố định có thể bỏ lỡ lỗi chỉ xảy ra trên thiết bị khác. Dùng hai góc nhìn để mở rộng hiểu biết, không loại bỏ một phía chỉ vì phía còn lại xanh.

## 5. Khi điều kiện thực thi làm sai phép đo

Nhóm này gồm runner, browser runtime, DNS/route/proxy, trust store, thời gian hệ thống và những điều kiện thử đã bị lệch khỏi thiết kế. Cần chỉ ra điều kiện nào sai, thay vì dán nhãn chung “environment issue”.

### Đọc lỗi theo lớp trước HTTP

| Dạng lỗi | Phân biệt cần thực hiện |
|---|---|
| `DNS` | URL sai, resolver của runner sai hay record dịch vụ có sự cố? |
| `CONNREFUSED` | Port/listener không tồn tại hay test trỏ nhầm đích? |
| `SSL` | Certificate dịch vụ không hợp lệ hay runner thiếu trust chain cần thiết? |
| `TIMEOUT` | Chờ ở DNS/kết nối/response hay giới hạn xử lý assertion? |
| `INCORRECT_ASSERTION` | Response sai contract hay expected value đã lỗi thời? |

Các error codes biểu diễn failure quan sát được; đối chiếu mô tả chính thức và dữ liệu của request trước khi kết luận fault domain. [API testing error reference](https://docs.datadoghq.com/synthetics/api_tests/errors/).

API timing gồm các giai đoạn như DNS, connect, TLS, first byte và download. Chậm ở DNS không nên được báo cáo thành thời gian app xử lý; field không xuất hiện cũng không tự bằng 0. [API timing interpretation](https://docs.datadoghq.com/synthetics/guide/api_test_timing_variations/).

### Kiểm tra từ nơi test chạy

Một target mở được trên laptop không chứng minh managed location hoặc private container có cùng đường mạng. Kiểm tra hostname, DNS, NAT/route và proxy của chính runtime cần điều tra.

Private location có cấu hình riêng cho proxy tới Datadog và proxy cho test requests. DNS của API tests và browser cũng có cách cấu hình cần phân biệt. Đối chiếu đúng phần bị lỗi, không thay mọi proxy/DNS setting theo thử–sai. [Private location configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/).

Ví dụ lỗi lấy công việc từ Datadog xảy ra trước khi request tới app. Nếu worker logs báo signature hết hạn/chưa hợp lệ, một khả năng cần kiểm tra là clock synchronization của host, theo hướng dẫn troubleshooting. [Private location troubleshooting](https://docs.datadoghq.com/synthetics/troubleshooting/).

Không giải quyết TLS failure bằng cách bỏ certificate validation đại trà. Trước hết xác định certificate ở target hay ở proxy/luồng worker–Datadog, rồi sửa chain/trust theo mục tiêu phép đo. Nếu cần internal CA, dùng cấu hình hỗ trợ của nền tảng. [Private location root certificates](https://docs.datadoghq.com/synthetics/platform/private_locations/#root-certificates).

### Kiểm tra tài nguyên và lịch nhận việc

Một private worker có thể còn process nhưng đã gần hết capacity. Theo dõi worker health, slots, tests chờ và độ trễ polling; đối chiếu CPU, memory, restarts/OOM của host/container. [Private location monitoring](https://docs.datadoghq.com/synthetics/platform/private_locations/monitoring/).

Các metrics như `synthetics.pl.worker.remaining_slots` và `synthetics.pl.time_to_poll` giúp tách chờ nhận lịch khỏi thời gian request chạy. [Private location metrics](https://docs.datadoghq.com/synthetics/platform/metrics/#private-locations).

Nếu nhiều targets không liên quan cùng không launch browser trên một worker, còn các nơi khác vẫn thực thi bình thường, ưu tiên giả thuyết runtime/capacity. Browser crash hoặc memory pressure là bằng chứng cần xem, nhưng vẫn phải xác nhận nguyên nhân trước khi đổi tài nguyên hoặc kết luận application performance đã giảm.

### Account và fixture cũng có vòng đời

Account lab có thể hết hạn, mất quyền hoặc bị lock; dữ liệu mẫu có thể bị cleanup xóa. Kiểm tra điều kiện ban đầu của run thay vì giả định chúng không thay đổi.

Một lỗi xác thực do account thử không hợp lệ thuộc việc quản lý điều kiện thử. Nhưng nếu account vẫn đúng mà release mới xử lý permission sai, đó có thể là lỗi app. Đối chiếu identity, quyền dự kiến và auth logs; đừng coi mọi 401 là chỉ cần đổi password.

## 6. Khi chính test thiếu ổn định

Các nguyên nhân thường gặp về thiết kế gồm locator không duy nhất, chờ sai trạng thái, dữ liệu dùng chung, expected value phụ thuộc thời gian/locale, hoặc test dựa vào session đã có sẵn lúc ghi.

### Locator phải chỉ đúng đối tượng nghiệp vụ

Datadog dùng nhiều điểm tham chiếu để định vị element; có thể cấu hình CSS/XPath riêng trong trường hợp cần thiết. Sau thay đổi UI, xem lại phần tử được chọn và assertion kết quả trước khi re-record toàn bộ. [Browser element locators](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/#locate-an-element).

Ví dụ app lab cung cấp vùng preview:

```html
<section data-testid="report-preview"
         data-report-id="LAB-DAILY"
         data-state="ready">
  <h2>Daily lab report</h2>
  <button data-testid="download-preview">Download preview</button>
</section>
```

Đây là contract minh họa do app lab định nghĩa; Datadog không tự thêm các attributes này. Một locator có phạm vi rõ có thể là:

```css
[data-testid="report-preview"][data-report-id="LAB-DAILY"]
```

Tránh chọn nút “Download” đầu tiên nếu trang có nhiều báo cáo. Một vị trí như `nth-child(3)` hoặc class sinh theo build có thể vẫn khớp sau thay đổi nhưng trỏ vào item khác. Cần assertion report ID/state để phát hiện việc chọn nhầm.

### Chờ trạng thái có ý nghĩa

Preview shell xuất hiện không đồng nghĩa dữ liệu đã sẵn sàng. Điều kiện phù hợp có thể là đúng report ID, state chuyển `ready` và vùng nội dung cần dùng đã có dữ liệu. Không đặt wait cố định dài ở mọi bước để thay cho việc hiểu app đang chờ gì.

Nếu report đôi khi cần thời gian dài do backend chậm thật, tăng timeout chỉ đổi lúc test chịu báo lỗi. Cần đối chiếu yêu cầu hiệu năng và bằng chứng resource/trace trước khi coi việc chờ lâu hơn là sửa xong.

### Cô lập trạng thái giữa các runs

Hai locations dùng chung account có thể cùng sửa report filters hoặc xóa fixture của nhau. Retry cũng có thể bắt đầu sau khi attempt trước đã tạo side effect nhưng chưa thấy kết quả.

Thiết kế dữ liệu thử cần có:

- Tài khoản/quyền phù hợp và thông tin được quản lý trong variables bảo vệ.
- Dữ liệu có định danh theo run khi cần, hoặc fixture chỉ đọc ổn định.
- Cleanup nhắm đúng tài nguyên của run và không làm hỏng run khác.
- Cách xử lý leftover data khi luồng kết thúc trước teardown.
- Expected values theo đúng locale/timezone và thời điểm của lần thử.

Với login, ghi đủ các bước hoặc cấu hình auth theo contract. Recorder có thể dùng trạng thái đăng nhập của browser cá nhân; dùng phiên ghi tách biệt phù hợp để tránh vô tình bỏ mất login mà scheduled worker cần thực hiện. [Authentication in browser tests](https://docs.datadoghq.com/synthetics/browser_tests/app-that-requires-login/).

Một test dùng dữ liệu động có thể cần expected value động, nhưng không được nới assertion đến mức chấp nhận mọi kết quả. Contract vẫn phải phân biệt đúng báo cáo, đúng trạng thái và đúng context người dùng.

## 7. So sánh có kiểm soát để tìm điều kiện gây khác biệt

Một phép so sánh hữu ích giữ các yếu tố quan trọng tương đương, rồi đổi một yếu tố có chủ đích. Không nên đặt một run desktop từ managed region cạnh một manual run mobile trong private network và gán toàn bộ khác biệt cho application release.

| Giữ ổn định | Đổi một yếu tố | Giúp kiểm tra giả thuyết |
|---|---|---|
| Test version, dữ liệu, browser/device | Location | Đường mạng hoặc context từng nơi |
| Test, location, account | Browser/device | Layout hoặc tương thích runtime |
| Release và ma trận | Fixture riêng so với fixture dùng chung | Xung đột dữ liệu giữa runs |
| Contract và dữ liệu | Locator đã thu hẹp đúng phạm vi | Test có chọn nhầm đối tượng không |
| Target và hành trình | Worker đã biết khỏe trong cùng context | Capacity/runtime của runner đang nghi ngờ |

Mỗi thay đổi phải có khả năng giải thích. Đổi sang URL trực tiếp của origin khi test đang đo CDN không chỉ là “chạy lại ở nơi khác”; đó là đổi đường cần đo và phải ghi riêng contract.

Khi so screenshots trong Datadog, công cụ so sánh yêu cầu những điều kiện tương ứng như version, start URL, device, browser và run type. Nếu không có cặp phù hợp, dùng các bằng chứng sẵn có và ghi rõ khác biệt, không giả định mọi run pass là đối chứng ngang nhau. [Compare browser screenshots](https://docs.datadoghq.com/synthetics/browser_tests/test_results/#compare-screenshots).

### Dùng retry để quan sát, không để kết luận hộ

Final retry result có vai trò trong đánh giá monitor toàn test. Vì vậy, khi điều tra độ ổn định cần xem cả chuỗi attempts, không chỉ kết quả cuối đã pass. [Synthetic retries and monitor status](https://docs.datadoghq.com/synthetics/guide/synthetic-test-retries-monitor-status/).

Ví dụ dữ liệu giả định gồm 100 chu kỳ trong cùng phạm vi:

```text
12 chu kỳ có attempt đầu fail.
Trong 12 chu kỳ đó, retry giúp 10 chu kỳ có kết quả cuối pass.
2 chu kỳ còn kết quả cuối fail.
```

Có thể báo hai chỉ số khác nhau:

```text
Tỷ lệ chu kỳ có failure ban đầu = 12 / 100 = 12%
Tỷ lệ chu kỳ còn failure cuối   =  2 / 100 =  2%
```

Không được gọi 10 chu kỳ hồi phục là 10 false positives khi chưa điều tra. Chúng có thể do lỗi mạng ngắn, fixture timing, cache hoặc app race condition. Cũng không đổi mẫu số sang tổng attempts rồi vẫn gọi đó là tỷ lệ chu kỳ lỗi.

Nếu 12 failures tập trung ở cùng một account, một browser hoặc một worker, đó là pattern để kiểm tra. Nếu tập dữ liệu quá nhỏ hoặc trộn nhiều test versions, ghi giới hạn trước khi khẳng định test đã ổn định.

## 8. Các hồ sơ minh họa và cách kết luận

Các tình huống dưới đây là dữ liệu giả định. Chúng minh họa cách đi từ chứng cứ tới nhận định, không phải results đã chạy trong một tài khoản Datadog.

### Hồ sơ A: preview không sẵn sàng do dịch vụ

Run báo assertion `ready` fail. Resource tương ứng gửi đúng report ID nhưng trả 503. Trace có request ID khớp, span đọc dữ liệu bị timeout; lỗi xuất hiện trên hai locations và bắt đầu cùng application release mới.

Kết luận có cơ sở: luồng preview đang không đạt contract, ưu tiên xử lý service/dependency và xác định phạm vi release. Việc assertion fail ở UI không làm đây trở thành lỗi selector. Sau sửa app vẫn cần kiểm tra lại cùng contract và theo dõi phạm vi khác.

### Hồ sơ B: browser không khởi chạy ở private worker

Nhiều tests tới các targets khác nhau cùng thất bại trước bước navigation. Chúng dùng một private worker đang restart; host/container có OOM cùng thời gian. Worker khác trong context tương đương vẫn chạy được baseline.

Kết luận có cơ sở: điều kiện thực thi của worker không đáp ứng, cần xử lý tài nguyên/runtime và capacity. Chưa có phép đo đầy đủ về app trong các runs không khởi chạy, nên không thể dùng chúng để khẳng định app khỏe hoặc lỗi.

### Hồ sơ C: locator chọn nút của báo cáo khác

API trả đúng danh sách và trang có cả `LAB-DAILY` lẫn `LAB-MONTHLY`. Locator click nút download đầu tiên thay vì nút thuộc item cần thử. Request sau click lấy báo cáo tháng; assertion kỳ vọng báo cáo ngày thất bại.

Kết luận: định nghĩa tương tác chưa đúng contract. Thu hẹp locator theo report identity và giữ assertion kết quả. Chỉ làm assertion chấp nhận cả hai báo cáo sẽ bỏ mất khả năng phát hiện chọn nhầm.

### Hồ sơ D: retry pass nhưng app có lỗi gián đoạn

Contract quy định trạng thái `ready` nghĩa file đã tải được. Ở run lỗi, UI hiển thị `ready`, người dùng bấm download nhưng API trả 404; logs cùng correlation cho thấy file chỉ xuất hiện muộn hơn. Retry sau đó pass vì file đã tồn tại.

Kết luận: có bằng chứng về race/độ trễ đồng bộ trong ứng dụng hoặc dependency. Thêm wait sau `ready` có thể làm test ít fail hơn nhưng không sửa lời hứa `ready` đối với người dùng. Cần giải quyết contract/hành vi app và kiểm chứng lại.

### Hồ sơ E: account lab đã hết quyền

Chỉ luồng dùng account báo cáo lab trả 401. Auth logs ghi account đó đã hết hạn theo chính sách; account khác có quyền hợp lệ đạt cùng contract. Không có thay đổi liên quan trong app release.

Kết luận: quản lý identity của phép thử cần được sửa và có owner cho vòng đời credentials. Bằng chứng chỉ áp dụng account đã kiểm tra; không suy ra mọi lỗi authentication của dịch vụ đều không quan trọng.

### Hồ sơ F: một location DNS fail, nơi khác pass

Chưa có resolver logs hoặc bằng chứng resolved target; laptop mở được trang nhưng dùng VPN. Private test pass còn managed test báo DNS.

Kết luận: chưa đủ để gọi test không ổn định hoặc app lỗi. Cần xác định hostname/record, resolver và path từng nơi, rồi đối chiếu nhóm người dùng cần đại diện. Giữ giả thuyết sự cố public DNS nếu nó còn phù hợp với bằng chứng.

## 9. Chọn cách xử lý mà vẫn giữ được phép đo

| Nguyên nhân đã xác định | Cách xử lý phù hợp | Bằng chứng sau thay đổi |
|---|---|---|
| Regression ứng dụng | Sửa/rollback theo quy trình dịch vụ | Contract cũ đạt lại, request/trace không còn failure liên quan |
| Worker hoặc network context sai | Sửa runtime, capacity, DNS/proxy/trust đúng thiết kế | Worker khỏe và baseline chạy qua đúng đường |
| Identity/fixture không hợp lệ | Khôi phục điều kiện thử và quản lý vòng đời | Test bắt đầu từ dữ liệu/account đúng, không xung đột |
| Selector/assertion sai | Sửa mục tiêu hoặc expected theo contract được xác nhận | Đúng trạng thái pass, trạng thái sai vẫn bị phát hiện |
| App lỗi gián đoạn | Điều tra điều kiện race/timeout/dependency | Kiểm chứng ở điều kiện từng gây lỗi, không chỉ một retry xanh |
| Chưa rõ | Giữ bằng chứng, đặt owner và thí nghiệm nhỏ tiếp theo | Giảm giả thuyết bằng dữ kiện mới |

### Biện pháp tạm thời phải được ghi là tạm thời

Nếu test gây nhiễu lớn và cần tạm đổi paging hoặc cách chạy, ghi owner, thời hạn xem lại, phần độ bao phủ bị mất và tín hiệu thay thế. Việc ít thông báo hơn không phải bằng chứng nguyên nhân đã hết.

Không để biện pháp tạm thành sửa lỗi giả:

- Tăng retry đến mức mọi lỗi ngắn bị ẩn mà không xem attempts đầu.
- Tăng timeout vô hạn dù latency thực vượt nhu cầu người dùng.
- Cho bước xác thực hoặc assertion nghiệp vụ quan trọng thành tùy chọn.
- Bỏ certificate validation hoặc mở rộng allowlist để tránh hiểu đường kết nối.
- Cho assertion chấp nhận mọi response hoặc mọi báo cáo.

Một thay đổi recording hợp lệ vẫn cần giữ ý nghĩa nghiệp vụ. Nếu contract đã đổi thực sự, lưu lý do và liên kết thay đổi; không dùng nhãn “test maintenance” để bỏ qua một regression chưa được xác minh.

### Tiêu chí đóng điều tra

Chỉ một run pass là bằng chứng hẹp. Kết luận đóng cần tương xứng với nguyên nhân: đúng test version, điều kiện từng lỗi, số mẫu/phạm vi phù hợp, runner không còn bất thường và assertion vẫn phát hiện được kết quả sai trong lab.

Đừng đặt một số runs cố định làm chứng minh tuyệt đối cho mọi lỗi. Với gián đoạn hiếm, cần quan sát theo điều kiện và khoảng thời gian đủ ý nghĩa, nêu rõ giới hạn còn lại.

## 10. Thực hành phân loại bằng chứng trong môi trường lab

Dùng ứng dụng mẫu của tổ chức với dữ liệu báo cáo giả, hoặc dùng các hồ sơ minh họa ở trên để thực hành đọc dữ kiện. Không cần tác động production hay tạo dữ liệu khách hàng thật.

### Bước 1: thiết lập baseline có thể giải thích

Xác định report ID, tài khoản, đường truy cập, các bước mở preview và assertion thành công. Giữ một tổ hợp location/browser/device ban đầu và ghi test/app version.

Lưu một run pass cùng screenshot/resource/state cần thiết. Bằng chứng baseline phải cho biết đúng báo cáo đang được mở, không chỉ có chữ `ready` ở bất kỳ đâu trên trang.

### Bước 2: kiểm chứng lỗi định nghĩa test

Trên bản test lab riêng, thay một expected value thành giá trị cố ý sai. Chạy và ghi expected/actual, chứng minh ứng dụng vẫn trả dữ liệu theo contract nhưng assertion đã khác contract. Khôi phục expected value sau thử nghiệm.

Thử này xác nhận đường phát hiện assertion mismatch; nó không mô phỏng mọi kiểu lỗi app. Không để expected sai tồn tại trong monitoring sau lab.

### Bước 3: đọc bằng chứng lỗi ứng dụng

Nếu lab có fault mode cô lập cho preview API, dùng theo quy trình lab để tạo response lỗi hoặc trạng thái không hợp lệ. Thu resource/trace tương ứng và chỉ ra vì sao failure thuộc dịch vụ trong phạm vi đang đo.

Nếu không có khả năng mô phỏng an toàn và được bố trí sẵn, dùng hồ sơ A hoặc D như dữ liệu giả định, ghi đây là phân tích tình huống. Không ghi đã kiểm chứng trên hệ thống thật.

### Bước 4: kiểm tra nơi chạy mà không gây tải bất thường

Xem health, polling, slots và runtime của private location nếu có. Đối chiếu một baseline đã biết khỏe trong cùng thời gian. Không cố gây OOM hoặc dừng runner dùng chung chỉ để tạo ví dụ.

Nếu có lỗi thực tế, phân biệt lúc test chờ nhận lịch, lúc browser launch và lúc request tới target. Ghi thiếu dữ liệu ở đâu và bằng chứng bổ sung nào cần lấy.

### Bước 5: thực hiện một phép so sánh nhỏ

Chọn một giả thuyết, chỉ thay một yếu tố thích hợp: locator đã thu hẹp, fixture riêng, hoặc một location có context đã hiểu. So sánh lại cùng contract và lưu test version mới.

Giải thích vì sao thay đổi hỗ trợ hay bác bỏ giả thuyết. Nếu vẫn có nhiều khác biệt đồng thời, giữ mức tin cậy thấp hơn thay vì ép ra kết luận.

### Bước 6: bàn giao và khôi phục trạng thái

Khôi phục expected values, dữ liệu và policy của lab sau thử nghiệm. Ghi kết quả bằng ngôn ngữ quan sát được:

```text
Failure đã điều tra:
Contract bị vi phạm:
Bằng chứng gắn với run/request:
Fault domain và mức tin cậy:
Tính lặp lại, điều kiện kích hoạt:
Giả thuyết đã loại trừ và phần chưa rõ:
Thay đổi đã thực hiện / owner:
Kết quả kiểm chứng lại:
Độ bao phủ hoặc hạn chế còn lại:
Việc tiếp theo và hạn xem lại:
```

Bài thực hành đạt mục tiêu khi người học có thể giải thích một failure bằng chuỗi bằng chứng, phân biệt tính gián đoạn với nguyên nhân và chọn hành động sửa đúng lớp. Từ đó, Synthetic Monitoring trở thành tín hiệu có thể tin để điều tra cùng metrics, logs, traces và RUM, thay vì một tập tests chỉ được chạy lại cho tới khi xanh.