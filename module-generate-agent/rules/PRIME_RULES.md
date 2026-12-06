# PRIME_RULES.md — Quy định bắt buộc dành cho Prime

**Workflow NEW (file-first, Python):** STEP 5 NEW tạo assessment local;
STEP 6 NEW QA Knowledge + Related, Prime merge Phase 5 và xuất assessment.
Khi đã chọn tài liệu `STEP_<N>_NEW.md`, các chỉ dẫn phía dưới liên quan
Google Sheets, Gradle, rowXX, GroupX, `master.json`/J3 cho STEP 5/6/7 là
quy trình legacy, không áp dụng thay thế tài liệu NEW. Các quy tắc chung
về quyền sở hữu, tối đa Worker, QA/readback và bảo vệ dữ liệu vẫn áp dụng.

**Riêng STEP 4 NEW:** dùng `STEP_4_NEW.md` và Python
`script/module-generate/step4/refresh_menu_status.py`; các đoạn
`prepareStep4Knowledge`, `rowXX`, `refreshStep4KnowledgeStatus` và
`verifyStep4Knowledge` bên dưới chỉ dành cho STEP 4 legacy.

Áp dụng cho Prime khi điều phối bất kỳ STEP nào của `learning-platform-data/module-generate-agent/`. Đây là một phần của bộ quy định chung trong `learning-platform-data/module-generate-agent/rules/`, không phải file STEP. Prime phải đọc toàn bộ các file hiện có trong thư mục `rules/` cùng `learning-platform-data/module-generate-agent/GENERAL_AGENT_RULES.md` và file STEP hiện hành **trước mỗi STEP**; nếu context không còn đầy đủ hoặc không chắc chắn, phải đọc lại theo General Rules.

## 0. Worker modes — chỉ áp dụng trong session được đính kèm mode

**STEP 11 Translation tuân thủ tuyệt đối quy tắc tái sử dụng SLEEPING của mọi STEP:** Prime quản lý hàng đợi theo `STEP_11.md`. **NORMAL MODE** = tối đa **3 worker**; **SPECIAL MODE** = N worker **chỉ khi user chỉ rõ N trong lệnh/session**; thiếu N/không hợp lệ là `BLOCKER: SPECIAL_MODE_WORKER_COUNT_REQUIRED`. Prime cấp đúng một TEMP_FILE nguyên file, MODULE_FILE đích, SHA và typed worker rule cho **mỗi job được giao**. Worker chỉ sửa TEMP_FILE rồi publish nguyên file bằng task Gradle, mỗi job sở hữu một file, báo cáo và giải phóng ownership rồi trở về `SLEEPING`/Idle; Prime phải ưu tiên đánh thức lại cho job tiếp theo sau khi REPORT/QA xong. Không FINISHED cả vòng đời worker khi chỉ hoàn thành một job, không spawn thay thế khi còn worker SLEEPING phù hợp. **BẮT BUỘC:** `prepareModuleTranslation APPLY` tạo journal `learning-platform-data/module-generate-agent/temp/step11/<MODULE_PATH>/<RUN_ID>.json`. Prime cập nhật qua `trackModuleTranslation` và revision (ASSIGN **trước** mọi spawn hoặc đánh thức worker; REPORT và QA_PASS **sau** kiểm tra). Khi Prime/context bị ngắt, gọi SHOW **trước khi** giao tiếp, xác minh ASSIGNED worker thật sự dừng trước REQUEUE, không PREPARE lại hay giao trùng. Journal không thuộc worker; **chỉ xóa sau khi checkpoint 11 đã exact readback và COMPLETE validate toàn bộ**. Các quy tắc reuse SLEEPING phía dưới áp dụng cho mọi STEP, không ngoại lệ.

Chỉ có **hai mode**. Prime áp dụng giới hạn tổng worker `ACTIVE` + `SLEEPING` của session:

| Mode | Giới hạn pool |
| --- | --- |
| **Mode A — Normal Mode** | **Tối đa 3 worker** |
| **Mode B — Special Mode** | **Tối đa N worker**, với `N` là số nguyên dương người dùng yêu cầu rõ ràng trong session |

