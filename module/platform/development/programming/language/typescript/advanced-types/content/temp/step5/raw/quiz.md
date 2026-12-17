Câu 1: Với `type Lock<T> = { readonly [K in keyof T]: T[K] }`, phép biến đổi này áp dụng điều gì cho các thuộc tính của `T`?
A. Giữ khóa và kiểu giá trị, thêm `readonly` cho từng thuộc tính.
B. Giữ khóa và kiểu giá trị, thêm dấu `?` cho từng thuộc tính.
C. Giữ khóa và kiểu giá trị, bỏ `readonly` trên từng thuộc tính.
D. Giữ khóa và kiểu giá trị, thay chúng bằng `string`.
Đáp án đúng: A

Câu 2: Trong mapped type `{ [K in keyof T]-?: T[K] }`, toán tử `-?` thực hiện thao tác nào?
A. Loại modifier tùy chọn khỏi các thuộc tính được ánh xạ.
B. Loại modifier readonly khỏi các thuộc tính được ánh xạ.
C. Loại toàn bộ khóa có kiểu giá trị chứa `undefined`.
D. Loại mọi `undefined` được khai báo tường minh trong `T`.
Đáp án đúng: A

Câu 3: Một thư viện dùng `{ -readonly [K in keyof T]: T[K] }`; giới hạn của thay đổi này là gì?
A. Bỏ `readonly` đệ quy ở mọi đối tượng lồng trong `T`.
B. Chỉ bỏ `readonly` ở mức các thuộc tính đang được ánh xạ.
C. Bỏ `readonly` và làm mọi thuộc tính trở nên bắt buộc.
D. Đổi mọi giá trị readonly thành một đối tượng sao chép mới.
Đáp án đúng: B

Câu 4: Với `{ [K in keyof T as Exclude<K, 'secret'>]: T[K] }`, điều gì xảy ra nếu `T` có khóa `secret`?
A. Khóa `secret` vẫn có mặt nhưng giá trị thành `never`.
B. Khóa `secret` được đổi tên thành chuỗi ký tự `never`.
C. Khóa `secret` bị loại, các thuộc tính còn lại được giữ.
D. Mọi khóa có cùng kiểu giá trị với `secret` đều bị loại.
Đáp án đúng: C

Câu 5: Trong ``{ [K in keyof T & string as `get${Capitalize<K>}`]: T[K] }``, mục đích của `as` là gì?
A. Đổi các kiểu giá trị thành chuỗi nhưng giữ nguyên tên khóa.
B. Tạo thêm khóa mới mà luôn giữ cả những khóa gốc của `T`.
C. Đổi tên các khóa chuỗi theo mẫu mà vẫn giữ kiểu giá trị.
D. Chỉ đổi các khóa số mà không ảnh hưởng khóa kiểu chuỗi.
Đáp án đúng: C

Câu 6: Một getter khai báo `get<T, K extends keyof T>(obj: T, key: K): T[K]`; phần `T[K]` biểu diễn gì?
A. Hợp kiểu giá trị của mọi khóa có mặt trong `T`.
B. Kiểu giá trị tại khóa `K` của kiểu đối tượng `T`.
C. Tập khóa của `T` tương thích với kiểu giá trị `K`.
D. Bản sao `T` chỉ còn một thuộc tính được chọn bởi `K`.
Đáp án đúng: B

Câu 7: Cho `A = { id: number; name: string }` và `B = { id: number; active: boolean }`; `keyof (A | B)` là gì?
A. Chỉ khóa `id`, vì an toàn để truy cập ở cả hai nhánh.
B. Hợp `id | name | active`, từ toàn bộ khóa hai nhánh.
C. Chỉ `name | active`, là các khóa riêng của từng nhánh.
D. Không có khóa nào vì cấu trúc hai đối tượng khác nhau.
Đáp án đúng: A

