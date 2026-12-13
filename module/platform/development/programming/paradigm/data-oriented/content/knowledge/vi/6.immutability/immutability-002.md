# Bất biến nông và bất biến sâu trong cấu trúc lồng nhau

## 1. Vì sao cần phân biệt?

Trong **Data Oriented Programming (DOP)**, dữ liệu được biểu diễn rõ ràng và phép xử lý nhận đầu vào, trả đầu ra có thể kiểm chứng. Một nguyên tắc thường được sử dụng để giảm trạng thái biến đổi khó dự đoán là **bất biến (immutability)**: sau khi một giá trị được tạo, phần dữ liệu được cam kết bất biến sẽ không bị thay đổi ngoài ý muốn.

Nhưng một object thường không chỉ chứa số và chuỗi. Nó có thể chứa object khác, mảng, map hoặc tham chiếu đến tài nguyên. Vì vậy, câu hỏi “object này có bất biến không?” chưa đủ. Ta cần hỏi: **chỉ lớp ngoài không thay đổi, hay toàn bộ dữ liệu có thể truy cập từ nó cũng không thay đổi?**

Bài này giải thích hai mức:

- **Bất biến nông (shallow immutability):** ngăn thay đổi trực tiếp các thuộc tính hoặc phần tử ở lớp ngoài, nhưng các object được tham chiếu bên trong vẫn có thể thay đổi.
- **Bất biến sâu (deep immutability):** mở rộng cam kết bất biến tới các giá trị lồng nhau và những object có thể truy cập theo các tham chiếu thuộc cấu trúc đó.

Sau bài học, bạn có thể nhận diện aliasing, hiểu giới hạn của readonly và Object.freeze(), thiết kế kiểu dữ liệu chỉ đọc, lựa chọn cách đóng băng runtime phù hợp, và dùng copy-on-write hoặc structural sharing để tạo phiên bản mới mà không sửa dữ liệu cũ.

**Lưu ý:** bất biến không có nghĩa mọi dữ liệu trong hệ thống phải bất biến tuyệt đối. Nó là một hợp đồng về quyền thay đổi. Một vùng xử lý hiệu năng cao vẫn có thể cập nhật tại chỗ nếu ownership, thời điểm và phạm vi cập nhật được xác định rõ.

## 2. Bất biến nông là gì?

Một object có các thuộc tính không thể gán lại ở lớp ngoài, nhưng giá trị mà thuộc tính tham chiếu đến vẫn có thể thay đổi.

Ví dụ TypeScript:

~~~typescript
type Lesson = {
  title: string;
  tags: string[];
};

type Course = {
  courseId: string;
  lesson: Lesson;
};

const course: Readonly<Course> = {
  courseId: "course-42",
  lesson: {
    title: "Hợp đồng dữ liệu",
    tags: ["data", "contract"],
  },
};

// Lỗi biên dịch: thuộc tính ở lớp ngoài là readonly.
// course.courseId = "course-99";

// Vẫn hợp lệ về kiểu: object con chưa được chuyển thành readonly.
course.lesson.title = "Hợp đồng dữ liệu nâng cao";
course.lesson.tags.push("typescript");
~~~

Readonly<Course> chỉ làm các thuộc tính trực tiếp của Course thành chỉ đọc. Trường lesson không thể được gán sang một object khác qua biến course, nhưng object mà nó trỏ tới vẫn có thể được sửa. Đây là **bất biến nông ở mức kiểu**.

Tương tự, readonly với mảng chỉ ngăn thay đổi cấu trúc mảng qua tham chiếu đó:

~~~typescript
const tags: readonly string[] = ["data", "memory"];

// Lỗi biên dịch: không thể push qua tham chiếu readonly.
// tags.push("simd");
~~~

Với mảng object:

~~~typescript
type LessonView = {
  title: string;
};

const lessons: readonly LessonView[] = [
  { title: "Dữ liệu" },
  { title: "Biến đổi" },
];

// Lỗi biên dịch: không thể thay phần tử qua tham chiếu mảng.
// lessons[0] = { title: "Khác" };