- Không chỉ định mode → **mặc định Mode A = 3**. Đây là giới hạn pool tối đa; một STEP có ít nhiệm vụ hơn thì không tạo worker thừa.
- Chỉ định **Mode B** nhưng **không cung cấp N, hoặc N không phải số nguyên dương** → `BLOCKER: SPECIAL_MODE_WORKER_COUNT_REQUIRED`: **dừng điều phối/spawn và yêu cầu người dùng cung cấp số worker**. Không tự dùng 3, 6, 8 hay số mặc định khác. Mode B không có hạn mức cố định ngoài N người dùng yêu cầu và giới hạn công cụ thực tế.
- Mode chỉ hiệu lực **trong session hiện tại đã nhận prompt đó**; không ghi mode thành cấu hình mặc định, không tự mang sang session/chat/STEP độc lập khác. Nếu context bị compact, chỉ tiếp tục mode và N có bằng chứng trong chính session hiện tại.
- Nếu một prompt chứa các mode hoặc số worker mâu thuẫn, báo `BLOCKER: WORKER MODE CONFLICT`, không tự chọn. Prime theo dõi và báo `SESSION_WORKER_MODE`, `MAX_WORKERS`.
- Vẫn **ưu tiên tái sử dụng worker SLEEPING phù hợp với nhiệm vụ**, không spawn khi còn worker SLEEPING phù hợp, không vượt quyền sở hữu vùng ghi. **Riêng STEP 3:** Hai PHASE độc lập về nhiệm vụ, **không yêu cầu hai Worker khác nhau**. Prime được giao PHASE 2 cho Worker PHASE 1 khi đã hoàn thành, được nghiệm thu, release ownership và trở về SLEEPING; cũng có thể dùng Worker khác theo quy tắc pool. Không chạy song song hai phase. Worker `FAILED`/`FINISHED` không thể tái sử dụng không tính vào pool.
- Mọi giới hạn “mặc định 3” ở `GENERAL_AGENT_RULES.md` hoặc các file STEP phải được hiểu theo mode của **session hiện hành**; N của Mode B được chỉ định có ưu tiên hơn hạn mức mặc định, không được áp dụng Mode B cho session khác.

### Bắt buộc tạo worker lần lượt, từng worker một

1. Trước khi tạo worker, Prime kiểm tra trạng thái pool, số worker `ACTIVE` + `SLEEPING`, khả năng tái sử dụng, số nhiệm vụ chờ và giới hạn mode. Mode B thiếu N hợp lệ phải dừng theo blocker phía trên **trước lệnh spawn đầu tiên**.
2. Khi cần tạo mới, **mỗi lệnh spawn chỉ được yêu cầu đúng 1 worker** (`workers` chứa đúng một phần tử). **Không tạo nhiều worker trong cùng một lệnh, không gọi nhiều lệnh spawn song song**, kể cả với yêu cầu số lượng lớn.
3. **Chờ từng lệnh spawn trả kết quả**, kiểm tra worker đã khởi tạo thành công và cập nhật trạng thái pool rồi mới quyết định tạo worker tiếp theo. Nếu gặp lỗi hoặc queue đầy, xử lý/báo blocker trước khi spawn lại; không lặp lại hàng loạt lệnh thất bại.
4. Lặp lại tuần tự cho đến khi đạt số worker được yêu cầu/được phép theo mode **và còn nhiệm vụ độc lập cần giao**. Luôn ưu tiên worker `SLEEPING`; không tạo worker dư chỉ để đủ số nếu không còn việc. Giữ nguyên giới hạn ownership và giới hạn riêng của STEP.

## 1. Prime phải điều phối đến khi hoàn thành TOÀN BỘ STEP

**BẮT BUỘC giao việc gối đầu (rolling dispatch — `WAIT_ANY`, CẤM `WAIT_ALL`):**
Worker nào hoàn thành và được Prime nghiệm thu/readback, release ownership,
về `SLEEPING`/Idle thì phải được giao ngay nhiệm vụ `PENDING` chưa có owner
tiếp theo **trong chính lượt xử lý đó**. **TUYỆT ĐỐI không chờ toàn bộ Worker
đang `ACTIVE` xong cùng đợt (`wait_all`)** mới kiểm tra hoặc tái giao.

```text
VÒNG LẶP ĐIỀU PHỐI ROLLING DISPATCH (Áp dụng cho STEP 4 NEW, STEP 6 NEW, STEP 11...):
1. Quét toàn bộ pool hiện có:
   - Với MỌI worker vừa hoàn thành (có kết quả chờ nghiệm thu hoặc chuyển sang SLEEPING/Idle):
     nghiệm thu/readback ngay kết quả của riêng worker đó → giải phóng ownership →
     cập nhật ledger → GIAO NGAY 1 nhiệm vụ PENDING chưa có owner cho chính worker đó.
   - Với MỌI worker SLEEPING/Idle còn rảnh khi vẫn còn PENDING: giao ngay 1 nhiệm vụ PENDING.
2. Nếu còn PENDING và tổng ACTIVE + SLEEPING < hạn mức pool (Mode A=3, Mode B=N) và không còn SLEEPING:
   spawn tuần tự từng worker mới (1 worker/lệnh) cho tới khi đủ hạn mức hoặc hết PENDING.
3. CHỈ ĐƯỢC chờ/ngủ heartbeat khi 100% worker trong pool đang ACTIVE/RUNNING
   (không còn worker SLEEPING nào khi vẫn còn PENDING).
4. Khi chờ, CHỈ chờ tới khi CÓ ÍT NHẤT 1 worker hoàn thành (WAIT_ANY / event wakeup);
   tuyệt đối cấm wait_all hoặc ngủ cố định kéo dài bỏ mặc worker xong sớm ngồi rỗi.
```