Câu 8: Dùng `Pick<User, 'id' | 'name'>` với `User` có nhiều thuộc tính; kiểu kết quả có đặc điểm nào?
A. Bỏ hai khóa được chọn và giữ mọi khóa còn lại.
B. Giữ tất cả khóa nhưng đổi hai khóa chọn thành `never`.
C. Chuyển tất cả khóa của `User` thành dạng tùy chọn.
D. Chỉ giữ hai khóa được chọn cùng các modifier gốc.
Đáp án đúng: D

Câu 9: Mục đích của `Record<'read' | 'write', boolean>` trong TypeScript là gì?
A. Tạo tuple type có hai phần tử với giá trị `boolean`.
B. Tạo union type chỉ gồm hai khóa `read` và `write`.
C. Tạo object type có hai khóa và giá trị kiểu `boolean`.
D. Tạo object runtime mới từ hai khóa `read` và `write`.
Đáp án đúng: C

Câu 10: Với `{ -readonly [K in keyof T]-?: T[K] }`, hai modifier bị tác động như thế nào?
A. Thêm `readonly` và dấu tùy chọn ở mức thuộc tính.
B. Bỏ `readonly` nhưng vẫn giữ dấu tùy chọn của `T`.
C. Chỉ bỏ `undefined` khỏi kiểu giá trị, giữ modifier.
D. Bỏ `readonly` và dấu tùy chọn ở mức thuộc tính.
Đáp án đúng: D

Câu 11: Cho `type Wrap<T> = T extends string ? { s: T } : { n: T }`; `Wrap<'x' | 1>` cho kết quả nào?
A. Union giữa `{ s: 'x' }` và `{ n: 1 }` theo từng nhánh.
B. Một object `{ s: 'x' | 1 }` từ toàn bộ union đầu vào.
C. Một object `{ n: 'x' | 1 }` từ toàn bộ union đầu vào.
D. Giao kiểu `{ s: 'x' } & { n: 1 }` của hai nhánh.
Đáp án đúng: A

Câu 12: Với `type All<T> = [T] extends [string] ? true : false`, `All<'x' | 1>` bằng kiểu nào?
A. Chỉ `true`, do có ít nhất một thành viên là string.
B. Union `true | false`, do điều kiện phân phối từng nhánh.
C. Kiểu `never`, do tuple không dùng được trong điều kiện.
D. Chỉ `false`, do union được kiểm tra chung một lần.
Đáp án đúng: D

Câu 13: Cho `type F<T> = T extends string ? 'yes' : 'no'`; `F<never>` được suy ra thành gì?
A. `'yes'`, vì `never` có thể gán cho kiểu `string`.
B. `never`, vì không có thành viên union nào để phân phối.
C. `'no'`, vì `never` không phải một literal string.
D. `'yes' | 'no'`, do cả hai nhánh đều được chọn.
Đáp án đúng: B

Câu 14: Cho `type F<T> = T extends string ? 1 : 2`; kết quả của `F<any>` là gì?
A. Chỉ `1`, vì `any` luôn được coi là kiểu `string`.
B. Chỉ `2`, vì `any` không tương thích với `string`.
C. `1 | 2`, vì `any` có thể cho cả hai nhánh điều kiện.
D. `never`, vì `any` không thể dùng trong conditional type.
Đáp án đúng: C

Câu 15: Với `type R = unknown extends string ? 1 : 2`, TypeScript xác định `R` như thế nào?
A. `2`, vì `unknown` không bảo đảm là một `string`.
B. `1`, vì `unknown` có thể chứa giá trị `string`.
C. `1 | 2`, vì `unknown` phân phối thành mọi loại kiểu.
D. `never`, vì `unknown` không có kiểu cụ thể để so sánh.
Đáp án đúng: A

Câu 16: Kết quả của `Exclude<'a' | 'b' | 1, string>` là kiểu nào?
A. `'a' | 'b'`, vì chỉ thành viên kiểu số bị loại.
B. `'a' | 'b' | 1`, vì `Exclude` giữ nguyên union.
C. Chỉ `1`, vì hai thành viên string bị lọc khỏi union.
D. `never`, vì mọi thành viên đều xem là string.
Đáp án đúng: C

