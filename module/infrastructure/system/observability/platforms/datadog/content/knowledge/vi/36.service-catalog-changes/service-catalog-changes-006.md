# Scorecards và theo dõi tiêu chuẩn vận hành

Một Catalog có đủ tên service chưa cho biết những service đó có đáp ứng tiêu chuẩn vận hành của tổ chức hay không. Đội platform cần biết service nào thiếu đầu mối, khả năng quan sát hoặc hướng dẫn điều tra, ai chịu trách nhiệm xử lý và tiến độ có thực sự cải thiện qua thời gian.

Bài học thuộc chương **Catalog và thay đổi**, hướng dẫn dùng Datadog Scorecards để diễn đạt tiêu chuẩn, theo dõi kết quả và đưa khoảng hở vào công việc cải thiện. Các entity, rule, số liệu và hồ sơ dưới đây là tự dựng cho lab. Bài viết không tự tạo rule, chạy workflow/DDSQL/API, gửi outcome, sửa Catalog hoặc gửi báo cáo cho người khác.

## 1. Scorecard biến tiêu chuẩn thành các phép kiểm tra

Datadog Scorecards đánh giá entity trong Catalog theo rule. Có các bộ mặc định về Production Readiness, Observability Best Practices và Ownership & Documentation; default evaluation chạy mỗi 24 giờ. Xem [Scorecards](https://docs.datadoghq.com/internal_developer_portal/scorecards/).

Một cách hình dung luồng làm việc:

```mermaid
flowchart LR
    E[Entity trong Catalog] --> S[Chọn phạm vi áp dụng]
    S --> R[Rule và bằng chứng]
    R --> O[Outcome theo entity]
    O --> A[Owner nhận việc cải thiện]
    A --> V[Đánh giá lại và theo dõi]
```

Ví dụ mục tiêu của nhóm lab: mọi service đang vận hành phải có đội chịu trách nhiệm, tài liệu điều tra phù hợp và khả năng tìm được tín hiệu cần thiết. Các mục tiêu đó cần được tách thành rule có thể giải thích, không chỉ một nhãn “production ready”.

| Thành phần | Vai trò trong bài đánh giá |
|---|---|
| Entity | Đối tượng cụ thể cần đáp ứng tiêu chuẩn |
| Rule | Một tiêu chí cùng phạm vi và cách kiểm tra |
| Scorecard | Nhóm rule phục vụ một mục đích quản trị |
| Outcome | Kết quả của một rule cho một entity |
| Owner rule | Đội duy trì định nghĩa và cách đánh giá tiêu chuẩn |
| Owner entity | Đội xử lý khoảng hở của đối tượng thuộc trách nhiệm |

Hai owner cuối có thể khác nhau: platform duy trì chuẩn instrumentation, còn checkout sửa cấu hình service của mình. Khi một rule fail do logic đánh giá sai, không nên giao mọi đội ứng dụng sửa tài nguyên để khớp một bộ kiểm tra đang lỗi.

## 2. Phân biệt tiêu chuẩn được áp dụng với kết quả reliability

Scorecard có thể giúp theo dõi một thực hành đã được áp dụng, nhưng mức đạt thực hành và kết quả người dùng là hai loại bằng chứng.

| Rule giả định của lab | Bằng chứng rule có thể hỗ trợ | Điều chưa tự chứng minh |
|---|---|---|
| Có owner Team | Đã khai báo đội chịu trách nhiệm theo tiêu chí | Đội sẽ tiếp nhận đúng mọi incident |
| Có liên kết runbook | Có điểm vào tài liệu | Nội dung luôn đúng, đủ quyền mở và xử lý được mọi lỗi |
| Có SLO liên quan | Đã có mục tiêu đo lường | SLI đại diện đầy đủ hoặc SLO đang đạt |
| Có monitor liên quan | Có cấu hình phát hiện được ghi nhận | Không có false negative hoặc notification luôn tới đích |
| Có dữ liệu version | Có khả năng phân vùng theo version ở nguồn đã kiểm tra | Version mới chắc chắn không có regression |

Scorecard không thay SLO, monitor hoặc điều tra incident. Một service pass các rule vẫn có thể gặp lỗi thật; một service fail metadata không tự đồng nghĩa đang làm hỏng request.

Dùng hai lớp cùng nhau: tiêu chuẩn giúp giảm các khoảng hở đã biết; metrics, logs, traces, incident và SLO giúp kiểm tra tác dụng vận hành. Nếu điểm cao nhưng người trực vẫn không tìm được đường điều tra, cần xem chất lượng rule và quá trình sử dụng, thay vì chỉ bổ sung thêm rule để tăng số lượng kiểm tra.

Không gọi một scorecard nội bộ là chứng nhận tuân thủ bên ngoài nếu chưa có yêu cầu, phạm vi và quá trình đánh giá tương ứng. Trong bài này, “đạt tiêu chuẩn” chỉ có nghĩa đáp ứng định nghĩa rule và bằng chứng đã nêu.

## 3. Bắt đầu từ rule mặc định rồi chọn phần phù hợp

Có thể xem các rule sẵn có trong từng bộ, đọc điều kiện và chọn bật phần phù hợp với môi trường. Các rule mặc định ban đầu áp cho `kind:service`; dữ liệu cần thiết khác nhau theo rule. Xem [Scorecard Configuration](https://docs.datadoghq.com/internal_developer_portal/scorecards/scorecard_configuration/).

Đừng bật mọi rule rồi coi mọi entity fail là vấn đề cùng mức quan trọng. Ví dụ một thư viện không có traffic độc lập không nhất thiết cần cùng tiêu chí telemetry với HTTP service; một job ít chạy có thể cần cách đo thời gian khác một API liên tục nhận request.

Quy trình chọn của lab:

1. Đọc tiêu chí thực, không chỉ tên rule.
2. Xác định loại entity và giai đoạn vòng đời mà tiêu chí có ý nghĩa.
3. Kiểm tra nguồn bằng chứng và giới hạn quan sát.
4. Chọn mức quan trọng cùng người chịu trách nhiệm duy trì.
5. Thử trên tập nhỏ có các trường hợp đã biết trước.
6. Xem kết quả sai nghĩa trước khi mở rộng phạm vi.

Một rule phát hiện có tài liệu là điểm khởi đầu tốt để tìm service chưa có hướng dẫn. Nếu mục tiêu tiếp theo là runbook được thực hành, cần một tiêu chí bổ sung với bằng chứng về việc thực hành; không tự diễn giải rule hiện có đã kiểm tra việc đó.

Rule mặc định giúp bắt đầu nhanh, còn tiêu chuẩn tổ chức cần phản ánh cách hệ thống thật vận hành. Việc tùy chỉnh cần giữ lý do và khả năng giải thích, thay vì chỉ bỏ các rule khó đạt để bảng trở nên xanh.

## 4. Viết contract cho từng tiêu chuẩn

Trước khi tạo custom rule, viết một contract ngắn. Nó giúp người tạo bộ kiểm tra và đội bị đánh giá hiểu cùng một điều.

```text
Tên: Runbook điều tra checkout có người duy trì.
Mục đích: người được phân công tìm được hướng dẫn điều tra phù hợp.
Entity áp dụng: service lab thuộc giai đoạn vận hành đã thống nhất.
Bằng chứng: nguồn metadata và hồ sơ tài liệu được chỉ định.
Pass: đáp ứng toàn bộ tiêu chí rõ ràng của rule.
Fail: thuộc phạm vi nhưng có bằng chứng không đáp ứng tiêu chí.
Không áp dụng: điều kiện loại trừ có lý do được ghi rõ.
Không đủ bằng chứng/lỗi thu thập: cách ghi nhận riêng và người xử lý.
Owner rule: đội duy trì tiêu chuẩn.
Owner entity: đội xử lý thiếu sót của service.
Chu kỳ đánh giá và yêu cầu freshness: theo nhu cầu của lab.
Hướng dẫn khắc phục: nơi bắt đầu và cách kiểm tra lại.
```

Đây là hồ sơ thiết kế, không phải payload API hay danh sách field native của Datadog. Không tự thêm các field đó vào entity schema hoặc rule API khi chưa có hỗ trợ tương ứng.

Một rule nên trả lời câu hỏi đủ nhỏ để fail có hành động rõ. Rule “service phải tốt” không chỉ ra dữ liệu nào hay sửa gì. Rule “owner phải là Team tồn tại theo nguồn đã chọn” có thể kiểm tra được, nhưng cần nêu cách xử lý Team rename, entry kế thừa hoặc nguồn đang đồng bộ.

Cũng tránh gộp quá nhiều điều kiện khác nhau vào một rule. Nếu rule vừa kiểm tra owner, log correlation, SLO và backup, một fail đơn lẻ khó giúp người nhận biết phần cần làm. Có thể nhóm các rule trong một scorecard để giữ bức tranh chung.

## 5. Chọn phạm vi trước khi diễn giải outcome

Phạm vi áp dụng phải được xác định bằng metadata và mục tiêu thực. Với custom rule dùng Workflow/API, giao diện hiện yêu cầu ít nhất một entity kind trong scope; với DDSQL, scope nằm trong `WHERE`. Xem [Custom rules — Create custom rules](https://docs.datadoghq.com/internal_developer_portal/scorecards/custom_rules/#create-custom-rules).

Ví dụ câu mô tả phạm vi lab:

```text
Áp dụng cho service đã được xác nhận đang vận hành trong lab.
Không áp dụng cho thư viện thuần hoặc entry đã kết thúc vòng đời
nếu chúng nằm ngoài định nghĩa tiêu chuẩn này.
```

Khi triển khai, chuyển câu đó thành điều kiện được giao diện/query hỗ trợ và đối chiếu entity thực. Không coi mọi tag `env` hay `lifecycle` đều đã đầy đủ chỉ vì có field để filter.

Một nguy cơ quan trọng là entity thiếu metadata bị rơi khỏi scope. Nếu rule chỉ chọn entity đã có owner để kiểm tra ownership, các entry chưa có owner có thể không được thấy. Khi đó score không chứng minh toàn danh mục đã có chủ sở hữu.

Cần theo dõi tập kỳ vọng, tập được scope chọn và phần chênh lệch. Với service mới hoặc dữ liệu kế thừa, ghi rõ tiêu chí onboarding thay vì tự miễn đánh giá vô thời hạn.

Scope cũng là cấu hình có thể thay kết quả mà không sửa một service nào. Khi sửa scope, giữ số entity trước/sau và lý do. Không dùng việc loại nhiều entity đang fail ra khỏi phạm vi như bằng chứng adoption đã tăng.

## 6. Phân biệt pass, fail, skip và thiếu dữ liệu

API outcome hiện dùng ba giá trị `pass`, `fail`, `skip`. Một số màn hình cũng hiển thị `no data` khi chưa có kết quả tương ứng; không tự gửi chuỗi `unknown` hoặc `no data` như một state API ngoài schema. Đối chiếu [Update Scorecard outcomes](https://docs.datadoghq.com/api/latest/scorecards/update-scorecard-outcomes/) và [Using Scorecards](https://docs.datadoghq.com/internal_developer_portal/scorecards/using_scorecards/).

Quy ước vận hành của lab có thể là:

| Trường hợp | Cách xử lý có ý nghĩa |
|---|---|
| Trong scope, bằng chứng đầy đủ, đáp ứng tiêu chí | Pass theo tiêu chí đã chốt |
| Trong scope, nguồn đọc được cho thấy thiếu yêu cầu bắt buộc | Fail cùng lý do cụ thể |
| Có lý do không áp dụng đã được quy định | Skip và ghi lý do/phạm vi |
| Nguồn bị lỗi hoặc quyền đọc không đủ | Ghi lỗi đánh giá, không giả thành bằng chứng đáp ứng |
| Chưa có outcome phù hợp | Theo dõi chưa được đánh giá và tìm nguyên nhân |

Phân biệt “đã đọc metadata và chắc chắn không có runbook” với “không đọc được metadata do integration lỗi”. Nếu rule bắt buộc runbook, trường hợp đầu có thể fail; trường hợp sau là thiếu bằng chứng về đối tượng, cần xử lý bộ kiểm tra/nguồn dữ liệu.

`Skip` không phải cách gọi khác của pass. Nó cũng không nên được dùng tự động cho mọi lỗi thu thập, vì có thể làm phần khó kiểm tra biến mất khỏi mẫu số và tăng điểm giả.

Nếu tổ chức có ngoại lệ đã chấp thuận cho một yêu cầu vẫn áp dụng, ghi rõ đó là ngoại lệ, người chịu trách nhiệm và mốc xem lại. Đừng dùng một trạng thái đẹp hơn để giấu thực tế chưa đáp ứng tiêu chuẩn.

## 7. Đọc điểm tổng với đúng mẫu số

Datadog nêu điểm tổng scorecard phản ánh kết quả qua các rule, không phải phần trăm entity pass toàn bộ rule. Các phần skip/disabled không tham gia tính điểm theo cơ chế đó. Xem [How scores are calculated](https://docs.datadoghq.com/internal_developer_portal/scorecards/scorecard_configuration/#how-scores-are-calculated).

Ví dụ tính tay với ba entity, ba rule cùng áp dụng, đều có kết quả hợp lệ và không có skip:

| Entity | Owner hợp lệ | Có tài liệu theo rule | Có bằng chứng quan sát theo rule | Số pass |
|---|---|---|---|---:|
| checkout-lab | Pass | Pass | Pass | 3/3 |
| inventory-lab | Pass | Fail | Pass | 2/3 |
| billing-lab | Fail | Pass | Fail | 1/3 |

Có 6 kết quả pass trong 9 cặp được đánh giá, tức 66,67% theo phép tính của bảng. Nhưng chỉ 1/3 entity pass cả ba rule, tức 33,33%. Hai tỷ lệ trả lời hai câu hỏi khác nhau.

Vì bảng có cùng số rule áp dụng cho mỗi entity, trung bình ba tỷ lệ riêng cũng bằng 66,67%. Không suy từ ví dụ này rằng mọi báo cáo và mọi cách group có mẫu số khác nhau đều tổng hợp như nhau. Khi scope/skip thay đổi giữa entity, cần đọc định nghĩa view và số đếm thực.

Giả sử đổi fail tài liệu của inventory thành skip vì một lý do được ghi nhận. Tập tính minh họa còn 8 cặp, vẫn 6 pass, tỷ lệ thành 75%. Chưa có service nào được bổ sung tài liệu trong phép đổi đó.

Điểm tăng có thể do sửa thiếu sót, đổi scope, skip, disable rule hoặc thêm/bớt entity. Báo cáo cần giải thích yếu tố nào thay đổi. Theo dõi cả số entity kỳ vọng, số outcome, skip, chưa có dữ liệu và rule được bật, thay vì chỉ một đường phần trăm.

## 8. Dùng levels để thể hiện thứ tự cải thiện

Scorecards hỗ trợ ba levels nhằm phân nhóm từ kỳ vọng cơ bản đến thực hành nâng cao. Xem [Getting Started with Internal Developer Portal — Scorecards](https://docs.datadoghq.com/getting_started/internal_developer_portal/#step-2-evaluate-entity-quality-with-scorecards).

Một thiết kế lab có thể là:

| Level | Các mục tiêu giả định | Câu hỏi quản trị |
|---|---|---|
| 1 | Có owner, có đường tiếp nhận và bằng chứng quan sát tối thiểu | Khi có sự cố, đội biết ai xử lý và xem gì? |
| 2 | Có runbook được duy trì, SLO phù hợp và context version | Có thể điều tra và đánh giá thay đổi nhất quán hơn không? |
| 3 | Các kiểm tra nâng cao theo nhu cầu hệ thống | Những thực hành trưởng thành nào đáng đầu tư tiếp? |

Đây là phân loại tự dựng, không phải danh sách rule mặc định hay mapping bắt buộc của sản phẩm. Chọn levels dựa vào mục tiêu và khả năng thực hiện, không đặt tất cả rule ở mức cơ bản chỉ để ép adoption.

Theo cơ chế levels, entity cần đáp ứng các rule tương ứng để tiến mức; không dùng điểm trung bình cao để suy một yêu cầu cơ bản còn fail đã được bù bởi nhiều mục dễ khác. Tham khảo [Group rules into levels](https://docs.datadoghq.com/internal_developer_portal/scorecards/scorecard_configuration/#group-rules-into-levels).

Phân biệt level của tiến độ tiêu chuẩn với tier của service, severity incident và SLO target. Một entity Level 3 không tự có nghĩa nó đang phục vụ request tốt hơn mọi entity Level 1, và không cho phép bỏ qua tác động đang xảy ra.

Khi đổi level/rule, ghi mốc hiệu lực. Một entity tụt mức vì tiêu chuẩn mới được thêm khác với regression của cấu hình service; cả hai cần được giải thích đúng trong báo cáo.

## 9. Custom rule cần một phương thức tạo kết quả

Tạo rule và đánh giá rule là hai việc. Một bản định nghĩa có tên, mô tả, owner và scope chưa tự là chương trình biết kiểm tra mọi nguồn dữ liệu.

Có thể bắt đầu bằng đánh giá thủ công có bằng chứng, dùng query cho dữ liệu trong Datadog hoặc dùng bộ thu thập/Workflow/API phù hợp. Đừng tự động hóa một tiêu chí chưa rõ để chỉ tạo thêm outcome nhanh hơn.

Với phương thức DDSQL hiện hành, query cần trả về `entity_kind`, `entity_key`, `state`; scope ở `WHERE`. Sau test thành công, Datadog đánh giá mỗi 4 giờ. Evaluation cho biết lần chạy thành công, còn Last Updated là lúc outcome đổi. Xem [Custom rules — DDSQL](https://docs.datadoghq.com/internal_developer_portal/scorecards/custom_rules/#evaluate-custom-rules-using-ddsql).

Bài học không đưa một query đoán tên bảng/cột. Khi thực hành, dùng nguồn và template được editor hỗ trợ, xác minh entity key cùng các ca đã biết trước. Một query trả về ít hàng có thể bỏ mất entity cần fail nếu dùng join/filter không đúng.

Ví dụ lỗi logic: muốn kiểm tra mọi service có runbook, nhưng query bắt đầu từ bảng chỉ chứa tài liệu. Service không có tài liệu sẽ không có hàng kết quả. Cần thiết kế theo tập entity kỳ vọng rồi kiểm tra bằng chứng tương ứng, thay vì để trường hợp thiếu biến mất.

Với đánh giá thủ công, lưu lý do và nguồn kiểm chứng. Nó phù hợp cho một tiêu chí cần đánh giá nội dung, nhưng không tự làm kết quả tiếp tục mới sau khi tài liệu hoặc service thay đổi.

## 10. Ví dụ gửi outcome qua API hiện hành

Scorecards API hiện có endpoint cập nhật nhiều outcome theo request được tiếp nhận bất đồng bộ:

```text
POST /api/v2/scorecard/outcomes
```

Payload minh họa dưới đây dùng ID giả và entity lab; nó chưa được gửi:

```json
{
  "data": {
    "type": "batched-outcome",
    "attributes": {
      "results": [
        {
          "rule_id": "RULE_ID_LAB",
          "entity_reference": "service:checkout-lab",
          "state": "fail",
          "remarks": "Lab: nguồn metadata đọc được nhưng chưa có bằng chứng runbook theo tiêu chí."
        }
      ]
    }
  }
}
```

Đối chiếu schema, site và phạm vi quyền tại [Update Scorecard outcomes](https://docs.datadoghq.com/api/latest/scorecards/update-scorecard-outcomes/). Phản hồi `202 Accepted` cho biết request được tiếp nhận; cần đọc lại kết quả để chứng minh outcome mong muốn đã được áp dụng.

Không chép endpoint `/outcomes/batch` từ ví dụ cũ vào triển khai mới mà chưa kiểm tra reference hiện hành; route cũ được liệt kê deprecated trong [Scorecards API](https://docs.datadoghq.com/api/latest/scorecards/).

Rule ID phải trỏ đúng tiêu chí, entity reference phải trỏ đúng entity/namespace theo môi trường. Chuỗi nhìn hợp cú pháp chưa chứng minh nó liên quan tới service đang cần đánh giá.

Readback có thể qua giao diện hoặc API phù hợp; [List all rule outcomes](https://docs.datadoghq.com/api/latest/scorecards/list-all-rule-outcomes/) mô tả lọc và phân trang. Khi đọc nhiều entity, không dùng một trang trả về làm bằng chứng toàn danh mục đã được đánh giá.

Không đặt token trong remarks hoặc hồ sơ chung. Kết quả cần có lý do đủ giúp xử lý, không phải toàn bộ dữ liệu nguồn hay credential của bộ thu thập.

## 11. Thiết kế evaluator có thể phát hiện lỗi của chính nó

Một bộ đánh giá theo lịch cần tách việc đọc bằng chứng, ra quyết định và xuất outcome. Luồng minh họa cho rule runbook:

```text
Lấy tập entity kỳ vọng trong phạm vi đã định.
Với từng entity:
  Nếu xác định chắc không áp dụng: ghi skip cùng lý do theo policy.
  Nếu không đọc được nguồn cần thiết: ghi lỗi đánh giá để xử lý riêng.
  Nếu đã đọc được và thiếu yêu cầu bắt buộc: ghi fail với bằng chứng.
  Nếu đáp ứng đầy đủ tiêu chí: ghi pass với bằng chứng.
Đối chiếu số entity đã xử lý và tập chưa có kết quả.
Gửi outcome hợp lệ rồi đọc lại kết quả.
Ghi lần chạy và những phần thiếu/chậm.
```

Đây là thuật toán mô tả, không phải action/script đã chạy hoặc một API state bổ sung cho trường hợp lỗi. Khi bộ thu thập lỗi, cách cảnh báo và lưu dấu phải được thiết kế riêng; không tự biến mọi lỗi thành `skip` hay giữ pass cũ rồi coi là đã xác minh mới.

Nếu triển khai bằng Workflow Automation, xác minh các action thực sự cần, quyền đọc, lịch chạy và bước xuất outcome. Một workflow test thành công trên một entity chưa chứng minh nó xử lý đủ phân trang, entity mới hoặc dữ liệu nguồn bị lỗi.

Giao diện workflow có trạng thái publish và lịch sử thực thi; thao tác Save không đồng nghĩa mọi trigger tự hoạt động theo kỳ vọng. Đối chiếu vòng đời triển khai tại [Build workflows](https://docs.datadoghq.com/actions/workflows/build/). Chỉ chạy/publish trong phạm vi thực hành được giao, vì workflow thực có thể ghi outcome hoặc thực hiện action khác.

Nếu đổi evaluator, xác định một nguồn chịu trách nhiệm cho mỗi cặp rule/entity. Hai job cùng ghi bằng logic khác nhau có thể tạo kết quả thay đổi qua lại mà không có service nào vừa được sửa.

## 12. Quản lý freshness và bằng chứng

Ngày outcome đổi và ngày bằng chứng được kiểm tra gần nhất có thể khác. Một rule pass nhiều lần liên tiếp không nhất thiết thay outcome mỗi lần; ngược lại, chỉnh remark hôm nay chưa chứng minh nguồn dữ liệu đã được đọc thành công hôm nay.

Hồ sơ đánh giá lab nên giữ các mốc theo nhu cầu:

| Thông tin | Giúp giải thích |
|---|---|
| Phiên bản rule/evaluator | Kết quả thuộc tiêu chí và logic nào? |
| Khoảng dữ liệu nguồn | Bằng chứng nói về thời gian nào? |
| Lần đọc/đánh giá thành công | Đã kiểm tra được nguồn tới khi nào? |
| Lần xuất outcome/readback | Kết quả đã được chuyển tới Scorecards tới mức nào? |
| Phần chưa xử lý | Entity nào thiếu kết quả hoặc còn lỗi thu thập? |

Những mốc này là thiết kế vận hành, không tự là field native trong mọi response Scorecards. Nếu cần lưu ngoài remarks, dùng hệ thống ghi nhận được nhóm quản lý; không tự thêm field API không có trong schema.

Chọn độ mới cần thiết theo tiêu chí. Owner metadata ổn định có nhu cầu khác dữ liệu vận hành biến động theo giờ. Đánh giá nhanh hơn không giúp nếu integration đọc cache cũ hoặc nguồn không bao phủ trường hợp cần kiểm tra.

Không giả định outcome cũ tự hết hạn hoặc tự chuyển fail theo một TTL nếu chưa có cơ chế đó trong cấu hình thực. Cần phát hiện evaluator dừng, nguồn mất quyền hoặc thiếu entity mới để người đọc biết phần nào chưa được xác minh.

Với rule dựa trên dữ liệu gần đây, “không quan sát được” có thể do service ít hoạt động, nguồn mất dữ liệu hoặc filter sai. Chọn cách đánh giá theo contract, tránh ép mọi service vào cùng một nhịp telemetry rồi coi kết quả là mức trưởng thành tuyệt đối.
## 13. Chuyển khoảng hở thành việc có người phụ trách

Một outcome `fail` chỉ hữu ích khi người đọc hiểu cần sửa điều gì và ai có thể xử lý. Trong mô hình lab, owner của rule phụ trách ý nghĩa tiêu chuẩn và evaluator; owner của entity phụ trách phối hợp cải thiện service. Hai vai trò có thể thuộc hai đội khác nhau.

Ví dụ, platform sở hữu rule “service có runbook điều tra”. Đội thanh toán sở hữu `checkout-lab`. Nếu nguồn Catalog đã đọc thành công nhưng runbook thiếu, đội thanh toán bổ sung tài liệu và liên kết đúng; nếu evaluator đọc nhầm field hoặc bỏ sót schema, platform sửa evaluator. Không chuyển lỗi thu thập thành lỗi của đội ứng dụng chỉ để mọi hàng đều có người nhận.

Một hồ sơ cải thiện nhỏ có thể gồm:

| Nội dung | Ví dụ tự dựng |
|---|---|
| Đối tượng | `service:checkout-lab`, môi trường lab |
| Rule và phiên bản | `runbook-present`, tiêu chí phiên bản 2 |
| Khoảng hở | Chưa có liên kết runbook đáp ứng contract |
| Bằng chứng | Metadata đã đọc, thời điểm đọc và nguồn được phép xem |
| Đầu mối | Đội sở hữu service; platform hỗ trợ evaluator |
| Việc cần làm | Viết runbook, kiểm tra người trực mở được, cập nhật metadata |
| Điều kiện đóng | Nguồn đã sửa, đánh giá lại thành công và outcome mới đã xác minh |

Các trường trên là thiết kế theo dõi công việc, không phải schema bắt buộc của Scorecards. Có thể liên kết tới ticket hoặc tài liệu phù hợp, đồng thời tránh đưa thông tin bí mật vào remarks, ảnh chụp hay liên kết có token.

Sửa nguyên nhân tại nguồn trước khi coi công việc đã hoàn tất. Đánh dấu `pass` thủ công chỉ vì đã mở ticket sẽ khiến Scorecards nói khác thực tế. Nếu cần ghi nhận tiến độ, theo dõi trạng thái công việc riêng và giữ outcome đúng với điều kiện của rule.

Điểm thấp không tự quyết định dừng triển khai. Một tổ chức muốn dùng tiêu chuẩn làm điều kiện phát hành phải thiết kế rõ chính sách, ngoại lệ, quyền quyết định và cách xử lý khi nguồn đánh giá hỏng. Trong bài này, Scorecards là bằng chứng hỗ trợ ưu tiên vận hành; bài không dựng một cổng chặn phát hành hay tự chạy hành động khắc phục.

## 14. Đọc xu hướng cùng thay đổi của phạm vi

Một biểu đồ điểm tăng có thể do service được cải thiện, nhưng cũng có thể do bỏ rule khó hoặc loại entity chưa đạt. Để giải thích xu hướng, cần giữ cả lịch sử tiêu chí và tập đối tượng được đánh giá.

Ví dụ tự dựng: ban đầu có 10 service, một rule áp dụng cho cả 10; 6 service `pass`, 4 service `fail`. Tỷ lệ của tập đó là 60%. Nếu thay filter để bốn service chưa đạt không còn thuộc phạm vi, tập còn lại đạt 100% dù chưa sửa service nào.

Hai phép nhìn có ích cho hai câu hỏi khác nhau:

- **Phạm vi hiện tại:** các entity hiện được áp dụng tiêu chuẩn đang đạt tới đâu?
- **Tập cố định để so sánh:** các entity và rule đã chọn từ đầu thay đổi thế nào trong khoảng thời gian xem xét?

Đây là cách tổ chức phân tích của bài học, không phải lời khẳng định mọi biểu đồ có sẵn đều khóa được tập cố định bằng một nút. Nếu giao diện không biểu đạt đúng câu hỏi, cần một báo cáo có dữ liệu và định nghĩa phù hợp; không tự gán cách tính đó cho biểu đồ đang xem.

Datadog có báo cáo Scorecards Performance để xem lịch sử và lọc theo các chiều hỗ trợ. Khi sử dụng, đối chiếu phạm vi, khoảng thời gian và cách tổng hợp thực tế của báo cáo với câu hỏi của nhóm. [Tài liệu Scorecards Performance](https://docs.datadoghq.com/internal_developer_portal/eng_reports/scorecards_performance/)

Hồ sơ so sánh lab nên ghi ít nhất: thời điểm, rule đang bật, phiên bản tiêu chí, tập entity, số `pass/fail/skip`, phần thiếu kết quả và các thay đổi phạm vi. Nếu thêm một rule mới, điểm tổng trước và sau không còn phản ánh cùng bộ tiêu chuẩn; cần chú thích thay đổi đó.

Đọc kết quả theo đội cũng cần bối cảnh. Đội có nhiều hệ thống cũ, service ít hoạt động hoặc phạm vi tiêu chuẩn rộng hơn có thể mang nhiều công việc cải thiện hơn. Không dùng một điểm trung bình để kết luận đội nào làm việc tốt hơn nếu chưa biết mẫu số và sự khác biệt về trách nhiệm.

Ưu tiên các khoảng hở theo ảnh hưởng vận hành: service quan trọng thiếu người chịu trách nhiệm có thể đáng xử lý trước việc thêm một liên kết tài liệu ít dùng. Bổ sung nhiều rule dễ đạt để kéo điểm lên không giải quyết được khoảng hở có hậu quả lớn.

## 15. Triển khai tiêu chuẩn theo từng bước

Một tiêu chuẩn tốt cần có người hiểu, bằng chứng đọc được và cách sửa khả thi. Trước khi áp dụng rộng, dùng một nhóm entity lab đại diện cho các trường hợp khác nhau: có đủ metadata, thiếu dữ liệu bắt buộc, có ngoại lệ hợp lệ và lỗi nguồn.

Trình tự đề xuất:

1. Viết contract cho rule và xác nhận nguồn có thể đo điều kiện đó.
2. Chọn phạm vi nhỏ, công bố cách hiểu outcome và đầu mối giải đáp.
3. Kiểm tra các mẫu có kết quả biết trước, bao gồm trường hợp evaluator lỗi.
4. Ghi nhận các khoảng hở, phân biệt lỗi dữ liệu với lỗi tiêu chí hoặc logic đánh giá.
5. Thống nhất mức ưu tiên cải thiện, thời gian xem lại và độ mới bằng chứng.
6. Mở rộng phạm vi sau khi nhóm có thể giải thích kết quả và xử lý các vấn đề thường gặp.

Đây là quy trình triển khai nội bộ được đề xuất. Không giả định tạo một custom rule sẽ tự hoàn thành việc truyền thông, đào tạo hoặc phân công.

Với ngoại lệ, hồ sơ nên nêu yêu cầu nào chưa đáp ứng, lý do, phạm vi, người chấp thuận, biện pháp bù đắp và ngày xem lại. Ngày xem lại trong tài liệu không tự làm outcome hết hiệu lực; nếu muốn tự động hóa cần một cơ chế được thiết kế và kiểm chứng riêng.

Không biến ngoại lệ thành `skip` chỉ vì cách đó giúp điểm tổng đẹp hơn. `skip` cần theo đúng contract về trường hợp không áp dụng. Khi yêu cầu vẫn áp dụng nhưng được tạm chấp thuận chưa đáp ứng, giữ cách biểu đạt trung thực với chính sách của tổ chức.

Khi sửa rule, đánh giá ảnh hưởng trước: đổi phạm vi có thể thêm hoặc bỏ entity; đổi tiêu chí có thể làm hàng loạt outcome thay đổi; đổi level làm thay đổi lộ trình hoàn thành. Ghi phiên bản và lý do để người đọc phân biệt cải thiện thực tế với thay đổi chính sách.

Nếu ngừng một evaluator hoặc chuyển cách đánh giá, xác định nguồn nào tiếp tục được phép ghi kết quả. Không để tác vụ cũ và mới cùng ghi outcome của một cặp entity–rule rồi dựa vào kết quả tình cờ được ghi sau.

## 16. Xem kết quả và tổ chức công việc trong Datadog

Khi có quyền truy cập môi trường lab, bắt đầu từ một entity đã biết và một rule đã có bằng chứng. Mở khu vực Internal Developer Portal/Scorecards tương ứng trên site đang dùng; tên và bố trí màn hình có thể khác theo phiên bản hoặc quyền.

Một lần đọc có mục đích nên trả lời được các câu hỏi sau:

1. Entity này có đúng định danh cần theo dõi không?
2. Rule nào đang được áp dụng, ai chịu trách nhiệm tiêu chí?
3. Outcome hiện tại nói điều gì, nguồn và mốc thời gian nào giải thích được nó?
4. Rule thuộc level nào, còn thiếu điều kiện nào cho bước tiếp theo?
5. Nếu không thấy kết quả, đó là ngoài phạm vi, chưa có outcome hay lỗi đánh giá?

Không dùng thao tác đổi outcome để “sửa giao diện”. Chỉ điều chỉnh thủ công khi phương thức đó phù hợp với contract, có bằng chứng và có người chịu trách nhiệm; cần hiểu một evaluator tự động có thể ghi kết quả lại sau đó.

Tài liệu Using Scorecards mô tả việc xem kết quả, xu hướng và tạo báo cáo định kỳ. Tính năng gửi báo cáo liên quan đến workflow và nơi nhận; cần cấu hình, quyền và phê duyệt tổ chức phù hợp trước khi thực hiện. Bài học chỉ mô tả cách dùng, không tạo workflow hoặc gửi báo cáo. [Tài liệu Using Scorecards](https://docs.datadoghq.com/internal_developer_portal/scorecards/using_scorecards/)

Khi nhiều entity cần cải thiện theo cùng một mục tiêu, Campaigns của Internal Developer Portal có thể dùng để tổ chức một đợt công việc gắn với các rule và thời hạn. Campaign giúp theo dõi nỗ lực cải thiện; việc có campaign không tự chứng minh các rule đã đạt. [Tài liệu Campaigns](https://docs.datadoghq.com/internal_developer_portal/campaigns/)

Chẳng hạn, nhóm lab có thể dự kiến một đợt “bổ sung runbook cho service thanh toán”. Trước khi tạo thực tế, cần xác định entity, rule, đầu mối và điều kiện hoàn thành. Không gửi thông báo rộng hoặc chạy remediation chỉ để thử một bài đọc.

## 17. Bài thực hành: ba service và ba tiêu chuẩn

Bài thực hành dùng dữ liệu tự dựng, có thể làm trên giấy hoặc bản ghi lab được phép sử dụng. Không cần gửi API, tạo rule hay kết nối tài khoản thật để hiểu cách diễn giải.

### 17.1. Định nghĩa phạm vi và tiêu chí

Chọn ba entity `checkout-lab`, `inventory-lab` và `billing-lab`, cùng kind `service`. Ba rule đều áp dụng cho cả ba trong vòng đầu:

- **R1 — Có owner:** metadata chỉ tới đội chịu trách nhiệm hợp lệ theo contract lab.
- **R2 — Có runbook:** có liên kết runbook mà đầu mối vận hành được phép mở.
- **R3 — Có bằng chứng theo dõi phiên bản:** nguồn lab xác nhận đáp ứng tiêu chí về phiên bản đã công bố.

Các rule này là mô hình giảng dạy, không khẳng định trùng tên hoặc logic của default rule Datadog. Giữ yêu cầu nhỏ và rõ; ví dụ R2 không được tự suy rộng thành “runbook đã được diễn tập thành công” nếu bằng chứng chỉ kiểm tra liên kết.

### 17.2. Đọc dữ liệu và ghi kết quả

Giả sử nguồn đã đọc thành công cho cả ba service:

| Entity | R1 | R2 | R3 | Cần làm |
|---|---|---|---|---|
| `checkout-lab` | pass | pass | pass | Theo dõi độ mới, giữ nguồn đúng |
| `inventory-lab` | pass | fail | pass | Bổ sung runbook đáp ứng contract |
| `billing-lab` | fail | pass | fail | Xác định owner và bổ sung bằng chứng phiên bản |

Có 6 outcome `pass` trên 9 outcome được tính: 66,67%. Chỉ `checkout-lab` đạt cả ba rule. Viết cả hai nhận xét để tránh hiểu 66,67% là hai phần ba số service hoàn tất toàn bộ tiêu chuẩn.

Tạo hồ sơ cải thiện cho `inventory-lab`: nguồn đã đọc được, thiếu gì, ai sửa và cần bằng chứng nào để đóng. Sau khi tài liệu được bổ sung, đánh giá lại R2. Nếu điều kiện đã đạt và readback xác nhận outcome mới, tập này có 7/9 `pass`, khoảng 77,78%; hai trong ba service đạt toàn bộ ba rule.

### 17.3. Đưa lỗi thu thập vào tình huống

Trong vòng tiếp theo, giả sử nguồn kiểm tra phiên bản của `billing-lab` bị từ chối quyền truy cập. Đây là lỗi của quá trình thu thập, chưa chứng minh điều kiện R3 đang đạt hay chưa đạt ở thời điểm mới.

Hồ sơ cần ghi rõ chưa xác minh được R3 của `billing-lab`, thời điểm và nguyên nhân. Nếu outcome `fail` cũ còn hiển thị, không gọi nó là kết quả mới vừa đánh giá thành công. Nếu đang `pass` từ trước, cũng không lấy điểm đó làm bằng chứng nguồn vẫn hoạt động.

Không gửi một state tự bịa như `unknown` vào endpoint chỉ chấp nhận ba giá trị đã nêu. Cách lưu lỗi thu thập, hiển thị độ mới hoặc phát hiện evaluator hỏng là phần thiết kế vận hành riêng. Khôi phục quyền, đọc lại nguồn và tạo outcome khi có đủ căn cứ.

Đếm thêm số cặp entity–rule được kỳ vọng và số cặp có đánh giá mới thành công. Chỉ số bao phủ này giúp người đọc biết mức độ tin cậy của lần chạy; nó không tự là một trường mặc định trong Scorecards.

### 17.4. Đưa trường hợp không áp dụng vào tình huống

Giả sử sau đó tổ chức thêm một loại entity là thư viện dùng chung. Tiêu chuẩn “có bằng chứng phiên bản triển khai runtime” có thể không phù hợp với thư viện đó; cần xác nhận lại định nghĩa, không tự bỏ qua chỉ vì khó thu thập.

Có hai hướng thiết kế tùy contract: giới hạn phạm vi rule vào đúng loại đối tượng cần triển khai, hoặc dùng `skip` cho trường hợp không áp dụng mà rule vẫn cần biểu đạt. Ghi rõ lựa chọn vì nó ảnh hưởng cách đếm phạm vi và mẫu số. Không loại `billing-lab` chỉ để che một kết quả chưa đạt.

Kết thúc bài thực hành, người học cần giải thích được đâu là thiếu tiêu chuẩn, đâu là lỗi bằng chứng, đâu là không áp dụng và mỗi trường hợp cần hành động gì.

## 18. Những lỗi diễn giải thường gặp

| Nhầm lẫn | Cách xử lý phù hợp |
|---|---|
| Có owner nên chắc chắn liên hệ được người trực | Kiểm tra contract; metadata ownership và khả năng nhận điều phối là các bằng chứng khác nhau |
| Có SLO nên service đang đạt SLO | Xem riêng kết quả reliability và khoảng thời gian liên quan |
| Điểm tổng bằng tỷ lệ entity đạt mọi rule | Xem cách tổng hợp, đếm outcome và kiểm tra từng entity |
| `skip` tương đương `pass` | Giải thích điều kiện không áp dụng và ảnh hưởng mẫu số |
| Không thấy outcome nghĩa là đạt | Kiểm tra phạm vi, evaluator, quyền và dữ liệu thiếu |
| Lần outcome đổi gần đây là lần đọc nguồn thành công | Đối chiếu hồ sơ đánh giá và bằng chứng thu thập |
| Tạo rule là có đánh giá tự động | Xác định phương thức tạo outcome, cách kích hoạt và readback |
| API nhận request là mọi outcome đã hiển thị đúng | Kiểm tra xử lý bất đồng bộ và đọc lại kết quả cần thiết |
| Đổi filter rồi điểm tăng là đã cải thiện hệ thống | Ghi thay đổi phạm vi, so sánh trên tập phù hợp |
| Đổi owner metadata là đã cấp quyền sửa rule | Kiểm tra quyền thực tế riêng |
| Mọi service phải có dữ liệu gần đây giống nhau | Thiết kế tiêu chí phù hợp loại workload và điều kiện hoạt động |
| Điểm cao đủ để bỏ qua một khoảng hở nghiêm trọng | Xem từng rule quan trọng, entity liên quan và ảnh hưởng vận hành |

Khi xuất hiện kết quả khó giải thích, quay lại contract, entity, nguồn và mốc thời gian. Chỉnh cách biểu đạt trước khi mở rộng một báo cáo có thể khiến nhiều người hiểu sai cùng một số.

## 19. Hồ sơ bàn giao và tiêu chí hoàn thành bài học

Một ghi nhận lab có thể dùng mẫu dưới đây. Đây là mẫu mô tả để đọc và điền, không phải payload để gửi vào Datadog:

```text
Mục tiêu tiêu chuẩn:
Scorecard và rule:
Phiên bản tiêu chí:
Kind và phạm vi entity:
Nguồn bằng chứng, điều kiện truy cập:
Phương thức đánh giá:
Nhịp đánh giá dự kiến, độ mới cần thiết:
Lần đánh giá thành công gần nhất:
Số cặp entity-rule kỳ vọng / đã xác minh:
Số pass / fail / skip / phần thiếu kết quả mới:
Cách tính điểm và mẫu số:
Thay đổi phạm vi hoặc rule trong kỳ:
Khoảng hở ưu tiên và đầu mối xử lý:
Điều kiện đánh giá lại và đóng công việc:
Ngoại lệ, người chấp thuận và mốc xem lại:
Bằng chứng readback:
```

Người học hoàn thành bài khi có thể viết một tiêu chuẩn kiểm tra được, chọn phạm vi hợp lý, giải thích ba outcome hợp lệ và phân biệt chúng với việc chưa có bằng chứng mới. Với ví dụ ba service, cần tính đúng điểm tổng, nhận ra số entity đạt tất cả rule là câu hỏi khác và chỉ ra vì sao thay phạm vi có thể làm điểm tăng.

Một Scorecard có giá trị khi giúp đội vận hành nhận ra khoảng hở, tìm đúng người xử lý và kiểm tra lại cải thiện bằng dữ liệu. Giữ tiêu chí rõ, bằng chứng có độ mới phù hợp và mẫu số giải thích được để điểm số hỗ trợ quyết định về hệ thống.