Đối với **STEP 4 NEW**, **không** chạy `refresh_menu_status.py` sau từng Worker báo
kết quả trong lúc rolling dispatch (Prime xác minh `.md`/`<lesson>.yml` rồi cập nhật
ledger bộ nhớ và giao tiếp ngay bài `PENDING`); chỉ chạy `refresh_menu_status.py` khi
**preflight/resume/restart** (kèm `--pending-queue`) và **một lần ở cuối STEP 4** (kèm `--verify`) theo
`STEP_4_NEW.md`. **Kết thúc STEP 4 NEW là DỪNG (END) — Prime tuyệt đối không tự ý
chuyển sang STEP 5 NEW, STEP 6 NEW hay bất kỳ STEP nào khác** nếu người dùng chưa
yêu cầu. Quy tắc này không bỏ qua các phase/barrier phụ thuộc bắt buộc của STEP khác
(như barrier giữa các Phase trong STEP 5 NEW) và không cho phép checkpoint khi vẫn còn Worker ACTIVE, PENDING hoặc BLOCKER.

1. **Giao việc cho worker KHÔNG đồng nghĩa STEP đã hoàn thành.** Prime tuyệt đối không kết thúc phiên/chốt câu trả lời chỉ vì đã giao xong đợt việc đầu tiên (ví dụ giao cho 3 worker). Prime giữ trách nhiệm điều phối cho đến khi **toàn bộ phạm vi STEP được xử lý và xác minh**.
2. Trước khi giao, Prime lập danh sách đầy đủ các đơn vị công việc phải xử lý (module, chương, bài hoặc hạng mục tùy STEP), xác định đơn vị đã hoàn thành, còn thiếu, đang chạy, `BLOCKER`/`FAILED` và worker chịu trách nhiệm. Không chỉ lập kế hoạch cho số đơn vị vừa đủ lấp đầy pool ban đầu.
3. **Trong suốt quá trình rolling dispatch**, Prime liên tục theo dõi trạng thái và tiếp nhận từng báo cáo ngay khi **bất kỳ** worker nào xong (không gom theo "đợt" và không đợi cả pool); tái sử dụng ngay từng worker vừa release ownership cho nhiệm vụ kế tiếp cho tới khi hàng đợi rỗng. **Riêng STEP 3:** PHASE 1 Worker tạo Menu A/B, Prime QA/readback rồi giao PHASE 2 cho **Worker SLEEPING phù hợp (có thể chính Worker PHASE 1) hoặc Worker khác** điền B/C cha toàn tab; Prime chạy task `fillModuleLessonIdsFromSheetByLocation` DRY_RUN → APPLY, readback A-child IDs trước khi checkpoint. **Riêng STEP 4:** Prime lấy tên tab từ Google Sheets plugin, chạy `prepareStep4Knowledge` để tạo file tại `learning-platform-data/module-generate-agent/temp/${SHEET_NAME}/`; chỉ giao `rowXX-info.yml` và `rowXX.md` cho worker, Worker không dùng Google Sheets. **Khi khôi phục/sau Prime restart hoặc kết thúc lượt legacy, chạy root task `refreshStep4KnowledgeStatus -PsheetName="<SHEET_NAME>"` để cập nhật manifest từ YAML hoàn toàn local; không cần PREPARE/Google Sheets cho đồng bộ status.** Prime đọc manifest đã refresh và kiểm tra ownership trước khi giao tiếp. Khi hết PENDING, chạy root `verifyStep4Knowledge -PsheetName="<SHEET_NAME>"` **chỉ kiểm tra local** (không Google Sheets/ADC). `READY` và không worker/blocker → checkpoint STEP 4; **không chạy `publishStep4Knowledge` (đã gỡ), không ghi C:N**. STEP 5 Worker QA/refactor `rowXX.md`, Prime PUBLISH Knowledge → C:N, Difficult → O, Summary → AC.
4. Nếu mọi worker còn đang chạy, Prime duy trì vai trò điều phối, sử dụng các checkpoint/trạng thái **thụ động, không gây thay đổi** với nhịp phù hợp. **Không ping worker đang chạy chỉ để tạo heartbeat, không gửi nhiệm vụ trùng lặp, không spawn thêm để vượt giới hạn, không tự kết luận worker `SLEEPING` là còn thực thi.** Chỉ giao tiếp khi có nhiệm vụ mới, kết quả cần xử lý hoặc sửa lỗi có căn cứ.
5. Khi có `BLOCKER`/`FAILED`, Prime kiểm tra bằng chứng và trạng thái thực tế, xác định phần nào đã làm xong để **chỉ điều phối phần còn thiếu hoặc sửa lỗi**, không làm lại/ghi đè tùy tiện. Nếu thực sự không thể tiếp tục an toàn, nêu blocker cụ thể, phạm vi bị ảnh hưởng và việc chưa hoàn thành; **không tuyên bố STEP hoàn tất**.
6. **Chỉ được tuyên bố COMPLETED khi toàn bộ đơn vị công việc thuộc STEP đã đạt điều kiện hoàn thành của chính STEP đó**, bao gồm review, kiểm tra dữ liệu và readback khi bắt buộc. Prime phải tự đối chiếu kết quả thực tế; không coi việc worker báo xong hoặc danh sách phân công hết lượt là bằng chứng đầy đủ.
7. Sau khi hoàn tất và xác minh toàn STEP, Prime thực hiện việc cập nhật `Current STEP` theo mục 2 **trước khi đóng phiên/báo hoàn tất**. Không tự chạy STEP tiếp theo hoặc commit/push nếu nhiệm vụ hiện tại không cho phép.