Câu 17: Cho `Extract<string | 12 | true, string | number>`; kiểu đầu ra là gì?
A. Chỉ `true`, vì nhánh này nằm ngoài điều kiện.
B. `string | 12`, vì hai nhánh gán được vào điều kiện.
C. `string | 12 | true`, vì giữ trọn union nguồn.
D. `never`, vì điều kiện không trùng toàn bộ union.
Đáp án đúng: B

Câu 18: Khi sử dụng `NonNullable<string | null | undefined>`, kiểu nhận được là gì?
A. `string | null`, vì chỉ loại `undefined`.
B. `string`, sau khi loại `null` lẫn `undefined`.
C. `string | undefined`, vì chỉ loại `null`.
D. `never`, vì union gốc chứa kiểu nullable.
Đáp án đúng: B

Câu 19: Với `type Item<T> = T extends ReadonlyArray<infer U> ? U : never`, `Item<readonly number[]>` là gì?
A. `readonly number[]`, vẫn là kiểu mảng đầu vào.
B. `unknown`, vì `readonly` không cho suy luận phần tử.
C. `number`, là kiểu phần tử được `infer` từ mảng.
D. `never`, vì `ReadonlyArray` từ chối mảng readonly.
Đáp án đúng: C

Câu 20: Cho `type T = ReturnType<() => Promise<string>>`; `T` được xác định thành gì?
A. `string`, là kiểu sau khi tự động chờ `Promise`.
B. `Promise<string>`, là kiểu trả về trực tiếp của hàm.
C. `() => Promise<string>`, là kiểu toàn bộ hàm đầu vào.
D. `never`, vì `ReturnType` bỏ qua hàm trả Promise.
Đáp án đúng: B

Câu 21: Khi dùng `Awaited<Promise<Promise<number>>>`, kết quả biểu diễn loại dữ liệu nào?
A. `number`, sau khi giải các lớp Promise lồng nhau.
B. `Promise<number>`, vì chỉ giải lớp Promise ngoài.
C. `Promise<Promise<number>>`, vì giữ nguyên kiểu gốc.
D. `never`, vì Promise lồng nhau không thể khai báo.
Đáp án đúng: A

Câu 22: Với `Parameters<(id: string, retry?: number) => boolean>`, kiểu thu được mô tả điều gì?
A. Tuple `[string, number]` bắt buộc cả hai tham số.
B. Union `string | number | undefined` của các tham số.
C. Tuple `[id: string, retry?: number]` gồm hai tham số.
D. Kiểu `boolean` đại diện cho kết quả trả về của hàm.
Đáp án đúng: C

Câu 23: Một hàm overload có chữ ký `f(x: string): string; f(x: number): number`; `ReturnType<typeof f>` là gì?
A. `number`, theo chữ ký overload được khai báo sau cùng.
B. `string`, theo chữ ký overload được khai báo đầu tiên.
C. `string | number`, vì hợp toàn bộ overload signatures.
D. `never`, vì `ReturnType` không chấp nhận hàm overload.
Đáp án đúng: A

Câu 24: Với `type Unpack<T> = T extends Promise<infer R> ? R : T`, kết quả `Unpack<Date>` là gì?
A. `Date`, vì nhánh không phải Promise giữ nguyên `T`.
B. `unknown`, vì không suy luận được `infer R` từ Date.
C. `never`, vì nhánh ngoài Promise bị loại khỏi kiểu.
D. `Promise<Date>`, vì điều kiện tạo thêm một lớp Promise.
Đáp án đúng: A