// Vẫn hợp lệ: phần tử là object mutable.
lessons[0].title = "Dữ liệu và hợp đồng";
~~~

Mảng không cho phép thêm, xóa hay thay phần tử qua biến lessons, nhưng object ở vị trí 0 vẫn mutable. Điều này quan trọng khi một hàm nhận danh sách chỉ đọc: nếu các phần tử vẫn có thể bị sửa, hàm đó vẫn có thể quan sát dữ liệu thay đổi từ nơi khác.

## 3. Alias là nguyên nhân khiến bất biến nông chưa đủ

**Aliasing** xảy ra khi nhiều biến cùng giữ tham chiếu tới một object. Dù một biến được khai báo chỉ đọc, biến khác vẫn có thể sửa object mà cả hai cùng trỏ tới.

~~~typescript
type Profile = {
  displayName: string;
};

const sharedProfile: Profile = {
  displayName: "An",
};

const view: Readonly<{ profile: Profile }> = {
  profile: sharedProfile,
};

sharedProfile.displayName = "Bình";

// view.profile.displayName cũng quan sát thấy "Bình".
console.log(view.profile.displayName);
~~~

Không có phép gán nào thông qua view, nhưng dữ liệu mà view quan sát vẫn thay đổi. Đây là lý do cần phân biệt:

- **Không cho phép ghi qua một tham chiếu:** chỉ bảo vệ cách sử dụng của một biến hoặc một API.
- **Object không bị thay đổi ở runtime:** cần bảo vệ chính object và những object lồng nhau liên quan.
- **Không có alias mutable bên ngoài:** cần kiểm soát ownership hoặc tạo bản sao phù hợp, vì một alias khác có thể vẫn cho phép thay đổi.

Bất biến sâu có ích khi ta cần một snapshot dữ liệu ổn định được chia sẻ cho nhiều thành phần. Tuy nhiên, chỉ đóng băng một cây object không tự giải quyết mọi vấn đề về quyền sở hữu và tài nguyên bên ngoài.

## 4. Bất biến nông ở runtime: Object.freeze()

Trong JavaScript, Object.freeze() khóa các thuộc tính own-property của object: ngăn thêm hoặc bớt thuộc tính, ngăn đổi giá trị của thuộc tính dữ liệu và ngăn thay đổi các thuộc tính cấu hình. Nó trả lại chính object đó, không tạo bản sao.

~~~typescript
const course = {
  title: "Data Oriented Programming",
  lesson: {
    title: "Bất biến",
  },
};

Object.freeze(course);

// Ở strict mode, phép gán thuộc tính đã freeze thường ném TypeError;
// ở non-strict mode, phép gán có thể bị bỏ qua.
// course.title = "Tên khác";

// Object lồng nhau chưa được freeze.
course.lesson.title = "Bất biến sâu";

console.log(Object.isFrozen(course));        // true
console.log(Object.isFrozen(course.lesson)); // false
~~~

Object.freeze(course) là **shallow freeze**. Nó không tự đi theo tham chiếu lesson để đóng băng object con.

Với mảng, Object.freeze(array) ngăn thay đổi các vị trí và độ dài của mảng đó, nhưng không đóng băng các object nằm trong mảng:

~~~typescript
const items = Object.freeze([
  { sku: "A-1", quantity: 2 },
  { sku: "B-2", quantity: 1 },
]);

// Không thể push hoặc gán phần tử của mảng đã freeze.
// items.push({ sku: "C-3", quantity: 1 });

// Object phần tử vẫn mutable.
items[0].quantity = 5;
~~~

Object.freeze() là biện pháp runtime hữu ích cho lớp ngoài, nhưng không nên nhầm nó với việc tạo một bản sao độc lập. Nếu một tham chiếu khác trỏ tới object con, object con vẫn có thể được sửa.

## 5. Bất biến sâu là gì?

Một cấu trúc dữ liệu được xem là **bất biến sâu** khi mọi giá trị có thể thay đổi trong phạm vi cấu trúc đó đều được bảo vệ theo hợp đồng: thuộc tính trực tiếp, object con, phần tử mảng, và các giá trị lồng sâu hơn. Nếu cấu trúc chứa tham chiếu đến dữ liệu dùng chung, cần xác định rõ tham chiếu đó có nằm trong phạm vi cam kết hay chỉ là handle tới một tài nguyên bên ngoài.