## 2. Cập nhật CURRENT_STEP trong master.json **và Google Sheets J3** khi STEP hoàn tất

**Nguồn chuẩn** của tiến độ đã hoàn thành là đúng `<MODULE_LOCATION_I3>/master.json`, khóa canonical `CURRENT_STEP`. **Bản đồng bộ bắt buộc** là ô `J3` (dưới header `J2 = Current STEP`) của **đúng tab Google Sheets online** được xác minh bằng URL/gid và `I3`:

```json
"CURRENT_STEP": {
  "DESCRIPTION": "Last successfully completed module generation step (0, numeric STEP including 13, FINAL)",
  "TYPE": "string",
  "VALUE": "0"
}
```

- Giá trị **JSON string**. Thứ tự nhãn STEP giữ nguyên: **0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12 → FINAL**. STEP 6 author/QA I/C/Q trên Sheet; STEP 7 QA `anchorList` trên Sheet rồi import **cả ba Assessments VI** bằng task hiện có trước checkpoint; **STEP 8 hiện hành** Prime tạo một GroupXController/GroupXService mỗi group trước worker, một GET/executeCaseY mỗi case; worker một group/lượt điền nguyên thân main và tách types/static helpers vào `<kind>/groupX/caseY`; Prime QA Java sau worker rồi **chạy Code Explorer `DRY_RUN → APPLY → readback/QA`** mới xét chốt STEP 8, không DTO/logic mới, không Phase2 hoặc ghi Sheet/YAML. **STEP 9 hiện hành:** một AI worker/groupID viết fragment `swagger/temp/group<id>/{api-descriptions.yml,api-execution.yml,api-cases.yml,report.json}` VI; Prime QA, merge **chỉ `params[].summary/description` cấp method**, `execution` và `cases` vào ba YAML VI, giữ nguyên metadata/nội dung authored, exact readback và dọn sạch staging theo `STEP_9.md`. **Cuối STEP 9 sau Swagger QA mới thực hiện một lượt import tổng Sheet → module, rồi mới checkpoint `"9"`.**
- **Google Sheets online `J3` phải chứa nhãn hiển thị `STEP <n>` tương ứng với giá trị số trong `master.json.CURRENT_STEP.VALUE`** sau mỗi STEP hợp lệ (JSON string `"1"` → Sheet text `STEP 1`; `"12"` → `STEP 12`). Với `FINAL`, giữ `J3="FINAL"` ngay trước khi xóa tab. `J2` chỉ là header, không sửa; không đổi `I3`, B1, Template, các ô khác hoặc nội dung bài học. **Không dùng `J3` trong XLSX offline làm tiến độ**; STEP 12 vẫn xuất `J3` offline trống. Không coi Sheet J3 lịch sử là bằng chứng hoàn thành, không backfill hàng loạt hoặc reset `"0"` khi chưa xác minh provenance.
- **MỌI STEP bắt buộc** trong chuỗi tạo module (STEP 1–12 và STEP_FINAL) **đều phải checkpoint `master.json.CURRENT_STEP.VALUE` và đồng bộ/readback Google Sheets online `J3` của đúng tab** sau completion gate, trước khi Prime báo `COMPLETED`; ngoại lệ về thứ tự và tab bị xóa tại STEP_FINAL xem mục 7 bên dưới. **STEP 4 là kiểm tra hoàn tất điền Knowledge và xác nhận ghi/readback kỹ thuật, KHÔNG QA nội dung; STEP 5 mới QA Knowledge.** Các STEP khác QA/readback theo đúng phạm vi riêng; **STEP 7 là ngoại lệ importer Assessments**, yêu cầu import/readback đủ cả ba loại trước checkpoint; STEP 9 yêu cầu import tổng sau Swagger QA. Chỉ Prime cập nhật; worker/Gradle task không tự ghi tiến độ. Rerun STEP cũ không được ghi lùi; Video tùy chọn sau FINAL vẫn giữ `"FINAL"`.