Câu 25: Cho `S = 'sm' | 'lg'`, `C = 'red' | 'blue'`; kiểu chuỗi mẫu `${S}-${C}` có bao nhiêu giá trị literal?
A. Hai: `sm-red`, `lg-blue` do ghép theo vị trí.
B. Hai: `sm-blue`, `lg-red` do chỉ ghép chéo.
C. Một: `sm|lg-red|blue` do union thành chuỗi.
D. Bốn: `sm-red`, `sm-blue`, `lg-red`, `lg-blue`.
Đáp án đúng: D

Câu 26: Với ``[K in keyof T & string as `${K}Changed`]: (v: T[K]) => void``, khi `T` có `id: number`, điều gì được tạo?
A. Callback `idChanged` chỉ nhận tên trường kiểu `string`.
B. Callback `idChanged` nhận một giá trị kiểu `number`.
C. Callback `id` nhận tên của sự kiện dưới dạng `string`.
D. Callback `Changed` dùng chung cho tất cả thuộc tính.
Đáp án đúng: B

Câu 27: Biểu thức kiểu `Uppercase<'saveDraft'>` cho kết quả chính xác nào?
A. `'SaveDraft'`, vì chỉ chữ cái đầu tiên được viết hoa.
B. `'SAVEDRAFT'`, vì tất cả chữ cái đều chuyển thành hoa.
C. `'savedraft'`, vì tất cả chữ cái chuyển thành thường.
D. `'SAVE_DRAFT'`, vì tự chèn dấu gạch dưới trước chữ hoa.
Đáp án đúng: B

Câu 28: Cho ``type Base<S> = S extends `${infer P}Changed` ? P : never``; `Base<'statusChanged'>` là gì?
A. `'Changed'`, phần hậu tố của chuỗi cần nhận diện.
B. `'statusChanged'`, toàn bộ chuỗi đầu vào ban đầu.
C. `'status'`, phần chuỗi được suy ra trước hậu tố.
D. `never`, vì `infer` không hỗ trợ chuỗi mẫu.
Đáp án đúng: C

Câu 29: Ba union độc lập có mỗi union 10 literal được ghép trong template literal type; tác động dễ gặp nhất là gì?
A. Chỉ tạo 10 literal vì các nhánh ghép theo cùng chỉ số.
B. Tự rút gọn về `string` trước khi tạo tổ hợp cụ thể.
C. Chỉ giữ literal có mặt trong giao của cả ba union.
D. Tạo tới 1.000 tổ hợp literal và tăng chi phí type check.
Đáp án đúng: D

Câu 30: Trong thiết kế object cấu hình, khác biệt cốt lõi giữa `satisfies` và type assertion `as` là gì?
A. `satisfies` kiểm tra schema runtime khi gọi đến hàm.
B. `satisfies` thay kiểu suy luận bằng kiểu mục tiêu luôn.
C. `satisfies` bỏ phép kiểm tra giống ép kiểu bằng `as`.
D. `satisfies` kiểm tra gán được mà vẫn giữ kiểu suy luận.
Đáp án đúng: D

Câu 31: Với `get<T, K extends keyof T>(obj: T, key: K): T[K]`, ràng buộc của `K` bảo đảm điều gì?
A. `K` nhận mọi chuỗi, kết quả luôn có kiểu `unknown`.
B. `K` là khóa hợp lệ của `T`, kết quả có đúng kiểu `T[K]`.
C. `K` chỉ nhận khóa của `T` có giá trị là `string`.
D. `K` nhận mọi key runtime, kết quả luôn có kiểu `any`.
Đáp án đúng: B

Câu 32: Sau `const xs = ['red', 'blue'] as const`, kiểu của biến `xs` phù hợp mô tả nào?
A. Mảng `string[]` có hai phần tử và vẫn cho phép `push`.
B. Tuple `[string, string]` không giữ literal của phần tử.
C. Union `'red' | 'blue'` thay cho toàn bộ giá trị mảng.
D. Tuple readonly chứa hai literal `'red'` và `'blue'`.
Đáp án đúng: D