~~~text
Shallow immutable

Course (lớp ngoài được bảo vệ)
  |-- courseId: string
  '-- lesson: object mutable
         |-- title: string
         '-- tags: array mutable
                |-- "data"
                '-- "memory"

Deep immutable (toàn bộ cây dữ liệu được bảo vệ)

Course
  |-- courseId: string
  '-- lesson
         |-- title: string
         '-- tags: readonly array
                |-- "data"
                '-- "memory"
~~~

Sơ đồ này mô tả một cây dữ liệu. Với đồ thị object có nhiều tham chiếu tới cùng một nút hoặc có chu trình, việc duyệt cần theo dõi object đã thăm để không lặp vô hạn. Ngoài ra, một hệ thống cần quyết định có đóng băng cả những object được chia sẻ từ bên ngoài hay không.

### Bất biến sâu không chỉ là “đệ quy gọi freeze”

Các kiểu dữ liệu đặc biệt có trạng thái nội bộ:

| Kiểu | Giới hạn của Object.freeze() | Cách xử lý |
|---|---|---|
| Object thuần | Đóng băng thuộc tính own-property, nhưng chỉ ở lớp được gọi | Duyệt đệ quy các object con nếu cần |
| Array | Khóa các vị trí/phần tử ở lớp mảng; object bên trong vẫn có thể mutable | Duyệt phần tử rồi freeze mảng |
| Map | Object.freeze(map) không ngăn map.set() hoặc map.delete() | Dùng wrapper chỉ đọc, API không lộ Map mutable, hoặc cấu trúc immutable chuyên biệt |
| Set | Object.freeze(set) không ngăn set.add() hoặc set.delete() | Dùng wrapper/collection chỉ đọc thực sự |
| Date | Các phương thức như setTime() vẫn có thể thay đổi giá trị nội bộ | Dùng timestamp dạng number/string hoặc wrapper không lộ mutator |
| TypedArray | Không thể dựa vào Object.freeze() cho phần tử; một số typed array có phần tử có thể ném lỗi khi freeze | Dùng bản sao, ownership rõ hoặc API chỉ đọc phù hợp |
| Class instance | Trường private và trạng thái nội bộ không được bảo vệ đầy đủ chỉ bằng freeze thuộc tính | Thiết kế API bất biến hoặc adapter chuyên biệt |

Vì vậy, phải xác định **tập kiểu dữ liệu được hỗ trợ** trước khi viết một hàm deep freeze tổng quát. Một hàm chỉ xử lý object thuần và array là hữu ích cho dữ liệu dạng JSON, nhưng không nên quảng bá như công cụ đóng băng mọi object JavaScript.

## 6. readonly và DeepReadonly<T> trong TypeScript

TypeScript có thể mô tả bất biến ở mức kiểu. Readonly<T> là nông; để biểu diễn dữ liệu lồng nhau, có thể dùng mapped type đệ quy:

~~~typescript
type DeepReadonly<T> =
  T extends readonly (infer Item)[]
    ? readonly DeepReadonly<Item>[]
    : T extends object
      ? { readonly [Key in keyof T]: DeepReadonly<T[Key]> }
      : T;

type Course = {
  courseId: string;
  lesson: {
    title: string;
    tags: string[];
  };
};

type ImmutableCourse = DeepReadonly<Course>;
~~~

Với ImmutableCourse, cả lesson.title lẫn các thao tác thay đổi lesson.tags đều bị TypeScript từ chối:

~~~typescript
declare const course: ImmutableCourse;

// Lỗi biên dịch.
// course.lesson.title = "Tên mới";
// course.lesson.tags.push("simd");
// course.lesson.tags[0] = "memory";
~~~

DeepReadonly<T> là **ràng buộc ở thời điểm biên dịch**. Nó không thay đổi object tại runtime và không ngăn một alias mutable khác sửa dữ liệu:

~~~typescript
const mutable = {
  profile: { displayName: "An" },
};