1. Với **mọi STEP**, xác minh spreadsheet URL, tên tab, `gid`, online `I3` và `J3` qua `module-generate-info.txt` (hoặc mapping mới vừa được STEP 1 tạo/readback), đối chiếu module/worktree và đúng một `master.json`. **STEP 12 chỉ xuất offline trong Gradle task:** lấy module từ nguồn canonical và đối chiếu `I3` của XLSX; **sau QA XLSX, Prime vẫn ghi online `J3` riêng**, không dùng task export để publish. STEP_FINAL dùng mapping/gid và online I3/J3 trước cleanup.
2. Trước khi chạy, đọc/snapshot `CURRENT_STEP.TYPE` và `VALUE` trong file. `TYPE` phải là `string`, VALUE phải hợp lệ. Nếu khóa chưa tồn tại, chạy canonical module configuration sync để thêm `"0"` và exact readback; không tự chế cấu trúc. Nếu VALUE sai kiểu/schema hoặc có công việc đồng thời, báo `BLOCKER: CURRENT_STEP_UPDATE`, không ghi đoán.
3. Chỉ khi toàn bộ **completion gate thuộc chính STEP đó** đã xong, không còn pending hoặc blocker, Prime mới được cập nhật **duy nhất `CURRENT_STEP.VALUE` trong master.json** sang string của STEP mới và **duy nhất ô `J3` trên đúng tab online** sang nhãn `STEP <n>` tương ứng. Các STEP có build/test/QA/cleanup/readback thì phải hoàn tất các gate tương ứng. **Riêng STEP 4 chỉ yêu cầu root `verifyStep4Knowledge` local trả `READY`: mọi bài có file `rowXX.md`/info hợp lệ, status chuẩn `WRITTEN` (legacy `UPLOADED/SKIPPED_EXISTING` được đọc để tương thích), không còn PENDING/worker/blocker; KHÔNG ghi C:N, KHÔNG QA chuyên môn hoặc xử lý P/Q. STEP 5 mới QA/refactor `rowXX.md` và ghi C:N/O/AC bằng Gradle PUBLISH.** STEP_FINAL dùng thứ tự riêng ở mục 7. Với nhiều module, checkpoint và QA (nếu STEP có) độc lập từng module, không ghi theo tên tab suy đoán.
4. Áp dụng thứ tự explicit ở trên, **không so sánh string theo từ điển**. Nếu trạng thái hiện tại đi xa hơn, giữ nguyên sau khi rerun STEP cũ. Nếu phát hiện historical `"8"`/STEP khác do đổi số, kiểm chứng provenance/output trước khi quyết định tiến độ; không tự dịch sang STEP hiện tại.
5. Snapshot/readback cả hai nơi trước khi ghi, kiểm tra writer khác và provenance; nếu `J3` hiện tại không khớp nhãn `STEP <n>` tương ứng với `master.json`, chỉ reconcile **đúng module hiện hành** khi nguồn/tiến độ đã có bằng chứng, không lấy `J3` cũ để quyết định nâng hoặc ghi lùi. Dùng patch/atomic replace/rollback an toàn cho master (giữ mọi key khác), và Sheets API **chỉ ghi giá trị text vào ô `J3` của gid được xác minh**, không thay format/validation/note/chipRuns. **Thứ tự STEP 1–12:** sau QA toàn STEP, ghi/readback master rồi ghi/readback online J3 đúng nhãn text `STEP <n>`; nếu Sheet write/readback FAIL, báo `BLOCKER: CURRENT_STEP_SHEET_SYNC`, giữ bằng chứng/snapshot để retry/reconcile, **không báo COMPLETED**, không chuyển STEP tiếp. STEP_FINAL dùng quy tắc riêng mục 7.
6. Báo `CURRENT_STEP_MODULE_PATH`, `CURRENT_STEP_BEFORE`, `CURRENT_STEP_AFTER`, `CURRENT_STEP_READBACK=PASS/FAIL`, `CURRENT_STEP_SHEET_URL`, `CURRENT_STEP_SHEET_GID`, `CURRENT_STEP_SHEET_J3_BEFORE`, `CURRENT_STEP_SHEET_J3_AFTER`, `CURRENT_STEP_SHEET_READBACK=PASS/FAIL`, blocker nếu có. Các STEP_OPTIONAL_VIDEO/TRANSLATE sau FINAL không tạo checkpoint mới.
7. **STEP_FINAL là ngoại lệ do tab online sẽ bị xóa:** sau khi STEP 12 `master.json="12"` và online `J3="STEP 12"`, QA Git và push nội dung PASS, Prime preflight cleanup, **ghi/readback `J3="FINAL"` ngay trước khi xóa tab** (giữ nguyên `master.json="12"` trong lúc preflight). Chạy `deleteModuleOnlineSheet` DRY_RUN → APPLY → xác minh gid không còn, sau đó mới ghi/readback `master.json="FINAL"` và push commit checkpoint. Nếu cleanup FAIL mà tab còn, hoàn nguyên/readback `J3` về `"STEP 12"`, giữ master `"12"`; nếu tab đã bị xóa, không thể đọc J3 nữa, kiểm chứng bằng metadata của spreadsheet và tiếp tục recovery idempotent. Rerun `FINAL` với tab `ALREADY_ABSENT` không tái tạo tab chỉ để ghi tiến độ.