Câu 33: Trong `choose<C>(values: readonly C[], fallback: NoInfer<C>)`, tác dụng của `NoInfer<C>` là gì?
A. Ép fallback tự biến thành một phần tử thuộc kiểu `C`.
B. Ngăn đối số fallback mở rộng `C` suy ra từ `values`.
C. Bắt `C` chỉ được suy luận từ fallback, bỏ qua values.
D. Bỏ kiểm tra kiểu của fallback để tránh lỗi biên dịch.
Đáp án đúng: B

Câu 34: Với `strictNullChecks` và `exactOptionalPropertyTypes`, gán `{name: undefined}` cho `{name?: string}` có hợp lệ không?
A. Không, trừ khi kiểu `name` khai báo thêm `undefined`.
B. Có, vì dấu `?` luôn cho phép ghi `undefined` tường minh.
C. Có, vì ghi `undefined` sẽ xóa thuộc tính tự động.
D. Không, vì thuộc tính tùy chọn phải luôn được cung cấp.
Đáp án đúng: A

Câu 35: Khi bật `noUncheckedIndexedAccess`, kiểu của `xs[i]` với `xs: number[]` được suy ra là gì?
A. `number` vì mảng chỉ khai báo phần tử kiểu `number`.
B. `undefined` do chỉ số không được khai báo là literal.
C. `number | undefined` do chỉ số có thể vượt phạm vi.
D. `never` vì truy cập chỉ số trên mảng bị chặn hoàn toàn.
Đáp án đúng: C

Câu 36: Một thư viện dùng `Assert<Equal<Actual, Expected>>` bằng conditional types; mục đích của bài test này là gì?
A. Để so sánh dữ liệu runtime và trả về boolean trong test.
B. Để tự động tạo JSON schema của cả hai kiểu cần so sánh.
C. Để chặn tất cả union xuất hiện trong kiểu của hàm API.
D. Để việc khác biệt kiểu tạo lỗi ngay trong lúc biên dịch.
Đáp án đúng: D

Câu 37: Khác biệt quan trọng của `// @ts-expect-error` so với việc âm thầm bỏ qua lỗi kiểu là gì?
A. Báo lỗi nếu dòng được đánh dấu không còn lỗi type check.
B. Bỏ qua tất cả các lỗi phát sinh trong cùng tệp nguồn.
C. Chỉ là ghi chú cho người đọc, không tác động đến `tsc`.
D. Chuyển toàn bộ biểu thức thành `any` trước khi kiểm tra.
Đáp án đúng: A

Câu 38: Trong CI kiểm thử thư viện type-only, tác dụng của `tsc --noEmit` là gì?
A. Kiểm tra kiểu và luôn sinh file declaration tương ứng.
B. Chỉ kiểm tra cú pháp và bỏ qua các ràng buộc kiểu dữ liệu.
C. Chạy unit test của dự án thay cho bước kiểm tra kiểu.
D. Kiểm tra kiểu mà không sinh các tệp JavaScript đầu ra.
Đáp án đúng: D

Câu 39: Khi generic type trở nên chậm, tùy chọn `tsc --extendedDiagnostics` hỗ trợ điều tra điều gì?
A. Độ trễ network của IDE và tốc độ cache của npm registry.
B. Mức dùng GPU của trình duyệt khi các component render.
C. Thời gian chạy E2E test của ứng dụng trên thiết bị.
D. Số type instantiations và thời gian kiểm tra trong tsc.
Đáp án đúng: D

Câu 40: Một conditional type đệ quy lồng template union gây lỗi type instantiation quá sâu; hướng xử lý phù hợp là gì?
A. Chia thành nhiều alias nhưng giữ nguyên mọi nhánh đệ quy.
B. Thay các nhánh hiện có bằng union với nhiều literal hơn.
C. Giảm độ sâu đệ quy và số nhánh union cần mở rộng.
D. Thêm `infer` ở mọi cấp mà không giảm số lần phân phối.
Đáp án đúng: C