const readonlyView: DeepReadonly<typeof mutable> = mutable;

// Không sửa được qua readonlyView theo kiểm tra kiểu.
// readonlyView.profile.displayName = "Bình";

// Alias mutable vẫn sửa được object thật.
mutable.profile.displayName = "Bình";
console.log(readonlyView.profile.displayName); // "Bình"
~~~

**Caveat quan trọng:** mapped type đệ quy đơn giản ở trên phù hợp với các cấu trúc dữ liệu thuần gồm primitive, object và array. Nó không tự định nghĩa đúng ngữ nghĩa bất biến cho Map, Set, Date, Promise, function, class instance hoặc tài nguyên có trạng thái nội bộ. Với những kiểu đó, cần kiểu chuyên biệt hoặc một API chỉ đọc được thiết kế rõ ràng.

Ngoài ra, readonly trong TypeScript chủ yếu kiểm soát việc gán qua tham chiếu có kiểu tương ứng. Ép kiểu, any, mã JavaScript không kiểm tra và dữ liệu runtime vẫn có thể vượt qua ràng buộc. Đừng xem một annotation kiểu là biện pháp bảo vệ an toàn trước dữ liệu không tin cậy.

## 7. Deep freeze cho dữ liệu thuần: một ví dụ có giới hạn rõ ràng

Nếu dữ liệu của ứng dụng là object thuần và array, có thể viết hàm đệ quy để đóng băng toàn bộ cấu trúc. Cần xử lý chu trình bằng WeakSet, duyệt cả key dạng symbol và không gọi getter trong lúc duyệt.

~~~typescript
type DeepReadonly<T> =
  T extends readonly (infer Item)[]
    ? readonly DeepReadonly<Item>[]
    : T extends object
      ? { readonly [Key in keyof T]: DeepReadonly<T[Key]> }
      : T;

function deepFreezePlainData<T>(
  value: T,
  seen: WeakSet<object> = new WeakSet<object>()
): DeepReadonly<T> {
  if (typeof value === "function") {
    throw new TypeError("Function không thuộc dữ liệu thuần");
  }
  if (value === null || typeof value !== "object") {
    return value as DeepReadonly<T>;
  }

  const object = value as object;
  if (seen.has(object)) return value as DeepReadonly<T>;

  const prototype = Object.getPrototypeOf(object);
  const isArray = Array.isArray(object);
  if (isArray) {
    if (prototype !== Array.prototype) {
      throw new TypeError("Không hỗ trợ Array subclass");
    }
  } else if (prototype !== Object.prototype && prototype !== null) {
    throw new TypeError("Chỉ hỗ trợ object thuần và array");
  }

  seen.add(object);

  for (const key of Reflect.ownKeys(object)) {
    const descriptor = Object.getOwnPropertyDescriptor(object, key);
    if (!descriptor) continue;

    // Getter/setter có thể ẩn trạng thái hoặc tác dụng phụ.
    if (!("value" in descriptor)) {
      throw new TypeError("Không hỗ trợ accessor property");
    }

    const child = descriptor.value;
    if (typeof child === "function") {
      throw new TypeError("Không hỗ trợ function trong dữ liệu");
    }
    if (child !== null && typeof child === "object") {
      deepFreezePlainData(child, seen);
    }
  }

  return Object.freeze(object) as DeepReadonly<T>;
}
~~~

Hàm này có các giới hạn cố ý:

- Chỉ hỗ trợ object có prototype Object.prototype hoặc null, và array chuẩn.
- Từ chối class instance, Map, Set, Date, typed array, function và accessor property.
- Dùng WeakSet để tránh duyệt vô hạn khi đồ thị tham chiếu có chu trình.
- Duyệt Reflect.ownKeys() nên bao gồm cả key symbol và thuộc tính không enumerable.
- Không gọi getter; accessor bị từ chối để tránh thực thi hành vi ẩn trong lúc kiểm tra.

Ví dụ sử dụng:

~~~typescript
const course = deepFreezePlainData({
  courseId: "course-42",
  lesson: {
    title: "Bất biến",
    tags: ["data", "state"],
  },
});