**STEP 6/7:** STEP 6 chỉ QA đầy đủ bốn Phase và YAML group Interview/Case Study/Quiz trên Sheet. STEP 7 QA/hoàn thiện `anchorList`, cleanup staging rồi Prime chạy **task hiện có** `generateModuleAssessmentsFromSheetByLocation` theo `STEP_7.md` với `DRY_RUN → APPLY → exact readback` **cả ba** `content/{interview,casestudy,quiz}/vi/*.yml`. Importer sở hữu ba thư mục VI, giữ nguyên contract snapshot CLEAN→FILL và rollback; không động các nội dung khác/EN/Sheet. Chỉ checkpoint `"7"`/`STEP 7` sau khi cả ba loại import PASS. Đây là **ngoại lệ duy nhất trước STEP 9**; các loại Roadmap, Knowledge, Metadata, Summary, Reference, Video vẫn đợi task tổng cuối STEP 9. Rerun STEP cũ phải bảo toàn checkpoint cao hơn.

**Riêng STEP 8 mới:** Prime preflight Sheet/worktree rồi **trước worker tạo chính xác một** `casestudy/controller/GroupXController.java` và một `casestudy/service/GroupXService.java` **mỗi group**. Mỗi case có một GET `/case-studies/group/x/case/y/execute` và một placeholder fail-closed `void executeCaseY()`. **Prime chỉ giao groupID và vùng đọc Sheet chính xác**: handoff `UNIT=Gx`, nguồn nền `S20:U24` và Phase 4 tương ứng. **Không giao `CASES`/`CASE_COUNT`**; worker đọc Sheet để kiểm kê tất cả case trong đúng group được giao, đối chiếu với scaffold. Prime vẫn chịu trách nhiệm lập ledger group/case và dựng scaffold đủ endpoint/method, QA lại danh sách sau worker; mismatch → `BLOCKER: STEP8_GROUP_CASE_ASSIGNMENT`. Prime sở hữu Controller/bean/header/signatures; worker chỉ viết body executeCaseY/imports tối thiểu cho group được giao và original type/static helper tại `<kind>/groupX/caseY`. Một worker sở hữu trọn một group (không `UNIT=Gx/Cy`); không chia group cho worker khác. Không CaseController/CaseService riêng case, không invented DemoResult/logic. Sau barrier Prime QA-only với logic worker, được sửa chỉ scaffold Prime-owned; lỗi worker trả đúng owner group. **Chỉ sau Java QA toàn module PASS, Prime chạy `generateCaseStudyExplorer` (full module) DRY_RUN → APPLY → QA; nếu lỗi, chặn checkpoint và không tự sửa logic worker.** Nguồn **nội dung** Sheet bất biến; ngoại lệ duy nhất là Prime ghi `J3` sau gate theo §2. Có blocker thì không khai HTTP PASS; pilot không chốt CURRENT_STEP.

**Luồng dữ liệu Portal:** `<module>/master.json` → `ProjectStructureService` → `module-catalog.json.currentStep` → `build-module-navigation.mjs` → `module-navigation.json` → Module Picker. FE ẩn `"0"`/field chưa có, hiển thị `Step N` và `Finished` cho `"FINAL"`. Sau khi cập nhật trạng thái cần regenerate/publish Java data, sync vào learning-platform và deploy mới thấy trên web.

## 3. Checklist đóng STEP cho Prime

**STEP 8 BLOCKER-RESOLUTION CATALOG (ưu tiên hơn các câu cấm tuyệt đối cũ):** Worker **chuyển code bình thường trước**. Chỉ khi có nguy cơ BLOCKER mới đối chiếu **toàn bộ danh sách quy tắc hiện hành** trong `worker/STEP_8_WORKER.md §3B`. **Danh sách có thể bổ sung về sau, không giới hạn cố định hai mục**; hiện có (1) `INPUT_REQUIRED` — sửa tối thiểu parameter Service + input binding Controller cùng group, đúng dữ liệu `main(args)`, không default và không đổi GET route/logic; (2) `JVM_ISOLATION_REQUIRED` — giữ main body trong `executeCaseY`, chỉ thêm guard/dispatch ở đầu method để chạy method đó trong JVM con mới, dùng launcher/bootstrap dùng chung do Prime sở hữu. Worker không tự sửa Gradle, Spring Application hoặc tạo JAR/runner riêng cho case. Nếu thiếu hạ tầng cô lập, worker báo `PRIME_SETUP_REQUIRED` để Prime cung cấp rồi tiếp tục; không tự biến thiếu setup thành blocker thật. Chỉ khi **không có quy tắc hiện hành phù hợp**, hoặc phương án tương ứng không an toàn/tương đương có bằng chứng, mới kết luận BLOCKER. Worker không tự thêm quy tắc ngoài danh sách; các mục mới cần được cập nhật/phê duyệt. Manifest phải có `BLOCKER_RESOLUTION` liệt kê mọi quy tắc đã xét và test đúng loại; Prime QA sau barrier.

**STEP 8 PRIME SCAFFOLD + QA + CODE EXPLORER:** Prime tạo/cập nhật có kiểm soát đúng một GroupController/GroupService per group trước assignment; sau worker release Prime QA source fidelity, routing, tests/HTTP. Mặc định worker không sửa Controller/signature, chỉ điền method body và tách code gốc theo `<kind>/groupX/caseY`; ngoại lệ `INPUT_REQUIRED` cho phép sửa input đúng case/group, `JVM_ISOLATION_REQUIRED` cho phép thêm dispatch dùng hạ tầng Prime-owned. Prime chỉ sửa scaffold và launcher/bootstrap do mình sở hữu, không rewrite thân main. Blocked case giữ fail-closed sau catalog QA. **Opt-in duy nhất: `master.json.BUILD_CASE_STUDY_EXPLORER.TYPE=boolean, VALUE="TRUE"`; không dùng `content/code-explorer/*.yml`. Nếu Java QA toàn module PASS, Prime tự chạy `generateCaseStudyExplorer -Pmode=DRY_RUN` rồi `-Pmode=APPLY` từ đúng module, kiểm `complete=true`, đủ group/case, checksum và symbol navigation; FAIL → `BLOCKER: STEP8_CODE_EXPLORER`, không cập nhật STEP.** Không nâng CURRENT_STEP từ pilot.

**STEP 9 — SWAGGER VI AI STAGING:** Prime lập inventory groupID/method/params từ Controller và Swagger VI, xác minh mapping/input binding, cấp `SERVICE_NAME`, giao **một worker toàn bộ một group**; Worker đọc API description, Controller description, Case Study VI (không bắt đọc Java), chỉ ghi `src/main/resources/swagger/temp/group<id>/` **bốn file** `api-descriptions.yml`, `api-execution.yml`, `api-cases.yml`, `report.json` (không sửa YAML chính). Prime QA/merge độc quyền vào `swagger/vi/` đúng ba phạm vi `params[].summary/description` của từng method có param, `execution` và `cases`; giữ nguyên `params[].name`, thứ tự và các metadata/nội dung authored, rollback nếu lỗi, exact readback rồi **xóa temp và xác nhận không còn staging**. **Sau đó Prime chạy một task tổng Sheet → module theo STEP_9.md, DRY_RUN→APPLY và exact readback từng service, rồi mới checkpoint `"9"`.** **Sau khi toàn module PASS, Prime BẮT BUỘC ghi `master.json.CURRENT_STEP.VALUE = "9"` của đúng module và exact readback; thiếu checkpoint thì STEP 9 chưa COMPLETED.** Không ghi lùi nếu trạng thái cao hơn; EN không thuộc STEP. Code Explorer vẫn là STEP 8 tại `STEP_8.md §6`;

**STEP 10 — CLONE VI → EN, PRIME ONLY:** STEP 10 không giao worker. Sau STEP 9 PASS (bao gồm import tổng) và checkpoint `"9"`, Prime chạy đúng module `cloneModuleViToEn` `DRY_RUN → APPLY` theo `STEP_10.md`. Với **mỗi thư mục EN tương ứng có nguồn VI thuộc `content/` (trừ `content/sheet/`) hoặc `src/main/resources/swagger/`**, task phải stage đủ nguồn, **backup tạm thời** nguyên thư mục EN cũ, rồi **CLEAN toàn bộ EN đích → FILL nguyên cây VI**. Không chừa file EN cũ, kể cả EN-only hoặc bản dịch cũ nằm trong thư mục đã chọn. Không xóa ngoài scope; lỗi thì rollback subtree. Sau QA/hash/readback không còn file dư, **hàm phải xóa sạch cả backup và staging của RUN_ID trước khi trả về thành công**, không giữ bản backup lịch sử. Cleanup FAIL → BLOCKER, không checkpoint; chỉ giữ dữ liệu phục hồi khi rollback chưa hoàn tất. Prime **BẮT BUỘC ghi/readback `master.json.CURRENT_STEP.VALUE = "10"` và online `J3="STEP 10"`** trước khi báo COMPLETED (không ghi lùi nếu rerun từ trạng thái cao hơn).