console.log(Object.isFrozen(course)); // true
console.log(Object.isFrozen(course.lesson)); // true
console.log(Object.isFrozen(course.lesson.tags)); // true
~~~

Đây là helper minh họa cho dữ liệu thuần đáng tin cậy trong ứng dụng. Nó không phải sandbox chống đối tượng Proxy độc hại, không kiểm tra mọi trường hợp đặc biệt của runtime và không nên được áp dụng mù quáng lên object tùy ý. Object.freeze() cũng có thể ném lỗi khi một thuộc tính không thể được khóa theo yêu cầu, tùy object và môi trường.

### Vì sao không dùng structuredClone() thay cho deep immutability?

structuredClone(value) tạo một bản sao sâu cho nhiều kiểu dữ liệu có thể structured-clone, giúp tách alias giữa bản gốc và bản sao. Nhưng **bản sao vẫn mutable**. Nếu muốn bất biến, cần thêm hợp đồng kiểu hoặc cơ chế khóa phù hợp cho kiểu dữ liệu đó. structuredClone() cũng không sao chép mọi loại giá trị, chẳng hạn function, và không thay thế quy tắc ownership của tài nguyên bên ngoài.

Tương tự, JSON.parse(JSON.stringify(value)) không phải giải pháp clone tổng quát: nó làm mất hoặc thay đổi một số kiểu giá trị, không xử lý chu trình, có thể bỏ qua undefined/symbol và không bảo toàn prototype.

## 8. Tạo phiên bản mới bằng copy-on-write và structural sharing

Nếu một cấu trúc bất biến sâu, làm thế nào để cập nhật một trường? Cách thông dụng là **không sửa object cũ**, mà tạo object mới ở những nhánh cần thay đổi.

~~~typescript
type CourseState = {
  courseId: string;
  title: string;
  settings: {
    language: string;
    visibility: "public" | "private";
  };
  lessons: {
    lessonId: string;
    title: string;
  }[];
};

const before: CourseState = {
  courseId: "course-42",
  title: "Data Oriented Programming",
  settings: {
    language: "vi",
    visibility: "public",
  },
  lessons: [
    { lessonId: "lesson-1", title: "Dữ liệu" },
    { lessonId: "lesson-2", title: "Bất biến" },
  ],
};

const after: CourseState = {
  ...before,
  lessons: before.lessons.map(lesson =>
    lesson.lessonId === "lesson-2"
      ? { ...lesson, title: "Bất biến sâu" }
      : lesson
  ),
};
~~~

Kết quả:

- before vẫn giữ tiêu đề cũ.
- after là object ngoài mới.
- Mảng lessons là mảng mới.
- Phần tử lesson-2 được thay bằng object mới.
- settings và lesson-1 được chia sẻ tham chiếu vì chúng không thay đổi.

Việc chia sẻ các nhánh không thay đổi được gọi là **structural sharing**. Đây là cách tiết kiệm hơn so với sao chép toàn bộ cây dữ liệu sau mỗi thay đổi. Nhưng nó chỉ an toàn khi các nhánh được chia sẻ cũng được coi là bất biến; nếu một alias khác sửa after.settings.language, cả before.settings.language cũng bị ảnh hưởng.

**Copy-on-write** có nghĩa chỉ tạo bản sao ở đường đi đến phần tử cần sửa. Với cây sâu hoặc nhiều cập nhật, có thể dùng thư viện persistent data structures để giảm mã thủ công và tối ưu cấu trúc lưu trữ.

### Sao chép nông có thể để sót nhánh mutable

~~~typescript
const next = { ...before };

// next và before vẫn dùng chung object settings và mảng lessons.
next.settings.visibility = "private";
next.lessons[0].title = "Đã bị sửa";

console.log(before.settings.visibility); // "private"
console.log(before.lessons[0].title); // "Đã bị sửa"
~~~

Spread object chỉ sao chép một lớp. Muốn cập nhật an toàn, phải sao chép mọi nhánh trên đường đi tới dữ liệu thay đổi và không sửa những nhánh được chia sẻ.

## 9. Chọn mức bất biến phù hợp với từng tình huống