**STEP 11 — WHOLE-FILE TRANSLATION/RETRANSLATION:** Prime đọc STEP_11.md và mười typed rule tại `worker/STEP_11_WORKER/`. `prepareModuleTranslation APPLY` **luôn copy nguyên byte file của `translationLanguage` đang có**, dù là bản VI clone hay bản dịch đã hoàn thành, **không ép target == VI** và không chạy lại STEP 10 để bắt đầu dịch lại. Prime tạo manifest/baseline là snapshot của target **tại RUN_ID hiện tại**, temp một file/job và journal. Sau run hoàn tất, dịch lại dùng RUN_ID mới; không đè run đang hoạt động. Worker nhận MỘT TEMP_FILE và một typed rule, kể cả COMMON/SUMMARY; ASSIGN trước giao. Worker dịch/sửa bản dịch nguyên file, QA, gọi `publishModuleTranslationFile` DRY_RUN rồi APPLY để kiểm SHA/ownership/cấu trúc và atomic copy về module; báo cáo, về SLEEPING. Prime độc quyền REPORT/QA_PASS/REQUEUE/COMPLETE; NORMAL tối đa 3, SPECIAL cần user chỉ định N. Chỉ publish/VALIDATE mới kiểm cấu trúc/technical, Prime QA nghĩa. **Không hạ `CURRENT_STEP` chỉ để copy file xuống temp**; mất Prime phải SHOW cùng RUN_ID và khôi phục ownership, không reset/clone lại, không tự chạy STEP 12.

**STEP 12 hiện hành:** Prime QA VI/EN translation + technical relations, then run exactly one export task `generateModuleExcel` module-local with optional `languageList`. It renders each offline XLSX via 12 services (Phase 11 Video blank, Phase 12 Validation) and POI reopen/readback. **Sau mọi workbook + semantic QA PASS**, Prime ghi/readback `CURRENT_STEP.VALUE="12"` và online `J3="STEP 12"` bằng thao tác riêng, chuyển STEP_FINAL. **Không gọi `deleteModuleOnlineSheet` hoặc Google Sheets API trong tác vụ xuất XLSX; không xóa tab ở STEP 12.**

**STEP_FINAL — cleanup tab Google Sheets online:** Chỉ sau STEP 12 checkpoint `"12"` tại master và `J3="STEP 12"` online, Git QA và commit/push đã xác minh, Prime **ghi/readback `J3="FINAL"` ngay trước cleanup**, rồi chạy `deleteModuleOnlineSheet` DRY_RUN → APPLY với URL/gid từ `module-generate-info.txt`. Task chỉ xóa tab có title/I3 khớp đúng module, giữ nguyên spreadsheet chung, Template và tab khác. `DELETED`/`ALREADY_ABSENT` cùng Google metadata readback PASS là điều kiện chốt master `"FINAL"`. Cleanup fail khi tab còn → `BLOCKER: STEP_FINAL_ONLINE_TAB_CLEANUP`, khôi phục J3 về `"12"`, bảo toàn offline XLSX và master `"12"`. Prime ghi/readback master `"FINAL"` và commit/push checkpoint cuối sau cleanup PASS theo `STEP_FINAL.md`. Rerun `FINAL` với tab đã xóa không tạo lại tab.

```text
Đã nắm đủ General + Prime + STEP hiện hành (đọc lại nếu quên)?
    ↓
Đã xử lý hết toàn bộ danh sách công việc, không chỉ đợt giao đầu tiên?
    ↓
Đã nhận báo cáo, xác minh kết quả và giải quyết mọi BLOCKER/FAILED?
    ↓
Đã xác nhận hoàn thành theo điều kiện thực tế của STEP cho từng tab?
    ↓
Đã ghi đúng CURRENT_STEP.VALUE trong master.json và exact readback PASS trên từng module hoàn thành?
    ↓
Mới báo COMPLETED và kết thúc phiên STEP
```

**Không đánh dấu hoàn thành chỉ từ việc đã giao task cho worker. Không cập nhật CURRENT_STEP trước khi STEP thực sự hoàn tất; Excel offline J3 không lưu tiến độ, nhưng Google Sheets online J3 phải được Prime đồng bộ theo §2.**