| Tình huống | Mức phù hợp | Lý do |
|---|---|---|
| Tham số cấu hình nhỏ, chỉ cần ngăn thay trường ngoài | Shallow readonly/freeze | Đủ khi không có object con mutable hoặc đã có ownership rõ |
| Snapshot dữ liệu API lồng nhiều tầng được chia sẻ cho nhiều thành phần | DeepReadonly và/hoặc deep freeze dữ liệu thuần | Tránh một thành phần âm thầm thay đổi dữ liệu của thành phần khác |
| Dữ liệu lớn, cập nhật một vài nhánh mỗi lần | Copy-on-write/structural sharing | Giữ phiên bản cũ và tránh sao chép toàn bộ |
| Map tra cứu nội bộ cần thay đổi theo thời gian | API encapsulation hoặc wrapper chỉ đọc | Không nên nghĩ Object.freeze(map) sẽ ngăn set() |
| Buffer/TypedArray trong vòng lặp hiệu năng cao | Ownership và quyền cập nhật tại chỗ | Copy/freeze liên tục có thể tăng cấp phát và giảm locality |
| Đối tượng quản lý socket, file, database connection | Interface và vòng đời tài nguyên rõ | Đây là tài nguyên có trạng thái, không phải bản ghi dữ liệu thuần |
| Sự kiện hoặc thông điệp đã phát ra cho nhiều subscriber | Snapshot bất biến hoặc bản sao cô lập | Tránh subscriber sau nhìn thấy dữ liệu bị subscriber trước sửa |

### Đừng đóng băng toàn bộ hệ thống theo mặc định

Bất biến sâu có thể làm tăng thời gian khởi tạo, chi phí duyệt và số lượng object bị khóa. Với cấu trúc lớn hoặc vòng lặp xử lý nóng, việc tạo bản sao sâu liên tục cũng tăng áp lực bộ nhớ và garbage collector. Hãy đặt bất biến ở ranh giới nơi nó đem lại giá trị:

- Cấu hình và schema đã nạp có thể được xác thực, chuẩn hóa rồi đóng băng như snapshot.
- Dữ liệu nghiệp vụ có thể đi qua các hàm thuần và được cập nhật bằng phiên bản mới.
- Buffer xử lý có thể được sở hữu bởi một thành phần và cập nhật tại chỗ trong vùng kiểm soát.
- Tài nguyên bên ngoài được quản lý qua API có chủ đích thay vì giả vờ là object bất biến.

Điều quan trọng là biết **ai có quyền ghi, thời điểm nào được ghi và những thành phần nào đang chia sẻ tham chiếu**.

## 10. Những hiểu lầm thường gặp

| Nhận định | Thực tế |
|---|---|
| const làm object bất biến | const ngăn gán lại biến, không khóa thuộc tính object |
| Readonly<T> làm mọi trường lồng nhau readonly | Đây là readonly nông ở lớp thuộc tính trực tiếp |
| Object.freeze() tự đóng băng cả cây | Nó chỉ freeze object được truyền vào |
| Object.freeze(new Map()) ngăn sửa Map | set, delete và clear vẫn có thể thay đổi nội dung Map |
| Clone sâu đồng nghĩa bất biến sâu | Clone tách tham chiếu nhưng bản sao vẫn có thể mutable |
| Bất biến sâu luôn nhanh hơn | Nó có thể tăng chi phí sao chép, duyệt và cấp phát |
| Không có setter nghĩa là object bất biến | Phương thức khác, alias hoặc trạng thái nội bộ vẫn có thể thay đổi dữ liệu |
| Structural sharing luôn an toàn | Nhánh được chia sẻ phải thật sự không bị sửa qua alias |
| Chỉ cần TypeScript là đủ | Runtime, JSON và mã ngoài TypeScript vẫn cần kiểm soát |

## 11. Kiểm thử hợp đồng bất biến

Một thiết kế tuyên bố bất biến cần được kiểm tra ở cả mức kiểu, runtime và hành vi.

### 11.1. Kiểm tra cấu trúc đã freeze

Với helper deep freeze giới hạn cho dữ liệu thuần, có thể kiểm tra từng nhánh:

~~~typescript
const snapshot = deepFreezePlainData({
  profile: { name: "An" },
  tags: ["data", "immutable"],
});

if (
  !Object.isFrozen(snapshot) ||
  !Object.isFrozen(snapshot.profile) ||
  !Object.isFrozen(snapshot.tags)
) {
  throw new Error("Snapshot chưa được đóng băng đầy đủ");
}
~~~

Kiểm tra này chứng minh các object cụ thể được freeze; nó không chứng minh mọi tài nguyên được tham chiếu ngoài cây đều bất biến.

### 11.2. Kiểm tra hàm biến đổi không sửa đầu vào

Với phép cập nhật copy-on-write:

~~~typescript
const oldTitle = before.lessons[1].title;
const oldSettings = before.settings;

const updated: CourseState = {
  ...before,
  lessons: before.lessons.map(item =>
    item.lessonId === "lesson-2"
      ? { ...item, title: "Bất biến sâu" }
      : item
  ),
};

if (before.lessons[1].title !== oldTitle) {
  throw new Error("Đầu vào đã bị thay đổi");
}
if (updated.settings !== oldSettings) {
  throw new Error("Nhánh không đổi không được chia sẻ");
}
~~~

Điều kiện thứ hai trong ví dụ chỉ đúng khi ta chủ ý muốn structural sharing cho nhánh không đổi. Một bài test nên mô tả rõ hợp đồng: nhánh nào cần giữ identity, nhánh nào phải là bản sao, và liệu identity có phải cam kết API hay không.

### 11.3. Các trường hợp cần có trong bộ test

- Sửa thuộc tính ở lớp ngoài qua tham chiếu readonly phải bị trình biên dịch từ chối.
- Thay đổi object con qua kiểu deep readonly phải bị trình biên dịch từ chối.
- Alias mutable không được phép lọt vào vùng đã cam kết bất biến, hoặc phải được cô lập bằng bản sao.
- Hàm chuyển đổi không thay đổi dữ liệu đầu vào.
- Cấu trúc có chu trình không làm helper đệ quy lặp vô hạn nếu helper tuyên bố hỗ trợ chu trình.
- Các kiểu không được hỗ trợ như Map/Set/Date phải bị từ chối hoặc được xử lý bằng adapter chuyên biệt.
- Đo chi phí cấp phát/độ trễ trên kích thước dữ liệu đại diện trước khi đưa deep freeze vào đường xử lý nóng.

## 12. Quy trình thiết kế dữ liệu lồng nhau bất biến

**Bước 1 — Vẽ cấu trúc tham chiếu.** Liệt kê object ngoài, object con, mảng và tài nguyên đặc biệt. Tìm các alias có thể ghi.

**Bước 2 — Xác định quyền sở hữu.** Thành phần nào tạo dữ liệu? Ai được sửa? Object có được chia sẻ giữa nhiều module, request hay worker không?

**Bước 3 — Chọn cam kết bất biến.** Chỉ cần shallow readonly, cần deep readonly ở kiểu, cần runtime freeze, hay cần copy để cô lập alias?

**Bước 4 — Chọn tập kiểu được hỗ trợ.** Nếu dữ liệu là JSON-like plain data, có thể dùng validator và deep freeze giới hạn. Nếu có Map/Set/Date/typed array hoặc tài nguyên, thiết kế adapter/wrapper riêng.

**Bước 5 — Định nghĩa phép cập nhật.** Dùng hàm tạo giá trị mới, copy-on-write, structural sharing hoặc vùng cập nhật tại chỗ có ownership.

**Bước 6 — Kiểm thử hành vi và alias.** Xác minh đầu vào cũ không bị sửa, dữ liệu lồng không bị thay đổi ngoài hợp đồng và các nhánh chia sẻ đúng như dự định.

**Bước 7 — Đo chi phí.** Đo thời gian duyệt/freeze, cấp phát, GC, bộ nhớ và độ trễ đầu cuối. Tối ưu khi có bằng chứng.

## 13. Bài tập thực hành

### Bài tập A — Nhận diện shallow immutability

Cho kiểu Readonly<{ learner: { name: string }; scores: number[] }> và một object cụ thể. Liệt kê phép gán nào bị TypeScript từ chối, phép sửa nào vẫn được chấp nhận. Sau đó đổi thành deep readonly cho dữ liệu thuần.

**Tiêu chí đạt:** giải thích được tại sao không thể gán lại learner nhưng vẫn có thể sửa learner.name trong kiểu readonly nông.

### Bài tập B — Viết deep freeze có giới hạn

Viết helper chỉ hỗ trợ object thuần và array, có WeakSet để xử lý tham chiếu lặp/chu trình, duyệt cả symbol key và từ chối accessor. Thử với object lồng nhau, array lồng nhau, object có chu trình, Date và Map.

**Tiêu chí đạt:** đóng băng được dữ liệu được hỗ trợ, không lặp vô hạn, và từ chối rõ kiểu không được hỗ trợ.

### Bài tập C — Copy-on-write

Với trạng thái khóa học gồm settings, lessons và progress, hãy viết hàm đổi tiêu đề một bài. Chỉ tạo bản sao trên đường đi đến bài đó; giữ nguyên object cũ và chia sẻ những nhánh không thay đổi. Kiểm tra cả nội dung lẫn identity.

**Tiêu chí đạt:** không có phép gán vào object đầu vào; hiểu được nhánh nào mới và nhánh nào được chia sẻ.

### Bài tập D — Chọn ranh giới bất biến

Một bộ xử lý dữ liệu nhận một triệu bản ghi, chỉ sửa trường status cho một phần nhỏ, sau đó ghi theo lô. Hãy so sánh deep clone toàn bộ, deep freeze rồi tạo bản mới, và cập nhật tại chỗ trong một vùng ownership độc quyền. Nêu tiêu chí đo và rủi ro của từng phương án.

**Tiêu chí đạt:** đưa ra lựa chọn dựa trên yêu cầu chia sẻ dữ liệu, tính đúng đắn và số đo hiệu năng, không dựa vào khẩu hiệu.

## 14. Checklist tự đánh giá

- [ ] Phân biệt được const, Readonly<T>, Object.freeze() và deep immutability.
- [ ] Xác định được object con, phần tử mảng và alias có thể làm thay đổi dữ liệu.
- [ ] Hợp đồng nêu rõ phạm vi dữ liệu nào được cam kết bất biến.
- [ ] Dữ liệu runtime được xác thực trước khi đi vào cấu trúc bất biến.
- [ ] DeepReadonly<T> chỉ được dùng cho kiểu dữ liệu mà định nghĩa của nó thực sự hỗ trợ.
- [ ] Helper deep freeze công bố giới hạn với Map, Set, Date, typed array, class và accessor.
- [ ] Copy-on-write tạo bản sao trên đường đi tới dữ liệu thay đổi và không sửa nhánh cũ.
- [ ] Structural sharing chỉ dùng với nhánh có hợp đồng không bị sửa.
- [ ] Ownership và quyền cập nhật tại chỗ được xác định rõ khi cần hiệu năng.
- [ ] Chi phí runtime, cấp phát và GC đã được đo nếu áp dụng trên dữ liệu lớn.

## Kết luận

**Bất biến nông** bảo vệ lớp ngoài của cấu trúc, còn **bất biến sâu** mở rộng cam kết tới dữ liệu lồng nhau. Readonly<T> và Object.freeze() mặc định chỉ bảo vệ nông; deep readonly ở TypeScript chỉ có hiệu lực lúc biên dịch; deep freeze runtime cần duyệt có giới hạn và phải xử lý các kiểu có trạng thái nội bộ một cách riêng biệt.

Để thiết kế an toàn, hãy kiểm soát alias và ownership trước, chọn đúng mức bất biến, rồi cập nhật bằng copy-on-write hoặc structural sharing khi phù hợp. Với vùng xử lý lớn và nhạy hiệu năng, cập nhật tại chỗ vẫn có thể là lựa chọn tốt nếu quyền sở hữu và ranh giới ghi được xác định rõ. Mục tiêu là dữ liệu có trạng thái và quyền thay đổi dễ hiểu, kiểm thử được và có chi phí phù hợp với workload.
